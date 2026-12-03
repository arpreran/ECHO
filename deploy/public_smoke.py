"""Smoke-test a deployed ECHO (local container or public URL) over plain HTTPS: every module once, plus hardening.

    python deploy/public_smoke.py https://<your-url>        (stdlib only; any Python 3.9+)

Checks: health and all models loaded; LID v1/v2 + native refiner; code-mixing; romanized; transliteration (4);
Sentiment v1 (unchanged contract keys) and v2 (opt-in, 4 classes); compare; batch; keywords/topics/similarity/
summaries; registry/benchmarks/datasets; frontend routes return the app; API docs and schema are NOT exposed;
no local filesystem paths in responses. Prints PASS/FAIL per check and latency. Writes nothing.
"""
from __future__ import annotations

import json, re, sys, time, urllib.request

B = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:18012"
ok = []
PATH_LEAK = re.compile(r"([A-Za-z]:\\\\|/home/|/app/|/Users/|claude_tmp)")


def req(method, path, body=None, timeout=180):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(B + path, data=data, method=method, headers={"Content-Type": "application/json", "User-Agent": "echo-smoke"})
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace"); code = resp.status; ctype = resp.headers.get("content-type", "")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace"); code = e.code; ctype = e.headers.get("content-type", "")
    ms = round(1000 * (time.perf_counter() - t))
    return code, ctype, raw, ms


def check(name, cond, extra=""):
    ok.append(bool(cond)); print(f"{'PASS' if cond else 'FAIL'} {name}{'  ' + extra if extra else ''}", flush=True)


def j(method, path, body=None):
    code, ctype, raw, ms = req(method, path, body)
    try:
        return code, json.loads(raw), ms, raw
    except Exception:
        return code, None, ms, raw


def main() -> None:
    print("target:", B)
    code, h, ms, raw = j("GET", "/api/health")
    check("health ok (first request; may include a cold start)", code == 200 and h and h["status"] == "ok", f"{ms} ms")
    s = h["nlp_lab"] if h else {}
    check("all model groups loaded", s.get("lid_ready") and s.get("lid_v2_ready") and len(s.get("sentiment_models", [])) == 6
          and len(s.get("sentiment_v2_models", [])) == 6 and s.get("native_refine_ready") and len(s.get("transliteration_languages", [])) == 4 and not s.get("errors"))
    code, r, ms, raw = j("POST", "/api/nlp/language-identification", {"text": "nan office ge hogbeku today"})
    check("LID v1: romanized Kannada", code == 200 and r["primary_language"] == "kn_rom", f"{ms} ms")
    code, r, ms, raw = j("POST", "/api/nlp/language-identification", {"text": "Naanu office ge hogbeku but meeting ide", "version": "v2"})
    check("LID v2: decision + tokens", code == 200 and r["label"] in ("kn", "uncertain") and len(r["tokens"]) >= 6, f"{ms} ms")
    code, r, ms, raw = j("POST", "/api/nlp/language-identification", {"text": "मी आज ऑफिसला जाणार आहे", "native_refine": True})
    check("native refiner (opt-in): Marathi", code == 200 and r["native_script_refinement"]["best_guess"] == "mr", f"{ms} ms")
    code, r, ms, raw = j("POST", "/api/nlp/code-mixing", {"text": "ನಾನು today ತುಂಬಾ busy ಇದ್ದೀನಿ", "version": "v2"})
    check("code-mixing v2 metrics", code == 200 and "cmi" in json.dumps(r["metrics"]).lower(), f"{ms} ms")
    code, r, ms, raw = j("POST", "/api/nlp/romanized/normalize", {"text": "Yeno hengidiyaa"})
    check("romanized normalisation", code == 200 and len(r["tokens"]) == 2, f"{ms} ms")
    for lang, w in (("kn", "namaskara"), ("ta", "vanakkam"), ("ml", "namaskaram"), ("te", "namaskaram")):
        code, r, ms, raw = j("POST", "/api/nlp/transliterate", {"text": w, "language": lang, "k": 3})
        check(f"transliteration {lang}", code == 200 and r["words"] and r["words"][0]["candidates"], f"{ms} ms")
    code, r, ms, raw = j("POST", "/api/nlp/sentiment", {"text": "Movie thumba chennagide, must watch"})
    check("sentiment v1 (default, 3 classes, no v2 keys)", code == 200 and r["label"] in ("positive", "negative", "neutral") and "sentiment_version" not in r, f"{ms} ms")
    code, r, ms, raw = j("POST", "/api/nlp/sentiment", {"text": "Padam kollam, pakshe climax mosham aayi", "sentiment_version": "v2"})
    check("sentiment v2 (opt-in, 4 classes, calibrated)", code == 200 and r["label"] in ("positive", "negative", "neutral", "mixed") and abs(sum(r["probabilities"].values()) - 1) < 1e-3, f"{ms} ms")
    code, r, ms, raw = j("POST", "/api/nlp/compare", {"text": "padam semma mass", "language": "ta"})
    check("compare LR vs SVM", code == 200 and len(r["results"]) == 2, f"{ms} ms")
    code, r, ms, raw = j("POST", "/api/nlp/sentiment/batch", {"texts": ["ಚಿತ್ರ ಚೆನ್ನಾಗಿದೆ", "  ", "Worst movie ever"], "sentiment_version": "v2"})
    check("batch (per-item errors inline)", code == 200 and r["summary"]["errors"] == 1, f"{ms} ms")
    docs = "ECHO identifies languages. Code-mixing metrics measure mixing. Transliteration converts words. Sentiment models classify comments."
    for path, body in (("/api/nlp/keywords", {"text": docs, "method": "yake"}), ("/api/nlp/topics", {"documents": docs.split(". ") * 2, "n_topics": 2}),
                       ("/api/nlp/similarity", {"texts": docs.split(". ")[:3]}), ("/api/nlp/summarize", {"text": docs, "n_sentences": 2})):
        code, r, ms, raw = j("POST", path, body)
        check(f"text mining {path.rsplit('/', 1)[1]}", code == 200, f"{ms} ms")
    for path in ("/api/nlp/registry", "/api/nlp/modules", "/api/nlp/benchmarks/lid", "/api/nlp/datasets", "/api/nlp/sentiment/v2/info", "/api/nlp/models"):
        code, r, ms, raw = j("GET", path)
        check(f"GET {path}", code == 200 and r is not None and not PATH_LEAK.search(raw), f"{ms} ms")
    code, r, ms, raw = j("GET", "/api/nlp/datasets/samples?lang=kn&limit=3")
    check("dataset browser (first call loads the corpus)", code == 200 and r["rows"], f"{ms} ms")
    for route in ("/", "/lab", "/lab/language", "/lab/sentiment?gen=v2", "/lab/benchmarks"):
        code, ctype, raw, ms = req("GET", route)
        check(f"frontend {route}", code == 200 and "text/html" in ctype and '<div id="root">' in raw, f"{ms} ms")
    for p in ("/docs", "/redoc", "/openapi.json"):
        code, ctype, raw, ms = req("GET", p)
        check(f"debug page hidden: {p}", "swagger" not in raw.lower() and "redoc" not in raw.lower() and '"openapi"' not in raw)
    code, ctype, raw, ms = req("POST", "/api/companion/chat", {"message": "hi"})
    check("companion API absent (404)", code == 404)
    print(f"{sum(ok)}/{len(ok)} passed")
    sys.exit(0 if all(ok) else 1)


if __name__ == "__main__":
    main()
