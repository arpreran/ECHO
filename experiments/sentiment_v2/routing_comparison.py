"""Sentiment end-to-end with LID v1 vs LID v2 language routing (no sentiment model is retrained).

    python experiments/sentiment_v2/routing_comparison.py

Data: cleaned DravidianCodeMix-2020 TEST split (nlp_lab.data.clean_for_sentiment; same cleaning as
experiments/run_sentiment.py). For each comment the deployed per-language sentiment model (logreg and
linear_svm) is chosen by (a) the gold language (oracle), (b) LID v1.1 routing, (c) LID v2.0 routing.
A comment routed to a language without a sentiment model gets no prediction and counts as an error
(coverage is reported). Sentiment features are unchanged (LID v1 tags, as the models were trained).
Output: experiments/results/sentiment_v2/routing_comparison.json
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend")); sys.path.insert(0, str(ROOT / "experiments" / "lid_v2"))
import common as C  # noqa: E402
from nlp_lab.data import clean_for_sentiment, load_all  # noqa: E402
from nlp_lab.service import NLPService  # noqa: E402

OUT = ROOT / "experiments" / "results" / "sentiment_v2"


def main():
    t0 = time.time()
    svc = NLPService()
    df, _ = clean_for_sentiment(load_all())
    test = df[df.split == "test"].reset_index(drop=True)
    res = {"n_test": len(test), "by_language_n": test.lang.value_counts().to_dict(), "models": {}}
    routes = {"v1": [svc.route(t, "auto", "v1")["language"] for t in test.text],
              "v2": [svc.route(t, "auto", "v2")["language"] for t in test.text]}
    for v, r in routes.items():
        res[f"routing_accuracy_{v}"] = round(float(np.mean([a == b for a, b in zip(r, test.lang)])), 4)
        res[f"routing_coverage_{v}"] = round(float(np.mean([a is not None for a in r])), 4)
        res[f"routing_accuracy_{v}_by_language"] = {
            l: round(float(np.mean([a == l for a, g in zip(r, test.lang) if g == l])), 4) for l in ("kn", "ta", "ml")}
    # where each gold language is routed (None = a language without a sentiment model: en, te, other_indic, ...)
    raw = {"v1": [svc.route(t, "auto", "v1")["lid"]["primary_language"] for t in test.text],
           "v2": [svc.route(t, "auto", "v2")["lid"]["primary_language"] for t in test.text]}
    from collections import Counter
    res["route_distribution"] = {v: {l: dict(Counter(x for x, g in zip(raw[v], test.lang) if g == l).most_common())
                                     for l in ("kn", "ta", "ml")} for v in raw}
    for kind in ("logreg", "linear_svm"):
        cache = {}

        def pred(text, lang):
            if lang is None:
                return "no_prediction"
            key = (text, lang)
            if key not in cache:
                cache[key] = svc.models[(lang, kind)].predict(text, svc.lid)["label"]
            return cache[key]
        out = {}
        for name, langs in (("oracle", list(test.lang)), ("lid_v1", routes["v1"]), ("lid_v2", routes["v2"])):
            p = [pred(t, l) for t, l in zip(test.text, langs)]
            per = {}
            for l in ("kn", "ta", "ml"):
                idx = [i for i, g in enumerate(test.lang) if g == l]
                m = C.classification_metrics([test.label[i] for i in idx], [p[i] for i in idx],
                                             ["negative", "neutral", "positive"])
                per[l] = {k: m[k] for k in ("n", "accuracy", "macro_f1", "weighted_f1")}
            m = C.classification_metrics(list(test.label), p, ["negative", "neutral", "positive"])
            out[name] = {"pooled": {k: m[k] for k in ("n", "accuracy", "macro_f1", "weighted_f1")}, "by_language": per}
        res["models"][kind] = out
        print(kind, {k: v["pooled"]["macro_f1"] for k, v in out.items()}, flush=True)
    res["notes"] = ["macro-F1 over negative/neutral/positive (all present); 'no_prediction' counts as an error.",
                    "Gold language = the DravidianCodeMix file the comment came from (the thread's language), not the "
                    "language of the text: some 'Kannada' comments are entirely English, which LID v2 labels en.",
                    "Deployed sentiment models are unchanged; only the routing LID differs."]
    res["seconds"] = round(time.time() - t0, 1)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "routing_comparison.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k.startswith("routing")}, indent=1))


if __name__ == "__main__":
    main()
