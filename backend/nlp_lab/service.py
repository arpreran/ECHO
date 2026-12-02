"""NLP Lab inference service. Classical models only; no external AI calls."""
from __future__ import annotations

import hashlib
import json
import threading
import time

import joblib

from . import codemix, registry, textmine, transliterate
from .lid import LANG_NAMES, LIDSystem
from .lid_v2 import NAMES as V2_NAMES, LIDv2
from .normalize import FOLD_RULES_DOC
from .paths import MODELS_DIR, RESULTS_DIR
from .sentiment import CONFIG_DESCRIPTIONS, MODEL_NAMES, views_from_tags
from .sentiment_v2 import CLASSES4, CUE_STATUS, detect_cues, script_info
from .native_refine import NativeRefiner

SENTIMENT_LANGS = {"kn": "Kannada", "ta": "Tamil", "ml": "Malayalam"}
KINDS = ("logreg", "linear_svm")


class NotReady(Exception):
    pass


V1_TO_V2 = {"en": "en", "kn": "kn", "ta": "ta", "ml": "ml", "te": "te", "univ": "univ", "other": "other"}
TAGGER_NOTE = {
    "v1.1": "Token tagger: v1.1 word model + sentence-context decoder, labels mapped to the v2 label space. It is the "
            "default because it scored higher than the v2.0 tagger on the synthetic code-mixed and word-level test "
            "benchmarks (RESULTS_2.0.md). That choice was made after seeing test results: no uncontaminated validation "
            "comparison exists, because v1.1 was trained on the sentences that form v2's validation split.",
    "v2.0": "Token tagger: v2.0 calibrated word model x sentence-context prior x English-lexicon factor "
            "(weights chosen on synthetic validation data).",
}


def _v1_label_to_v2(label: str) -> str:
    base = label[:-4] if label.endswith("_rom") else label
    return V1_TO_V2.get(base, "other_indic")


class NLPService:
    def __init__(self):
        self.lid: LIDSystem | None = None
        self.models: dict[tuple[str, str], object] = {}
        self.errors: list[str] = []
        self._dataset = None
        self._lock = threading.Lock()
        try:
            # The app uses the short-input fusion weight chosen on validation data
            # (experiments/short_text_lid.py); without that file it falls back to 0.
            alpha_file = RESULTS_DIR / "short_text_lid.json"
            alpha = json.loads(alpha_file.read_text(encoding="utf-8"))["selected_alpha"] if alpha_file.exists() else 0.0
            self.lid = LIDSystem.load(short_text_alpha=alpha)
        except FileNotFoundError:
            self.errors.append("LID models missing: run experiments/train_lid.py")
        for lang in SENTIMENT_LANGS:
            for kind in KINDS:
                p = MODELS_DIR / "sentiment" / f"{lang}_{kind}.joblib"
                if p.exists():
                    self.models[(lang, kind)] = joblib.load(p)
        if not self.models:
            self.errors.append("Sentiment models missing: run experiments/run_sentiment.py")
        # Sentiment v2 (research): separate artifacts, used only when a request asks for sentiment_version "v2"
        self.models_v2: dict[tuple[str, str], object] = {}
        self.models_v2_sha: dict[tuple[str, str], str] = {}
        for lang in SENTIMENT_LANGS:
            for kind in KINDS:
                p = MODELS_DIR / "sentiment_v2" / f"{lang}_{kind}.joblib"
                if p.exists():
                    self.models_v2[(lang, kind)] = joblib.load(p)
                    self.models_v2_sha[(lang, kind)] = hashlib.sha256(p.read_bytes()).hexdigest()
        self.lid_v2: LIDv2 | None = None
        try:
            self.lid_v2 = LIDv2.load()
        except FileNotFoundError:
            self.errors.append("LID v2 models missing: run experiments/lid_v2/train_v2.py (final, word, tune-context)")
        self.native_refiner = NativeRefiner.load()   # research, opt-in (native_refine=true); None if not trained
        self.inference_log: list[dict] = []   # in-memory ring buffer: endpoint, latency, status (no text)

    # ---------------------------------------------------------------- status
    def status(self) -> dict:
        return {"lid_ready": self.lid is not None, "sentiment_models": [f"{l}_{k}" for l, k in self.models],
                "short_text_fusion_alpha": self.lid.short_text_alpha if self.lid else None, "errors": self.errors,
                "lid_v2_ready": self.lid_v2 is not None, "transliteration_languages": transliterate.available(),
                "sentiment_v2_models": [f"{l}_{k}" for l, k in self.models_v2],
                "native_refine_ready": self.native_refiner is not None}

    def log(self, endpoint: str, started: float, ok: bool = True) -> None:
        self.inference_log.append({"endpoint": endpoint, "ms": round(1000 * (time.perf_counter() - started), 2),
                                   "ok": ok, "at": time.strftime("%Y-%m-%dT%H:%M:%S")})
        del self.inference_log[:-500]

    def _need_v2(self) -> LIDv2:
        if self.lid_v2 is None:
            raise NotReady("LID v2 models are not trained yet.")
        return self.lid_v2

    def _need_lid(self) -> LIDSystem:
        if self.lid is None:
            raise NotReady("Language-identification models are not trained yet.")
        return self.lid

    # ------------------------------------------------------------------- LID
    def v1_tokens_as_v2(self, text: str) -> list[dict]:
        """v1.1 token tags in the v2 schema (labels mapped to the v2 space, character offsets added)."""
        from .script import TOKEN_RE
        tags = self._need_lid().tag(text)
        spans = list(TOKEN_RE.finditer(text))
        assert len(spans) == len(tags)
        out = []
        for m, t in zip(spans, tags):
            lab = _v1_label_to_v2(t.lang)
            alts = {}
            for k, v in (t.probabilities or {}).items():
                kk = _v1_label_to_v2(k)
                alts[kk] = alts.get(kk, 0.0) + v
            latin = t.script == "Latin" and lab not in ("univ", "other")
            out.append({"token": t.token, "start": m.start(), "end": m.end(), "script": t.script, "label": lab,
                        "probability": t.confidence if latin else None,
                        "probability_type": "heuristic (v1.1 context decoder; not calibrated)" if latin else (
                            "none (rule)" if lab not in ("univ", "other") else None),
                        "uncertain": bool(t.uncertain) and lab != "univ",
                        # The v1.1 decoder returns one decision, not ranked alternatives; the unconstrained
                        # word-model distribution is reported separately (word_model_probabilities).
                        "alternatives": [],
                        "source": "v1.1 word-model + sentence-context decoder" if latin else (
                            "unicode-script" if lab not in ("univ", "other") else "token-type"),
                        "word_model_probabilities": {k: round(v, 4) for k, v in alts.items()} if t.probabilities else None})
        return out

    def _tokens(self, text: str, tagger: str, v2_tokens: list[dict] | None = None) -> list[dict]:
        if tagger == "v2.0":
            return v2_tokens if v2_tokens is not None else self._need_v2().tag(text)
        return self.v1_tokens_as_v2(text)

    def language_identification(self, text: str, version: str = "v1", token_tagger: str = "v1.1",
                                native_refine: bool = False) -> dict:
        r = self._language_identification(text, version, token_tagger)
        if native_refine:     # research, opt-in: separate Hindi/Marathi and Urdu/Sindhi in native script
            if self.native_refiner is None:
                raise NotReady("Native-script refinement models are not trained (experiments/native_script/train_native_refine.py).")
            r = {**r, "native_script_refinement": self.native_refiner.refine(text)}
        return r

    def _language_identification(self, text: str, version: str = "v1", token_tagger: str = "v1.1") -> dict:
        if version == "v2":
            r = self._need_v2().identify(text, tokens=token_tagger == "v2.0")
            r["tokens"] = self._tokens(text, token_tagger, r.get("tokens"))
            counts: dict[str, int] = {}
            for t in r["tokens"]:
                if t["label"] in V2_NAMES and t["label"] not in ("univ", "other", "uncertain", "unknown"):
                    counts[t["label"]] = counts.get(t["label"], 0) + 1
            r["token_language_counts"] = counts
            r["token_tagger"] = {"id": token_tagger, "note": TAGGER_NOTE[token_tagger]}
            return r
        return self._need_lid().identify(text)

    def code_mixing_v2(self, text: str, token_tagger: str = "v1.1") -> dict:
        lid = self._need_v2()
        sent = lid.identify(text, explain=False, tokens=token_tagger == "v2.0")
        tags = self._tokens(text, token_tagger, sent.pop("tokens", None))
        m = codemix.metrics_v2([t["label"] for t in tags], [t["uncertain"] for t in tags])
        return {"model_version": "lid-v2.0", "token_tagger": {"id": token_tagger, "note": TAGGER_NOTE[token_tagger]},
                "tokens": tags, "metrics": m,
                "sentence": {k: sent[k] for k in ("label", "forced_label", "status", "probability", "probability_type",
                                                  "decision_source", "text_type")},
                "uncertain_tokens": [i for i, t in enumerate(tags) if t["uncertain"] and t["label"] not in ("univ",)],
                "definitions": codemix.METRIC_DEFINITIONS, "language_names": V2_NAMES,
                "limitations": ["Token confidence is a heuristic score, not a calibrated probability.",
                                "Token-level accuracy has been measured only on SYNTHETIC code-mixed sentences; the "
                                "human-annotated gold set is not complete."]}

    def code_mixing(self, text: str, version: str = "v1", token_tagger: str = "v1.1") -> dict:
        if version == "v2":
            return self.code_mixing_v2(text, token_tagger)
        lid = self._need_lid()
        tags = lid.tag(text)
        langs = [t.lang for t in tags]
        stats = codemix.stats(langs)
        views = views_from_tags(text, tags)
        return {
            "tokens": [t.__dict__ for t in tags],
            "stats": stats,
            "script_mixing": codemix.scripts_mixing([(t.lang, t.script) for t in tags]),
            "normalized": {"basic": views["basic"], "language_aware": views["norm"]},
            "normalization_rules": FOLD_RULES_DOC,
            "uncertain_tokens": sum(t.uncertain for t in tags if t.lang != "univ"),
            "language_names": LANG_NAMES,
        }

    # ------------------------------------------------------------- sentiment
    def route(self, text: str, language: str, lid_version: str = "v1") -> dict:
        lid = self._need_lid()
        if language != "auto":
            return {"language": language, "source": "user-selected", "lid": None}
        if lid_version == "v2":
            r = self._need_v2().identify(text, explain=False, tokens=False)
            lab = r["forced_label"] or "unknown"   # best guess; abstention is reported as `uncertain`
            info = {"primary_language": lab, "primary_language_name": V2_NAMES[lab], "confidence": r["probability"],
                    "uncertain": r["status"] != "predicted", "status": r["status"], "model_version": "lid-v2.0"}
            return {"language": lab if lab in SENTIMENT_LANGS else None, "source": "lid-v2", "lid": info}
        ident = lid.identify(text)
        base = ident["primary_language"].replace("_rom", "")
        if base in SENTIMENT_LANGS:
            return {"language": base, "source": "lid", "lid": {k: ident[k] for k in
                    ("primary_language", "primary_language_name", "confidence", "uncertain")}}
        return {"language": None, "source": "lid", "lid": {k: ident[k] for k in
                ("primary_language", "primary_language_name", "confidence", "uncertain")}}

    def sentiment(self, text: str, model: str = "logreg", language: str = "auto", lid_version: str = "v1") -> dict:
        r = self.route(text, language, lid_version)
        if r["language"] is None:
            return {"supported": False, "routing": r,
                    "message": f"Detected {r['lid']['primary_language_name']}. Sentiment models were trained only "
                               "on Kannada, Tamil and Malayalam (DravidianCodeMix). Choose a model language "
                               "manually to run an out-of-distribution prediction."}
        m = self.models.get((r["language"], model))
        if m is None:
            raise NotReady(f"Model {r['language']}_{model} is not trained.")
        out = m.predict(text, self.lid)
        out.update({"supported": True, "routing": r, "language_name": SENTIMENT_LANGS[r["language"]],
                    "feature_config_description": CONFIG_DESCRIPTIONS[out["feature_config"]],
                    "test_macro_f1": m.meta["test_metrics"]["macro_f1"]})
        return out

    def compare(self, text: str, language: str = "auto") -> dict:
        r = self.route(text, language)
        if r["language"] is None:
            return {"supported": False, "routing": r, "results": []}
        res = []
        for kind in KINDS:
            m = self.models.get((r["language"], kind))
            if m is not None:
                p = m.predict(text, self.lid)
                p["test_macro_f1"] = m.meta["test_metrics"]["macro_f1"]
                p["test_accuracy"] = m.meta["test_metrics"]["accuracy"]
                res.append(p)
        return {"supported": True, "routing": r, "language_name": SENTIMENT_LANGS[r["language"]], "results": res,
                "agree": len({x["label"] for x in res}) == 1}

    def analyze(self, text: str, model: str = "logreg", language: str = "auto") -> dict:
        return {"language_identification": self.language_identification(text), "code_mixing": self.code_mixing(text),
                "sentiment": self.sentiment(text, model, language)}

    # ------------------------------------------------------- sentiment v2
    def _v2_language_block(self, text: str, r: dict, language: str) -> tuple[dict, list[dict]]:
        """Detected language (always measured, also when a language is forced) and v2-only warnings (decision D7)."""
        from .script import tokenize
        warnings = []
        if r["lid"] is not None:
            det, name, conf = r["lid"]["primary_language"], r["lid"]["primary_language_name"], r["lid"]["confidence"]
        else:
            ident = self._need_lid().identify(text)
            det, name, conf = ident["primary_language"], ident["primary_language_name"], ident["confidence"]
        base = det.replace("_rom", "")
        if language != "auto" and base != language:
            if base in SENTIMENT_LANGS:
                warnings.append({"code": "language_mismatch", "message": f"LID detects {name}, but the {SENTIMENT_LANGS[language]} model "
                                 f"was selected manually.", "detected": base, "selected": language})
            else:
                warnings.append({"code": "unsupported_language_forced", "message": f"LID detects {name}; no sentiment model exists for it. "
                                 f"The {SENTIMENT_LANGS[language]} model's output is out of distribution.", "detected": det, "selected": language})
        n_words = sum(1 for t in tokenize(text) if any(c.isalnum() for c in t))
        if n_words <= 2:
            warnings.append({"code": "very_short_input", "message": f"Only {n_words} word(s): predictions on very short inputs are less reliable."})
        return ({"detected": det, "detected_name": name, "lid_confidence": conf, "selected_by": "user" if language != "auto" else r["source"],
                 "model_language": r["language"]}, warnings)

    def sentiment_v2(self, text: str, model: str = "logreg", language: str = "auto", lid_version: str = "v1", abstain: bool = True) -> dict:
        r = self.route(text, language, lid_version)
        lang_block, warnings = self._v2_language_block(text, r, language)
        common = {"sentiment_version": "v2", "routing": r, "script": script_info(text), "language": lang_block}
        if r["language"] is None:
            return {"supported": False, **common, "warnings": warnings,
                    "message": f"Detected {r['lid']['primary_language_name']}. Sentiment models exist only for Kannada, Tamil and "
                               "Malayalam (DravidianCodeMix). Choose a model language manually to run an out-of-distribution prediction."}
        m = self.models_v2.get((r["language"], model))
        if m is None:
            raise NotReady(f"Sentiment v2 model {r['language']}_{model} is not trained (run experiments/sentiment_v2_research/stage4/train_v2.py).")
        out = m.predict(text, self.lid, abstain)
        if out["abstained"]:
            warnings.append({"code": "low_confidence", "message": out["abstention"]["reason"] + ": treat the label as a best guess."})
        cues = detect_cues(text, r["language"])
        cfg = out["feature_config"].replace("+cues", "")
        out.update({"supported": True, **common, "language_name": SENTIMENT_LANGS[r["language"]],
                    "feature_config_description": CONFIG_DESCRIPTIONS[cfg] + (" + negation/contrast cue features" if m.cues else ""),
                    "test_macro_f1": m.meta["test_4class_macro_f1"],
                    "model_version": m.meta["model_version"], "artifact_sha256_16": self.models_v2_sha[(r["language"], model)][:16],
                    "licence_note": m.meta["licence_note"], "warnings": warnings,
                    "linguistic_evidence": {**cues, "used_by_model": bool(m.cues), "status": CUE_STATUS[r["language"]],
                                            "method": "Rule-based cue detection; cues are evidence, not the reason for the prediction."},
                    "model_metrics": {"dataset": f"DravidianCodeMix-2020 {r['language']} test (4-class, v2 cleaning)",
                                      "macro_f1": m.meta["test_4class_macro_f1"],
                                      "note": "Model-level held-out score. Not a reliability estimate for this prediction."}})
        return out

    def compare_v2(self, text: str, language: str = "auto", lid_version: str = "v1", abstain: bool = True) -> dict:
        res = [self.sentiment_v2(text, kind, language, lid_version, abstain) for kind in KINDS]
        if not res[0]["supported"]:
            return {"supported": False, "sentiment_version": "v2", "routing": res[0]["routing"], "results": [],
                    "warnings": res[0].get("warnings", [])}
        return {"supported": True, "sentiment_version": "v2", "routing": res[0]["routing"], "language_name": res[0]["language_name"],
                "results": res, "agree": len({x["label"] for x in res}) == 1}

    def analyze_v2(self, text: str, model: str = "logreg", language: str = "auto", lid_version: str = "v1", abstain: bool = True) -> dict:
        return {"language_identification": self.language_identification(text), "code_mixing": self.code_mixing(text),
                "sentiment": self.sentiment_v2(text, model, language, lid_version, abstain)}

    def batch(self, texts: list, model: str, language: str, lid_version: str, sentiment_version: str, abstain: bool) -> dict:
        t0 = time.perf_counter()
        results, counts = [], {}
        for i, t in enumerate(texts):
            if not isinstance(t, str) or not t.strip():
                results.append({"index": i, "ok": False, "error": {"code": "blank", "message": "text must contain at least one non-space character"}})
                continue
            if len(t) > 2000:
                results.append({"index": i, "ok": False, "error": {"code": "too_long", "message": "text must be at most 2000 characters"}})
                continue
            try:
                r = (self.sentiment_v2(t, model, language, lid_version, abstain) if sentiment_version == "v2"
                     else self.sentiment(t, model, language, lid_version))
            except NotReady as e:
                results.append({"index": i, "ok": False, "error": {"code": "not_ready", "message": str(e)}})
                continue
            results.append({"index": i, "ok": True, **r})
            if r.get("supported"):
                counts[r["label"]] = counts.get(r["label"], 0) + 1
        ok = [r for r in results if r["ok"]]
        return {"sentiment_version": sentiment_version, "n": len(texts), "results": results,
                "summary": {"label_counts": counts, "abstained": sum(1 for r in ok if r.get("abstained")),
                            "unsupported": sum(1 for r in ok if not r.get("supported")), "errors": len(results) - len(ok)},
                "ms": round(1000 * (time.perf_counter() - t0), 1)}

    def _v2_results(self, lang: str) -> dict:
        p = RESULTS_DIR.parent / "sentiment_v2_research" / "stage4" / "results" / f"{lang}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def models_info_v2(self) -> list[dict]:
        out = []
        for (lang, kind), m in sorted(self.models_v2.items()):
            ev = self._v2_results(lang).get("models", {}).get(kind, {})
            cand = {k: v for k, v in ev.get("kn_candidate", {}).items() if k != "predictions"}
            out.append({"id": f"{lang}_{kind}", "sentiment_version": "v2", "language": lang, "language_name": SENTIMENT_LANGS[lang],
                        "model": MODEL_NAMES[kind], "model_kind": kind, "feature_config": m.config + ("+cues" if m.cues else ""),
                        "classes": m.classes, "C": m.meta["C"], "train_size": m.meta["n_train"], "model_version": m.meta["model_version"],
                        "artifact_sha256_16": self.models_v2_sha[(lang, kind)][:16], "licence_note": m.meta["licence_note"],
                        "temperature": m.meta["temperature"], "abstention_threshold": m.meta["tau"],
                        "dev_macro_f1": m.meta["dev_macro_f1_4"], "n_features": len(m._names),
                        "test_metrics": ev.get("test_4class"),
                        "evaluation": {k: ev.get(k) for k in ("selected", "abstention", "v1_test_rows", "indicsentiment")},
                        "kn_candidate": cand or None})
        return out

    def sentiment_v2_info(self) -> dict:
        abl = RESULTS_DIR.parent / "sentiment_v2_research" / "stage4" / "results" / "kn_wiki_ablation.json"
        return {"sentiment_version": "v2", "status": "RESEARCH", "classes": CLASSES4, "models": self.models_info_v2(),
                "ablations": {"kn_wikipedia_weak_neutral": json.loads(abl.read_text(encoding="utf-8")) if abl.exists() else None},
                "cue_detection": CUE_STATUS, "emotion": "PLANNED (no labelled emotion data; not implemented)",
                "limitations": [
                    "Selected and calibrated on DravidianCodeMix dev only (YouTube comments); other domains are evaluated, not tuned.",
                    "Kannada candidate results are provisional: the 357-row set is unfrozen until a second annotator has reviewed it.",
                    "Kannada DravidianCodeMix test is development-contaminated (decision D2).",
                    "IndicSentiment is binary and translated: it measures positive/negative transfer only.",
                    "Tamil and Malayalam negation/contrast cue lists are unvalidated.",
                    "Models trained with transliteration augmentation are research-only (Dakshina CC BY-SA 4.0, decision D8)."]}

    # -------------------------------------------------------- models / results
    def models_info(self) -> list[dict]:
        out = []
        for (lang, kind), m in sorted(self.models.items()):
            out.append({"id": f"{lang}_{kind}", "language": lang, "language_name": SENTIMENT_LANGS[lang],
                        "model": MODEL_NAMES[kind], "model_kind": kind, "feature_config": m.config,
                        "feature_config_description": CONFIG_DESCRIPTIONS[m.config], "C": m.meta["C"],
                        "train_size": m.meta["train_size"], "dev_macro_f1": m.meta["dev_macro_f1"],
                        "test_metrics": {k: m.meta["test_metrics"][k] for k in
                                         ("accuracy", "macro_precision", "macro_recall", "macro_f1", "per_class",
                                          "confusion_matrix", "n")},
                        "n_features": len(m._names)})
        return out

    def global_features(self, model_id: str, n: int = 20, sentiment_version: str = "v1") -> dict:
        lang, _, kind = model_id.partition("_")
        m = (self.models_v2 if sentiment_version == "v2" else self.models).get((lang, kind))
        if m is None:
            raise KeyError(model_id)
        return {"id": model_id, "classes": m.classes, "features": m.global_top_features(n)}

    def results(self) -> dict:
        out = {}
        for name in ("lid_results", "sentiment_results", "dataset_audit"):
            p = RESULTS_DIR / f"{name}.json"
            out[name] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
        return out

    # ---------------------------------------------------------------- dataset
    def dataset(self):
        with self._lock:
            if self._dataset is None:
                from .data import clean_for_sentiment, load_all
                df, _ = clean_for_sentiment(load_all())
                self._dataset = df[["text", "raw_label", "label", "lang", "split", "text_type"]].reset_index(drop=True)
            return self._dataset

    def samples(self, lang=None, label=None, text_type=None, split=None, q=None, offset=0, limit=25) -> dict:
        df = self.dataset()
        for col, val in (("lang", lang), ("label", label), ("text_type", text_type), ("split", split)):
            if val:
                df = df[df[col] == val]
        if q:
            df = df[df.text.str.contains(q, case=False, regex=False)]
        page = df.iloc[offset:offset + limit]
        return {"total": int(len(df)), "offset": offset, "limit": limit, "rows": page.to_dict(orient="records")}

    # ---------------------------------------------------- NLP Lab 2.0 modules
    def transliterate(self, text: str, language: str, k: int = 5) -> dict:
        if language not in transliterate.available():
            raise NotReady(f"Transliteration model for {language} is not trained.")
        out = transliterate.transliterate_text(text, language, k)
        if self.lid is not None:
            tags = self.v1_tokens_as_v2(text)
            by_start = {t["start"]: t for t in tags}
            for w in out["words"]:
                t = by_start.get(w["start"])
                if t is not None:
                    w["lid_label"] = t["label"]
                    w["lid_note"] = None if t["label"] == language else (
                        f"LID tags this word as {V2_NAMES.get(t['label'], t['label'])}; it may not be {transliterate.LANGS[language]}.")
        return out

    def keywords(self, text: str, method: str, top: int) -> dict:
        return textmine.keywords(text, method, top)

    def topics(self, docs: list[str], n_topics: int, method: str) -> dict:
        return textmine.topics(docs, n_topics, method)

    def similarity(self, texts: list[str]) -> dict:
        return textmine.similarity(texts)

    def summarize(self, text: str, n_sentences: int | None, ratio: float | None) -> dict:
        return textmine.summarize(text, n_sentences, ratio)

    def registry(self) -> dict:
        return registry.load()

    def modules(self) -> list[dict]:
        return registry.modules(self)

    def lid_v2_info(self) -> dict:
        return self._need_v2().info()

    def romanized(self, text: str) -> dict:
        """Romanized Dravidian view: per-token LID v2 label, basic normalisation and the spelling-variant key."""
        from .normalize import FOLD_RULES_DOC, basic_normalize_token, romanized_fold
        sent = self.language_identification(text, "v2", "v1.1")
        rows = []
        for t in sent["tokens"]:
            b = basic_normalize_token(t["token"])
            indic = t["label"] in ("kn", "ta", "ml", "te", "other_indic") and t["script"] == "Latin"
            fold = romanized_fold(b) if indic else b
            rows.append({**{k: t[k] for k in ("token", "start", "end", "script", "label", "probability", "uncertain")},
                         "basic": b, "variant_key": fold, "folded": fold != b})
        return {"sentence": {k: sent.get(k) for k in ("label", "forced_label", "status", "probability", "probability_type",
                                                      "probabilities", "alternatives", "threshold", "short_input",
                                                      "decision_source", "explanation", "notes")},
                "tokens": rows, "fold_rules": FOLD_RULES_DOC, "token_tagger": sent["token_tagger"],
                "note": "The variant key is applied only to Latin words tagged as Indic: English words keep their "
                        "spelling. Two spellings with the same key are treated as one word by language-aware "
                        "normalisation."}

    def lid_benchmarks(self) -> dict:
        p = RESULTS_DIR / "lid_v2" / "comparison_report.json"
        if not p.exists():
            raise NotReady("Run experiments/lid_v2/compare_report.py to build the LID benchmark report.")
        return json.loads(p.read_text(encoding="utf-8"))

    def research_v2(self) -> dict:
        tl = {}
        for p in sorted((RESULTS_DIR / "transliteration").glob("*.json")):
            tl[p.stem] = json.loads(p.read_text(encoding="utf-8"))
        rp = RESULTS_DIR / "sentiment_v2" / "routing_comparison.json"
        return {"transliteration": tl,
                "sentiment_routing": json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else None}

    def research_file(self, name: str) -> dict:
        p = RESULTS_DIR / name
        if not p.exists():
            raise NotReady(f"{name} missing: run experiments/build_research_index.py")
        return json.loads(p.read_text(encoding="utf-8"))
