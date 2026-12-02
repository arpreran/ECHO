"""Sentiment v2 (research): four classes, calibrated confidence, abstention, linguistic evidence.

Built on the v1 feature views (sentiment.views_from_tags) so that romanized / code-mixed handling, LID-derived
features and the exact linear explanation carry over unchanged. Additions:

  * classes: negative, neutral, positive, mixed  (DravidianCodeMix Mixed_feelings -> mixed)
  * cue view: rule-based negation / contrast cue counts per language (`detect_cues`) and the words of the clause
    after the last contrast marker, exposed to the classifier as separate features
  * calibration: one temperature T fitted on the language's DravidianCodeMix dev split;
    probabilities = softmax(decision_scores / T)   (LR: temperature scaling; SVM: softmax-of-margins, same form)
  * abstention: threshold tau on the calibrated top probability, chosen on dev for a target selective risk;
    the best-guess label is always returned, `abstained` says whether to trust it
Nothing here is used by the v1 endpoints; v1 behaviour is unchanged.
"""
from __future__ import annotations

import re
import unicodedata

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import TfidfVectorizer

from .script import TOKEN_RE, script_profile
from .sentiment import CONFIGS, MODEL_NAMES, views_from_tags

CLASSES4 = ["negative", "neutral", "positive", "mixed"]
SENTIMENT_VERSION = "v2"

# ------------------------------------------------------------------ linguistic cues
# Per language: (negation rules, contrast rules). Rules are regexes over single tokens (case-insensitive for Latin).
# Kannada rules were written against the draft span annotations of the DEVELOPMENT set
# (datasets/gold/kn_sentiment_evidence/kn_evidence_spans_dev_v0.1_DRAFT.csv) and general Kannada morphology;
# the evaluation candidate's spans are held out for measuring them. Tamil and Malayalam lists are a small set of
# textbook cues that no native speaker has reviewed yet: their evidence is marked unvalidated.
_KN_NEG = [
    (r"^(ಇಲ್ಲ|ಅಲ್ಲ)$", "free"),
    (r"^(?!ಎಲ್ಲ)(?!ಅಲ್ಲಿ)[ಀ-೿]+ಲ್ಲ$", "suffix"),          # ಚೆನ್ನಾಗಿಲ್ಲ, ಬರುವುದಿಲ್ಲ, ಬರಲ್ಲ, ದುಬಾರಿಯಲ್ಲ
    (r"^[ಀ-೿]+ಲ್ಲದ(ೆ|ು)?$", "suffix"),                    # ಇಲ್ಲದೆ, ಇಲ್ಲದ
    (r"^[ಀ-೿]*ಬೇಡ(ಿ|ವೇ)?$", "prohibitive"),                 # ಬೇಡ, ಖರೀದಿಸಬೇಡಿ
    (r"^[ಀ-೿]+ಲಾರ(ೆ|ದು|ರು|ೆವು)?$", "abilitative_negative"),  # ಮಾಡಲಾರೆ
    (r"^[ಀ-೿]+ಯಿಸದೆ$|^[ಀ-೿]+ಸದೆ$", "negative_participle"),
    (r"^(illa|alla|beda|bedi)$", "free"),
    (r"^(?!ella)(?!yella)[a-z]+(illa|alla|lla)$", "suffix"),          # chennagilla, baralla, kelorilla
    (r"^[a-z]+bed(a|i)$", "prohibitive"),                              # hogbedi
    (r"^(not|no|never|nothing|nobody|dont|don't|didn't|didnt|isn't|isnt|wasn't|wasnt|won't|cannot|can't)$", "english"),
]
_KN_CON = [
    (r"^(ಆದರೆ|ಆದ್ರೆ)$", "conjunction"),
    (r"^(ಆದರೂ|ಆದ್ರೂ|ಆದಾಗ್ಯೂ|ಹಾಗಿದ್ದರೂ|ಆದಾಗ್ಯು)$", "concessive_conjunction"),
    (r"^(?!ಯಾರ)(?!ಏನ)(?!ಎಲ್ಲ)(?!ಯಾವ)[ಀ-೿]+(ದ್ದರೂ|ದರೂ|ಟ್ಟರೂ|ತ್ತರೂ)$", "concessive_suffix"),
    (r"^ಮಾತ್ರ$", "contrastive_focus"),
    (r"^(aadre|adre|aadru|adru|aadroo)$", "conjunction"),
    (r"^(but|however|though|although|yet)$", "english"),
]
_TA_NEG = [(r"^(இல்லை|அல்ல|இல்ல)$", "free"), (r"^[஀-௿]+(இல்லை|ல்லை|வில்லை|மாட்டேன்|மாட்டான்|ாது)$", "suffix"),
           (r"^(illa|illai|alla|venam|vendam)$", "free"), (r"^(?!nalla)[a-z]+(illa|illai)$", "suffix"),   # not 'nalla' (= good)
           (r"^(not|no|never|nothing|dont|don't|didn't|cannot|can't)$", "english")]
_TA_CON = [(r"^(ஆனால்|ஆனா|இருந்தாலும்)$", "conjunction"), (r"^(aanaa|aana|aanal|irunthalum)$", "conjunction"),
           (r"^(but|however|though|although|yet)$", "english")]
_ML_NEG = [(r"^(ഇല്ല|അല്ല|വേണ്ട)$", "free"), (r"^[ഀ-ൿ]+(ില്ല|ല്ല|ാതെ)$", "suffix"),
           (r"^(illa|alla|venda)$", "free"), (r"^(?!nalla)[a-z]+illa$", "suffix"),   # not 'nalla' (= good)
           (r"^(not|no|never|nothing|dont|don't|didn't|cannot|can't)$", "english")]
_ML_CON = [(r"^(പക്ഷേ|പക്ഷെ|എങ്കിലും|എന്നാൽ)$", "conjunction"), (r"^(pakshe|pakshey|enkilum|ennal)$", "conjunction"),
           (r"^(but|however|though|although|yet)$", "english")]
CUE_RULES = {lang: ([(re.compile(p, re.I), s) for p, s in neg], [(re.compile(p, re.I), s) for p, s in con])
             for lang, neg, con in (("kn", _KN_NEG, _KN_CON), ("ta", _TA_NEG, _TA_CON), ("ml", _ML_NEG, _ML_CON))}
CUE_STATUS = {"kn": "rule-based; checked against AI-drafted spans (human verification pending)",
              "ta": "rule-based; unvalidated (no native-speaker review or span data yet)",
              "ml": "rule-based; unvalidated (no native-speaker review or span data yet)"}


def detect_cues(text: str, lang: str) -> dict:
    """Negation cues and contrast markers with character offsets. Evidence only: these are detected words, not the
    reason for a prediction."""
    neg_rules, con_rules = CUE_RULES[lang]
    neg, con = [], []
    for m in TOKEN_RE.finditer(text):
        t = unicodedata.normalize("NFC", m.group(0))
        for rx, sub in con_rules:
            if rx.match(t):
                con.append({"cue": m.group(0), "start": m.start(), "end": m.end(), "subtype": sub}); break
        else:
            for rx, sub in neg_rules:
                if rx.match(t):
                    neg.append({"cue": m.group(0), "start": m.start(), "end": m.end(), "subtype": sub}); break
    clauses = []
    if con:
        cuts = [0] + [c["start"] for c in con] + [len(text)]
        clauses = [[a, b] for a, b in zip(cuts[:-1], cuts[1:]) if text[a:b].strip()]
    return {"negation": neg, "contrast": con, "clauses": clauses}


def cue_view(text: str, lang: str, basic: str) -> tuple[dict, str]:
    """Classifier features from the cues: counts and the (basic-normalised) words after the last contrast marker."""
    c = detect_cues(text, lang)
    feat = {"neg_count": float(len(c["negation"])), "has_neg": float(bool(c["negation"])),
            "contrast_count": float(len(c["contrast"])), "has_contrast": float(bool(c["contrast"]))}
    after = ""
    if c["contrast"]:
        tail = text[c["contrast"][-1]["end"]:]
        n_tail = len([1 for _ in TOKEN_RE.finditer(tail)])
        toks = basic.split(" ") if basic else []
        after = " ".join("A_" + t for t in toks[len(toks) - n_tail:]) if n_tail else ""
    return feat, after


def views_v2(text: str, tags, lang: str) -> dict:
    v = views_from_tags(text, tags)
    feat, after = cue_view(text, lang, v["basic"])
    v["cuefeat"] = feat
    v["after"] = after
    return v


def prepare_v2(texts: list[str], lid, lang: str) -> pd.DataFrame:
    from .script import tokenize
    tag_lists = lid.tag_batch([tokenize(t) for t in texts])
    return pd.DataFrame([views_v2(t, tags, lang) for t, tags in zip(texts, tag_lists)])


def make_features_v2(config: str, cues: bool) -> ColumnTransformer:
    c = CONFIGS[config]
    parts = []
    if c["word"]:
        parts.append(("word", TfidfVectorizer(token_pattern=r"\S+", lowercase=False, ngram_range=(1, 2), min_df=2,
                                              sublinear_tf=True), c["word"]))
    if c["char"]:
        parts.append(("char", TfidfVectorizer(analyzer="char_wb", lowercase=False, ngram_range=(2, 5), min_df=2,
                                              sublinear_tf=True, max_features=300_000), c["char"]))
    if c["lang"]:
        parts.append(("lang", DictVectorizer(), "langfeat"))
    if cues:
        parts.append(("cue", DictVectorizer(), "cuefeat"))
        parts.append(("after", TfidfVectorizer(token_pattern=r"\S+", lowercase=False, min_df=2, sublinear_tf=True), "after"))
    return ColumnTransformer(parts)


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=-1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=-1, keepdims=True)


def fit_temperature(scores: np.ndarray, y_idx: np.ndarray) -> float:
    """Temperature minimising dev NLL of softmax(scores / T) (grid + refinement, no scipy dependency)."""
    def nll(T):
        p = softmax(scores / T)
        return float(-np.log(np.clip(p[np.arange(len(y_idx)), y_idx], 1e-12, 1)).mean())
    grid = np.exp(np.linspace(np.log(0.02), np.log(20), 121))
    best = min(grid, key=nll)
    fine = np.exp(np.linspace(np.log(best / 1.2), np.log(best * 1.2), 81))
    return float(min(fine, key=nll))


def choose_tau(conf: np.ndarray, correct: np.ndarray, target_risk: float, min_coverage: float) -> dict:
    """Smallest threshold whose selective error on dev is <= target_risk; if that leaves less than min_coverage,
    use the threshold that keeps min_coverage (and report the risk actually achieved)."""
    order = np.argsort(-conf, kind="stable")
    c, ok = conf[order], correct[order].astype(float)
    n = len(c)
    risk = 1 - np.cumsum(ok) / np.arange(1, n + 1)
    feasible = np.where(risk <= target_risk)[0]
    k = int(feasible.max()) if len(feasible) else -1
    k_min = int(np.ceil(min_coverage * n)) - 1
    rule = "target_risk"
    if k < k_min:
        k, rule = k_min, "min_coverage"
    return {"tau": round(float(c[k]), 4), "dev_coverage": round((k + 1) / n, 4), "dev_selective_risk": round(float(risk[k]), 4),
            "target_risk": target_risk, "min_coverage": min_coverage, "rule": rule}


class SentimentModelV2:
    """Fitted features + classifier + calibration + abstention threshold + metadata (pickled with joblib)."""

    def __init__(self, features, clf, config: str, cues: bool, kind: str, lang: str, meta: dict):
        self.features, self.clf, self.config, self.cues, self.kind, self.lang, self.meta = features, clf, config, cues, kind, lang, meta
        self.classes = list(clf.classes_)
        self._names = features.get_feature_names_out()
        self.temperature = 1.0
        self.tau = None

    # --------------------------------------------------------------- scoring
    def scores(self, X) -> np.ndarray:
        return self.clf.decision_function(X)

    def proba(self, scores: np.ndarray) -> np.ndarray:
        return softmax(scores / self.temperature)

    def predict_views(self, views: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        X = self.features.transform(views)
        s = self.scores(X)
        p = self.proba(s)
        return np.array(self.classes)[s.argmax(1)], p, s

    def predict(self, text: str, lid, abstain: bool = True) -> dict:
        tags = lid.tag(text)
        views = views_v2(text, tags, self.lang)
        X = self.features.transform(pd.DataFrame([views]))
        s = self.scores(X)[0]
        k = int(np.argmax(s))
        p = self.proba(s[None, :])[0]
        raw = softmax(s[None, :])[0] if self.kind == "logreg" else None
        conf = float(p[k])
        abstained = bool(abstain and self.tau is not None and conf < self.tau)
        srt = np.sort(s)[::-1]
        out = {
            "label": self.classes[k], "model": MODEL_NAMES[self.kind], "model_kind": self.kind,
            "feature_config": self.config + ("+cues" if self.cues else ""), "trained_on": self.lang,
            "classes": self.classes,
            "decision_scores": {c: round(float(v), 4) for c, v in zip(self.classes, s)},
            "probabilities": {c: round(float(v), 4) for c, v in zip(self.classes, p)},
            "uncalibrated_probabilities": {c: round(float(v), 4) for c, v in zip(self.classes, raw)} if raw is not None else None,
            "confidence": round(conf, 4),
            "confidence_type": f"calibrated probability: softmax(decision scores / T), T = {self.temperature:.3f} fitted on "
                               f"DravidianCodeMix {self.lang} dev",
            "margin": round(float(srt[0] - srt[1]), 4) if self.kind == "linear_svm" else None,
            "abstained": abstained,
            "abstention": {"enabled": bool(abstain), "threshold": self.tau, "chosen_on": f"DravidianCodeMix {self.lang} dev",
                           "reason": f"confidence {conf:.2f} < threshold {self.tau:.2f}" if abstained else None},
        }
        out["explanation"] = self.explain(X, views, tags, k)
        return out

    def explain(self, X, views: dict, tags, k: int, top: int = 12) -> dict:
        """Exact decomposition of the class-k decision score (same method as v1). Features of the cue blocks
        (counts and after-contrast words) are reported as non-token contributions."""
        coef = self.clf.coef_
        bias = float(self.clf.intercept_[k])
        x = X.tocsr()
        idx, vals = x.indices, x.data
        contribs = vals * np.asarray(coef[k, idx]).ravel()
        cfg = CONFIGS[self.config]
        view_key = "norm" if cfg["word"] == "norm" or cfg["char"] == "norm" else "basic"
        toks = views[view_key].split(" ") if views[view_key] else []
        token_scores = np.zeros(len(toks))
        rows, non_token = [], 0.0
        padded = [f" {t} " for t in toks]
        for j, c in zip(idx, contribs):
            block, _, feat = self._names[j].partition("__")
            rows.append({"feature": feat, "block": block, "contribution": float(c)})
            if block == "word":
                parts = feat.split(" ")
                hits = [i for i in range(len(toks) - len(parts) + 1) if toks[i:i + len(parts)] == parts]
                if hits:
                    share = c / (len(hits) * len(parts))
                    for i in hits:
                        for q in range(len(parts)):
                            token_scores[i + q] += share
                else:
                    non_token += c
            elif block == "char":
                occ = [pp.count(feat) for pp in padded]
                tot = sum(occ)
                if tot:
                    for i, o in enumerate(occ):
                        token_scores[i] += c * o / tot
                else:
                    non_token += c
            else:
                non_token += c
        rows.sort(key=lambda r: -abs(r["contribution"]))
        return {"target_class": self.classes[k], "score": round(float(contribs.sum() + bias), 5), "bias": round(bias, 5),
                "non_token_contribution": round(non_token, 5),
                "tokens": [{"token": t.token, "normalized": toks[i], "lang": t.lang, "contribution": round(float(token_scores[i]), 5)}
                           for i, t in enumerate(tags[:len(toks)])],
                "top_features": [{**r, "contribution": round(r["contribution"], 5)} for r in rows[:top]],
                "method": "Linear decomposition of the uncalibrated class score: contribution = feature value x model "
                          "coefficient; character n-grams are shared among the tokens that contain them; cue counts and "
                          "after-contrast words are non-token features. Calibration rescales scores and does not change "
                          "the ranking of classes."}

    def global_top_features(self, n: int = 20) -> dict:
        out = {}
        for k, c in enumerate(self.classes):
            w = self.clf.coef_[k]
            order = np.argsort(w)
            pick = lambda js: [{"feature": self._names[j].partition("__")[2], "block": self._names[j].partition("__")[0],
                                "weight": round(float(w[j]), 4)} for j in js]
            out[c] = {"positive": pick(order[::-1][:n]), "negative": pick(order[:n])}
        return out


def script_info(text: str) -> dict:
    prof = script_profile(text)
    dist = prof.get("distribution", {}) or {}
    total = sum(dist.values()) or 1
    return {"text_type": prof["text_type"], "scripts": {k: round(v / total, 4) for k, v in dist.items()}}
