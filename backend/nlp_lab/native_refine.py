"""Native-script language refinement (research, opt-in): Hindi vs Marathi in Devanagari, Urdu vs Sindhi in Arabic script.

The default native-script decision is a Unicode-block rule (script.NATIVE_SCRIPT_LANG): it cannot separate two languages
that share a script, so it reports Devanagari as Hindi and Arabic script as Urdu. These two binary character n-gram
models (experiments/native_script/train_native_refine.py) give a calibrated decision with abstention. They are used only
when a language-identification request sets `native_refine: true`; default responses are unchanged.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import joblib
import numpy as np

from .paths import MODELS_DIR, RESULTS_DIR
from .script import script_profile

MODEL_DIR = MODELS_DIR / "native_script" / "v1"
SCRIPT_MODEL = {"Devanagari": "deva", "Arabic": "arab"}
NAMES = {"hi": "Hindi", "mr": "Marathi", "ur": "Urdu", "sd": "Sindhi"}
BLOCKS = {"Devanagari": re.compile("[\u0900-\u097F\uA8E0-\uA8FF]"),
          "Arabic": re.compile("[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")}


class NativeRefiner:
    def __init__(self, bundles: dict):
        self.bundles = bundles
        rp = RESULTS_DIR / "native_script" / "v1.json"
        self.results = json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else None

    @classmethod
    def load(cls) -> "NativeRefiner | None":
        bundles = {k: joblib.load(MODEL_DIR / f"{k}.joblib") for k in ("deva", "arab") if (MODEL_DIR / f"{k}.joblib").exists()}
        return cls(bundles) if bundles else None

    def refine(self, text: str) -> dict:
        prof = script_profile(text)
        dist = prof.get("distribution", {}) or {}
        script = max(dist, key=dist.get) if dist else None
        key = SCRIPT_MODEL.get(script)
        if key is None or key not in self.bundles:
            return {"applies": False, "script": script,
                    "reason": "Only Devanagari (Hindi/Marathi) and Arabic-script (Urdu/Sindhi) text needs refinement; other "
                              "native scripts identify their language directly."}
        b = self.bundles[key]
        native = " ".join(t for t in text.split() if BLOCKS[script].search(t)) or text   # the words written in that script
        z = float(b["pipeline"].decision_function([native])[0])
        p1 = 1 / (1 + np.exp(-z / b["temperature"]))
        probs = {b["classes"][0]: round(float(1 - p1), 4), b["classes"][1]: round(float(p1), 4)}
        label = max(probs, key=probs.get)
        short = len(native.split()) <= 3
        tau = b["tau_short"] if short else b["tau"]
        ok = probs[label] >= tau
        ev = (self.results or {}).get("models", {}).get(key, {}).get("test", {})
        return {"applies": True, "script": script, "label": label if ok else "uncertain", "best_guess": label,
                "label_name": NAMES[label], "status": "predicted" if ok else "uncertain", "probabilities": probs,
                "probability_type": "calibrated (temperature fitted on validation)", "threshold": round(float(tau), 4),
                "short_input": short, "model_version": b["version"], "licence_note": b["licence_note"],
                "evaluation": {k: {m: v[m] for m in ("n", "accuracy", "coverage_at_tau", "selective_accuracy")} for k, v in ev.items()},
                "note": "Research refinement. The default response keeps the script-rule label."}
