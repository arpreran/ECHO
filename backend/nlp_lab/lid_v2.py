"""Language identification v2 (ECHO NLP Lab 2.0).

Label space: en, kn, ta, ml, te, other_indic. Script is NOT part of the label (Kannada written in Kannada
script or in Latin letters are both `kn`); the script is reported separately.

Decision procedure for a text
-----------------------------
1. Script analysis (deterministic, Unicode blocks; see script.py).
2. Native Indic script present  -> the dominant native script decides the language
   (Kannada/Tamil/Malayalam/Telugu script -> kn/ta/ml/te; Devanagari, Bengali, Gurmukhi, Gujarati, Sinhala
   -> other_indic). No probability is reported for this rule: it is a rule, not a model. Arabic script is
   reported as other_indic but flagged uncertain, because Arabic and Persian are not separated from Urdu.
3. Latin text only              -> the v2 sentence model (TF-IDF features + linear classifier selected on
   validation data, see experiments/lid_v2/train_v2.py). Scores are converted to probabilities with
   temperature scaling fitted on validation data ("calibrated probability").
4. Abstention: the prediction is returned as `uncertain` (with the best guess in `forced_label`) when the
   calibrated probability is below the threshold chosen on validation data; inputs of at most 3 words use
   their own (short-input) threshold.
5. No letters at all (digits, emoji, punctuation) -> `insufficient_evidence`; letters of an unsupported
   script only -> `unknown` / `unsupported_script`.

Token-level tagging (code-mixing)
---------------------------------
Each Latin word gets the word model's calibrated distribution p_w(l). It is combined with the sentence
context prior pi(l) = (1 - lam) * p_s(l) + lam / 6, where p_s is the sentence model's distribution
(or, if the text contains native script, an even split between English and the native-script languages):
    p(l | word, sentence) proportional to p_w(l) * pi(l).
If the word is in the English reference lexicon (words seen >= 10 times in the Tatoeba TRAINING sentences,
models/lid_v2/v2.0/english_lexicon.json), p_w(en) is multiplied by beta before normalising; this counters
English loanwords that the romanized Indic training lexicons label as Indic. lam and beta are chosen together
on a SYNTHETIC validation code-mix set (experiments/lid_v2/train_v2.py tune-context).
This posterior is a HEURISTIC token confidence (it is not calibrated at token level: no human-labelled
token data exists yet). Tokens whose posterior maximum is below TOKEN_UNCERTAIN are flagged uncertain.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import joblib
import numpy as np

from .paths import MODELS_DIR
from .script import NATIVE_SCRIPT_LANG, TOKEN_RE, char_script, script_profile, token_script

LABELS = ["en", "kn", "ta", "ml", "te", "other_indic"]
NAMES = {"en": "English", "kn": "Kannada", "ta": "Tamil", "ml": "Malayalam", "te": "Telugu",
         "other_indic": "Other Indic language", "uncertain": "Uncertain", "unknown": "Unknown",
         "univ": "Language-independent (number, emoji, punctuation, URL, mention)", "other": "Mixed-script or unsupported token"}
SCRIPT_LABEL = {"Kannada": "kn", "Tamil": "ta", "Malayalam": "ml", "Telugu": "te",
                "Devanagari": "other_indic", "Bengali": "other_indic", "Gurmukhi": "other_indic",
                "Gujarati": "other_indic", "Sinhala": "other_indic", "Arabic": "other_indic"}
SHORT_MAX_WORDS = 3
TOKEN_UNCERTAIN = 0.6
DEFAULT_DIR = MODELS_DIR / "lid_v2" / "v2.0"


def _softmax(z: np.ndarray, T: float) -> np.ndarray:
    z = z / T
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def _scores(clf, X) -> np.ndarray:
    if hasattr(clf, "decision_function"):
        return clf.decision_function(X)
    return clf.predict_joint_log_proba(X)


def _linear_parts(clf) -> tuple[np.ndarray, np.ndarray] | None:
    """(W, b) with scores = X @ W + b, W stored C-contiguous as (n_features, n_classes).

    Same arithmetic as sklearn's decision_function (linear models) and joint log-likelihood (Complement NB,
    multi-class), but sklearn multiplies by a transposed, non-contiguous view, which costs ~9 ms per request for
    the 800k-feature sentence model; the contiguous copy makes it ~0.1 ms. Results are verified identical
    (experiments/audit/verify_models_and_results.py reproduces every stored test prediction)."""
    if hasattr(clf, "coef_") and hasattr(clf, "intercept_"):
        W, b = clf.coef_, np.ravel(clf.intercept_)
        if W.shape[0] == 1:          # binary models expose one row; not used by LID v2
            return None
        return np.ascontiguousarray(W.T), b.astype(W.dtype)
    if hasattr(clf, "feature_log_prob_") and len(clf.classes_) > 1:
        return np.ascontiguousarray(clf.feature_log_prob_.T), np.zeros(len(clf.classes_))
    return None


def _fast_scores(clf, parts, X) -> np.ndarray:
    if parts is None:
        return _scores(clf, X)
    W, b = parts
    return np.asarray(X @ W) + b


class LIDv2:
    def __init__(self, sentence: dict, sentence_meta: dict, word: dict, word_meta: dict, context_lambda: float = 0.3,
                 english_lexicon: set[str] | None = None):
        self.s_feat, self.s_clf = sentence["featurizer"], sentence["clf"]
        self.w_feat, self.w_clf = word["featurizer"], word["clf"]
        self.s_classes, self.w_classes = list(sentence["classes"]), list(word["classes"])
        self.s_meta, self.w_meta = sentence_meta, word_meta
        self.T_s, self.T_w = float(sentence_meta["temperature"]), float(word_meta["temperature"])
        thr = sentence_meta.get("thresholds") or {}
        self.tau_long = float(thr.get("long", sentence_meta.get("abstain_threshold", 0.5)))
        self.tau_short = float(thr.get("short", self.tau_long))
        self.lam = float(sentence_meta.get("context_lambda", context_lambda))
        self.beta = float(sentence_meta.get("english_lexicon_beta", 1.0))
        self.en_lex = english_lexicon or set()
        self._names = None
        self._s_parts, self._w_parts = _linear_parts(self.s_clf), _linear_parts(self.w_clf)

    @classmethod
    def load(cls, directory: Path = DEFAULT_DIR) -> "LIDv2":
        directory = Path(directory)
        rd = lambda n: json.loads((directory / n).read_text(encoding="utf-8"))  # noqa: E731
        lex_p = directory / "english_lexicon.json"
        lex = set(json.loads(lex_p.read_text(encoding="utf-8"))["words"]) if lex_p.exists() else set()
        return cls(joblib.load(directory / "sentence_lid_v2.joblib"), rd("sentence_lid_v2.meta.json"),
                   joblib.load(directory / "word_lid_v2.joblib"), rd("word_lid_v2.meta.json"), english_lexicon=lex)

    @property
    def version(self) -> str:
        return self.s_meta.get("model_id", "lid-sentence-v2.0")

    # ------------------------------------------------------------ model calls
    def _order(self, P: np.ndarray, classes: list[str]) -> np.ndarray:
        idx = [classes.index(l) for l in LABELS]
        return P[:, idx]

    def sentence_proba(self, texts: list[str]) -> tuple[np.ndarray, np.ndarray]:
        """Calibrated probabilities and raw scores, columns in LABELS order."""
        S = _fast_scores(self.s_clf, self._s_parts, self.s_feat.transform(texts))
        return self._order(_softmax(S, self.T_s), self.s_classes), self._order(S, self.s_classes)

    def word_proba(self, words: list[str]) -> np.ndarray:
        S = _fast_scores(self.w_clf, self._w_parts, self.w_feat.transform([w.lower() for w in words]))
        return self._order(_softmax(S, self.T_w), self.w_classes)

    def word_probs_batch(self, words: list[str], chunk: int = 50_000) -> list[dict]:
        out = []
        for i in range(0, len(words), chunk):
            P = self.word_proba(words[i:i + chunk])
            out += [dict(zip(LABELS, map(float, row))) for row in P]
        return out

    # --------------------------------------------------------------- tokens
    @staticmethod
    def tokens(text: str) -> list[dict]:
        out = []
        for m in TOKEN_RE.finditer(text):
            tok = m.group(0)
            out.append({"token": tok, "start": m.start(), "end": m.end(), "script": token_script(tok)})
        return out

    @staticmethod
    def _is_word(t: dict) -> bool:
        return t["script"] == "Latin" and not t["token"].startswith(("@", "#")) and any(c.isalpha() for c in t["token"])

    # ------------------------------------------------------------- sentence
    def _decide(self, text: str, toks: list[dict], P_row, S_row) -> dict:
        prof = script_profile(text)
        latin = [t["token"] for t in toks if self._is_word(t)]
        native_scripts = [s for s in prof["distribution"] if s in NATIVE_SCRIPT_LANG]
        other_letters = any(char_script(c) == "OtherLetter" for c in text)
        n_words = len(latin) + sum(1 for t in toks if t["script"] in NATIVE_SCRIPT_LANG)
        base = {"model_version": "lid-v2.0", "script_profile": prof, "text_type": prof["text_type"],
                "n_word_tokens": n_words, "short_input": 0 < n_words <= SHORT_MAX_WORDS,
                "probabilities": None, "raw_scores": None, "alternatives": [], "threshold": None, "notes": []}
        if native_scripts:
            dom = max(native_scripts, key=lambda s: prof["distribution"][s])
            lab = SCRIPT_LABEL[dom]
            arabic = dom == "Arabic"
            base.update(label="uncertain" if arabic else lab, forced_label=lab,
                        status="uncertain" if arabic else "predicted", probability=None,
                        probability_type="none (deterministic Unicode-script rule)",
                        decision_source="unicode-script" if prof["text_type"] == "native" else "unicode-script (native-script letters present)")
            if arabic:
                base["notes"].append("Arabic script: Urdu/Sindhi are assumed; Arabic and Persian are not distinguished.")
            if lab == "other_indic":
                base["notes"].append(f"{dom} script is outside the five primary languages.")
            if prof["text_type"] == "mixed_script":
                base["notes"].append("Mixed script: the native-script letters decide the sentence language; "
                                     "see the token table for the Latin-script words.")
            return base
        if P_row is None:
            if other_letters:
                base.update(label="unknown", forced_label=None, status="unsupported_script", probability=None,
                            probability_type="none", decision_source="none",
                            notes=["The letters belong to a script ECHO does not model."])
            else:
                base.update(label="unknown", forced_label=None, status="insufficient_evidence", probability=None,
                            probability_type="none", decision_source="none",
                            notes=["No letters: numbers, emoji or punctuation carry no language evidence."])
            return base
        k = int(np.argmax(P_row))
        lab, p = LABELS[k], float(P_row[k])
        tau = self.tau_short if base["short_input"] else self.tau_long
        order = np.argsort(-P_row)
        base.update(
            label=lab if p >= tau else "uncertain", forced_label=lab, status="predicted" if p >= tau else "uncertain",
            probability=round(p, 4), threshold=round(tau, 4),
            probability_type="calibrated probability (temperature scaling fitted on validation data)",
            decision_source="sentence-model" + (" (short-input threshold)" if base["short_input"] else ""),
            probabilities={l: round(float(v), 4) for l, v in zip(LABELS, P_row)},
            raw_scores={l: round(float(v), 4) for l, v in zip(LABELS, S_row)},
            alternatives=[{"label": LABELS[j], "probability": round(float(P_row[j]), 4)} for j in order[1:3]])
        if other_letters:
            base["notes"].append("Letters of an unsupported script were ignored.")
        if p < tau:
            base["notes"].append(f"Calibrated probability {p:.2f} is below the abstention threshold {tau:.2f}; "
                                 "the best guess is in forced_label.")
        return base

    def identify_batch(self, texts: list[str]) -> list[dict]:
        toks = [self.tokens(t) for t in texts]
        latin = [" ".join(x["token"] for x in tk if self._is_word(x)) for tk in toks]
        need = [i for i, (t, l) in enumerate(zip(texts, latin)) if l and not any(
            s in NATIVE_SCRIPT_LANG for s in script_profile(t)["distribution"])]
        P = np.zeros((len(texts), len(LABELS))); S = np.zeros_like(P)
        for a in range(0, len(need), 20_000):
            idx = need[a:a + 20_000]
            P[idx], S[idx] = self.sentence_proba([latin[i] for i in idx])
        needs = set(need)
        return [self._decide(t, tk, P[i] if i in needs else None, S[i] if i in needs else None)
                for i, (t, tk) in enumerate(zip(texts, toks))]

    def identify(self, text: str, explain: bool = True, tokens: bool = True) -> dict:
        """Sentence decision; with tokens=False the v2 token tagger is skipped (the caller supplies tokens)."""
        r = self.identify_batch([text])[0]
        r["label_name"] = NAMES[r["label"]]
        r["forced_label_name"] = NAMES.get(r["forced_label"]) if r["forced_label"] else None
        if tokens:
            tags = self.tag_batch([text], sentence_results=[r])[0]
            r["tokens"] = tags
            dist = {}
            for t in tags:
                if t["label"] in LABELS:
                    dist[t["label"]] = dist.get(t["label"], 0) + 1
            r["token_language_counts"] = dist
        if explain and r["probabilities"]:
            # exactly the text the sentence model saw: the Latin words of the input
            r["explanation"] = self.explain(" ".join(x["token"] for x in self.tokens(text) if self._is_word(x)), r["forced_label"])
        return r

    # --------------------------------------------------------------- explain
    def explain(self, latin_text: str, label: str, top: int = 12) -> dict | None:
        """Exact linear decomposition of the class score: score = sum(tfidf_j * coef_j) + bias (LR / SVM)."""
        if not latin_text or label not in self.s_classes:
            return None
        if hasattr(self.s_clf, "coef_"):            # LR / linear SVM: score = x.w_k + b_k
            W, b = self.s_clf.coef_, np.ravel(self.s_clf.intercept_)
            kind = "linear decision function"
        elif hasattr(self.s_clf, "feature_log_prob_"):   # Complement NB: score = x.log(theta_k)
            W, b = self.s_clf.feature_log_prob_, np.zeros(len(self.s_classes))
            kind = "Complement NB joint log-likelihood"
        else:
            return None
        if self._names is None:
            self._names = self.s_feat.feature_names()
        x = self.s_feat.transform([latin_text]).tocsr()
        k = self.s_classes.index(label)
        contrib = x.data * np.asarray(W[k, x.indices]).ravel()
        if kind.startswith("Complement"):
            # Every class gets a negative log-likelihood; what separates classes is the difference to the
            # mean over classes, so report contribution relative to the class average for the same feature.
            contrib = contrib - x.data * np.asarray(W[:, x.indices]).mean(axis=0).ravel()
        order = np.argsort(-np.abs(contrib))[:top]
        bias = float(b[k])
        return {"target_class": label, "raw_score": round(float(contrib.sum() + bias), 4), "bias": round(bias, 4),
                "features": [{"feature": self._names[x.indices[j]], "contribution": round(float(contrib[j]), 4)}
                             for j in order],
                "score_type": kind,
                "method": ("TF-IDF value x model coefficient for the target class (exact for this linear model). "
                           if kind.startswith("linear") else
                           "TF-IDF value x (log feature weight of the target class - mean over classes): exact "
                           "decomposition of the target class's score margin over the class average. ")
                          + "char = character n-gram (word-bounded, spaces mark word edges); word = word n-gram."}

    # ------------------------------------------------------------------ tags
    def tag_batch(self, texts: list[str], sentence_results: list[dict] | None = None) -> list[list[dict]]:
        toks = [self.tokens(t) for t in texts]
        vocab = sorted({x["token"].lower() for tk in toks for x in tk if self._is_word(x)})
        wp = dict(zip(vocab, self.word_proba(vocab))) if vocab else {}
        sent = sentence_results if sentence_results is not None else self.identify_batch(texts)
        out = []
        for text, tk, s in zip(texts, toks, sent):
            if s["probabilities"]:
                ps = np.array([s["probabilities"][l] for l in LABELS])
            else:
                native = {SCRIPT_LABEL[x["script"]] for x in tk if x["script"] in SCRIPT_LABEL}
                ps = np.array([0.5 if l == "en" else (0.5 / len(native) if l in native else 0.0) for l in LABELS]) \
                    if native else np.full(len(LABELS), 1 / len(LABELS))
            prior = (1 - self.lam) * ps + self.lam / len(LABELS)
            rows = []
            for x in tk:
                r = {**x, "label": None, "probability": None, "probability_type": None, "uncertain": False,
                     "alternatives": [], "source": None}
                if x["script"] in SCRIPT_LABEL:
                    r.update(label=SCRIPT_LABEL[x["script"]], source="unicode-script", probability_type="none (rule)")
                elif self._is_word(x):
                    pw = wp[x["token"].lower()]
                    lik = pw
                    if self.beta != 1.0 and x["token"].lower() in self.en_lex:
                        lik = pw.copy(); lik[0] *= self.beta          # LABELS[0] == "en"
                    post = lik * prior
                    post = post / post.sum()
                    k = int(np.argmax(post)); order = np.argsort(-post)
                    r.update(label=LABELS[k], probability=round(float(post[k]), 4),
                             probability_type="heuristic (word model x sentence context; not calibrated per token)",
                             uncertain=bool(post[k] < TOKEN_UNCERTAIN), source="word-model + sentence-context",
                             alternatives=[{"label": LABELS[j], "probability": round(float(post[j]), 4)} for j in order[1:3]],
                             word_model_probabilities={l: round(float(v), 4) for l, v in zip(LABELS, pw)})
                elif x["script"] in ("Digit", "Emoji", "Punct", "URL") or x["token"].startswith(("@", "#")):
                    r.update(label="univ", source="token-type")
                else:
                    r.update(label="other", uncertain=True, source="token-type")
                rows.append(r)
            out.append(rows)
        return out

    def tag(self, text: str) -> list[dict]:
        return self.tag_batch([text])[0]

    # ---------------------------------------------------------------- misc
    def latency_benchmark(self, texts: list[str], n_single: int = 300) -> dict:
        t = time.perf_counter(); self.identify_batch(texts); batch = time.perf_counter() - t
        lat = []
        for s in texts[:n_single]:
            t = time.perf_counter(); self.identify(s, explain=False); lat.append(time.perf_counter() - t)
        lat = np.array(lat) * 1000
        return {"batch_ms_per_text": round(1000 * batch / max(len(texts), 1), 3), "batch_size": len(texts),
                "single_request_ms_p50": round(float(np.percentile(lat, 50)), 2),
                "single_request_ms_p95": round(float(np.percentile(lat, 95)), 2), "single_n": len(lat),
                "note": "identify() with token tagging, no explanation; CPU; measured on test sentences."}

    def info(self) -> dict:
        return {"version": "lid-v2.0", "labels": LABELS, "sentence_model": {k: self.s_meta.get(k) for k in (
            "feature", "classifier", "hyperparameter", "temperature", "thresholds", "trained_at", "n_features")},
                "word_model": {k: self.w_meta.get(k) for k in ("feature", "classifier", "hyperparameter", "temperature",
                                                                 "trained_at")},
                "context_lambda": self.lam, "english_lexicon_beta": self.beta, "english_lexicon_size": len(self.en_lex),
                "token_uncertain_threshold": TOKEN_UNCERTAIN,
                "short_input_max_words": SHORT_MAX_WORDS}
