"""Golden-response regression check: run one fixed request set against a backend tree and record every response.

    python scripts/audit/golden_compare.py record <backend-root> <out.jsonl>
    python scripts/audit/golden_compare.py diff <baseline.jsonl> <candidate.jsonl> <report.json>

`record` imports the FastAPI app from <backend-root>/backend in-process (TestClient; no server, no network) and
sends ~300 requests covering every endpoint and option that existed at the baseline: LID v1/v2 (both token
taggers), code-mixing v1/v2, sentiment v1 (both models, every language choice, both routers), compare, analyze,
romanized, transliteration (4 languages), keywords (3 methods), topics (2 methods), similarity, summarisation,
models/features/results/datasets/samples, registry, modules, benchmarks, research, inventory, experiments, status,
health and validation errors. Volatile fields (timestamps, latencies) are masked. `diff` compares two recordings
request by request and classifies every difference.
"""
from __future__ import annotations

import json, os, sys

TEXTS = [
    ("kn native", "ನಾನು ಇವತ್ತು ಆಫೀಸಿಗೆ ಹೋಗಬೇಕು"), ("kn romanized", "nan office ge hogbeku today"),
    ("kn mixed script", "ನಾನು today ತುಂಬಾ busy ಇದ್ದೀನಿ"), ("kn short", "Yeno hengidiyaa"),
    ("ta native", "நான் இன்று அலுவலகம் செல்ல வேண்டும்"), ("ta romanized", "naan inniki office ku poganum"),
    ("ml native", "ഞാൻ ഇന്ന് ഓഫീസിൽ പോകണം"), ("ml romanized", "Padam kollam, pakshe climax mosham aayi"),
    ("te native", "నేను ఈ రోజు ఆఫీసుకు వెళ్ళాలి"), ("te romanized", "meeru ela unnaru"),
    ("hi native", "मैं आज दफ्तर जा रहा हूँ"), ("hi romanized", "main aaj office ja raha hoon"),
    ("mr native", "मी आज ऑफिसला जाणार आहे"), ("bn native", "আমি আজ অফিসে যাব"), ("bn romanized", "ami aaj office jabo"),
    ("gu native", "હું આજે ઓફિસ જઈશ"), ("pa native", "ਮੈਂ ਅੱਜ ਦਫ਼ਤਰ ਜਾਵਾਂਗਾ"), ("ur native", "میں آج دفتر جاؤں گا"),
    ("si native", "මම අද කාර්යාලයට යනවා"), ("en", "I am going to the office today"),
    ("en short", "nan"), ("numbers", "123 !!"), ("emoji", "😍😍🔥"), ("url", "see https://example.com @user #tag"),
    ("long kn", "ಚಿತ್ರ ತುಂಬಾ ಚೆನ್ನಾಗಿದೆ " * 40), ("code-mixed ta-en", "Trailer semma mass, waiting for the movie"),
]
DOCS = ["ECHO identifies languages in Kannada and Tamil text.", "Code-mixing metrics measure how languages are mixed.",
        "Transliteration converts romanized words into native script.", "Sentiment models classify YouTube comments.",
        "Language identification uses character n-grams and logistic regression."]
MASK = {"started_at", "at", "ms", "latency_ms", "seconds", "generated_at", "elapsed_ms"}


def requests():
    R = []
    R.append(("GET", "/api/health", None)); R.append(("GET", "/api/nlp/status", None))
    for name, t in TEXTS:
        R.append(("POST", "/api/nlp/language-identification", {"text": t}))
        for tagger in ("v1.1", "v2.0"):
            R.append(("POST", "/api/nlp/language-identification", {"text": t, "version": "v2", "token_tagger": tagger}))
            R.append(("POST", "/api/nlp/code-mixing", {"text": t, "version": "v2", "token_tagger": tagger}))
        R.append(("POST", "/api/nlp/code-mixing", {"text": t}))
        R.append(("POST", "/api/nlp/romanized/normalize", {"text": t}))
        for model in ("logreg", "linear_svm"):
            R.append(("POST", "/api/nlp/sentiment", {"text": t, "model": model}))
            R.append(("POST", "/api/nlp/sentiment", {"text": t, "model": model, "lid_version": "v2"}))
        for lang in ("kn", "ta", "ml"):
            R.append(("POST", "/api/nlp/sentiment", {"text": t, "language": lang}))
        R.append(("POST", "/api/nlp/compare", {"text": t}))
        R.append(("POST", "/api/nlp/analyze", {"text": t, "model": "linear_svm"}))
    for lang, w in (("kn", "nanu office ge hogbeku"), ("ta", "naan veetuku poren"), ("ml", "njan veettil poyi"), ("te", "nenu intiki veltunna")):
        R.append(("POST", "/api/nlp/transliterate", {"text": w, "language": lang, "k": 5}))
    long_text = " ".join(DOCS * 3)
    for m in ("tfidf", "yake", "textrank"):
        R.append(("POST", "/api/nlp/keywords", {"text": long_text, "method": m, "top": 8}))
        R.append(("POST", "/api/nlp/keywords", {"text": "ಕನ್ನಡ ಭಾಷೆ ದ್ರಾವಿಡ ಭಾಷಾ ಕುಟುಂಬಕ್ಕೆ ಸೇರಿದೆ. ಕನ್ನಡ ಸಾಹಿತ್ಯ ಪ್ರಾಚೀನವಾಗಿದೆ.", "method": m}))
    for m in ("lda", "nmf"):
        R.append(("POST", "/api/nlp/topics", {"documents": DOCS * 2, "n_topics": 2, "method": m}))
    R.append(("POST", "/api/nlp/topics", {"documents": ["the the the", "and and"], "n_topics": 2}))
    R.append(("POST", "/api/nlp/similarity", {"texts": DOCS[:4]}))
    R.append(("POST", "/api/nlp/similarity", {"texts": ["nan office ge hogbeku", "naan office ge hogbeku", "totally different"]}))
    R.append(("POST", "/api/nlp/summarize", {"text": long_text, "n_sentences": 2}))
    R.append(("POST", "/api/nlp/summarize", {"text": long_text, "ratio": 0.3}))
    for path in ("/api/nlp/models", "/api/nlp/results", "/api/nlp/datasets", "/api/nlp/lid/v2/info", "/api/nlp/registry", "/api/nlp/modules",
                 "/api/nlp/benchmarks/lid", "/api/nlp/research/v2", "/api/nlp/datasets/inventory", "/api/nlp/experiments"):
        R.append(("GET", path, None))
    for mid in ("kn_logreg", "kn_linear_svm", "ta_logreg", "ta_linear_svm", "ml_logreg", "ml_linear_svm"):
        R.append(("GET", f"/api/nlp/models/{mid}/features?n=10", None))
    R.append(("GET", "/api/nlp/models/xx_logreg/features", None))
    for q in ("lang=kn&label=negative&limit=5", "lang=ta&text_type=native&split=test&limit=3", "q=super&limit=4&offset=2", "lang=ml&label=neutral&limit=2"):
        R.append(("GET", "/api/nlp/datasets/samples?" + q, None))
    # validation and error handling
    for body in ({"text": ""}, {"text": "   "}, {"text": "a" * 2001}, {"text": "x", "model": "bert"}, {"text": "x", "language": "te"}, {}):
        R.append(("POST", "/api/nlp/sentiment", body))
    R.append(("POST", "/api/nlp/language-identification", {"text": "x", "version": "v3"}))
    R.append(("POST", "/api/nlp/transliterate", {"text": "x", "language": "hi"}))
    R.append(("POST", "/api/nlp/keywords", {"text": "x", "method": "bm25"}))
    R.append(("POST", "/api/nlp/topics", {"documents": [], "n_topics": 2}))
    R.append(("POST", "/api/nlp/similarity", {"texts": ["only one"]}))
    R.append(("POST", "/api/nlp/summarize", {"text": "x", "n_sentences": 0}))
    R.append(("GET", "/api/nlp/inference-log?n=0", None))
    R.append(("POST", "/api/companion/chat", {"message": "hi"}))
    R.append(("GET", "/api/does-not-exist", None))
    return R


def mask(o):
    if isinstance(o, dict):
        return {k: ("<masked>" if k in MASK else mask(v)) for k, v in o.items()}
    if isinstance(o, list):
        return [mask(x) for x in o]
    return o


def record(root: str, out: str) -> None:
    sys.path.insert(0, os.path.join(root, "backend"))
    os.chdir(root)
    from fastapi.testclient import TestClient
    from app.main import create_app
    with TestClient(create_app()) as c, open(out, "w", encoding="utf-8") as f:
        for i, (m, path, body) in enumerate(requests()):
            r = c.request(m, path, json=body) if body is not None else c.request(m, path)
            try:
                payload = r.json()
            except Exception:
                payload = r.text[:500]
            f.write(json.dumps({"i": i, "method": m, "path": path, "body": body, "status": r.status_code, "json": mask(payload)},
                               ensure_ascii=False, sort_keys=True) + "\n")
    print("recorded", out)


def diff(a: str, b: str, report: str) -> None:
    A = [json.loads(l) for l in open(a, encoding="utf-8")]
    B = [json.loads(l) for l in open(b, encoding="utf-8")]
    assert len(A) == len(B)
    same, diffs = 0, []
    for x, y in zip(A, B):
        if x["status"] == y["status"] and x["json"] == y["json"]:
            same += 1
            continue
        kind = "other"
        if isinstance(x["json"], dict) and isinstance(y["json"], dict):
            added = set(y["json"]) - set(x["json"]); removed = set(x["json"]) - set(y["json"])
            changed = [k for k in set(x["json"]) & set(y["json"]) if x["json"][k] != y["json"][k]]
            kind = {"added_keys": sorted(added), "removed_keys": sorted(removed), "changed_keys": sorted(changed)}
        diffs.append({"i": x["i"], "method": x["method"], "path": x["path"], "body": x["body"], "status": [x["status"], y["status"]], "difference": kind})
    rep = {"requests": len(A), "identical": same, "different": len(diffs), "diffs": diffs}
    open(report, "w", encoding="utf-8").write(json.dumps(rep, ensure_ascii=False, indent=1))
    print(json.dumps({k: rep[k] for k in ("requests", "identical", "different")}))
    for d in diffs[:40]:
        print(" ", d["method"], d["path"], json.dumps(d["body"], ensure_ascii=False)[:60] if d["body"] else "", d["status"], d["difference"])


if __name__ == "__main__":
    if sys.argv[1] == "record":
        record(sys.argv[2], sys.argv[3])
    else:
        diff(sys.argv[2], sys.argv[3], sys.argv[4])
