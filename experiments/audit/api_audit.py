"""Audit of the running API (default http://127.0.0.1:8000): endpoints, validation, limits, concurrency,
latency, static-file safety, memory. Writes experiments/results/audit/api_audit.json

    python experiments/audit/api_audit.py
"""
from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
B = os.environ.get("ECHO_URL", "http://127.0.0.1:8000")
c = httpx.Client(base_url=B, timeout=60)
res: dict = {"endpoints": [], "validation": [], "latency_ms": {}, "concurrency": {}, "security": [], "process": {}}


def ep(method, path, body=None, expect=200, label=None):
    t = time.perf_counter()
    r = c.request(method, path, json=body)
    ms = round(1000 * (time.perf_counter() - t), 1)
    ok = r.status_code == expect
    res["endpoints" if expect == 200 else "validation"].append({"call": label or f"{method} {path}", "status": r.status_code, "expected": expect, "ok": ok, "ms": ms,
                                                                "detail": (r.text[:140] if not ok or expect != 200 else None)})
    return r


T = "Naanu office ge hogbeku but meeting ide"
ART = "Bengaluru is the capital of Karnataka. The city is known for its technology industry. Traffic is a major problem. The metro is being expanded."
# ---------------------------------------------------------------- every endpoint, valid input
for m, p, b in [("GET", "/api/health", None), ("GET", "/api/nlp/status", None), ("GET", "/api/nlp/modules", None), ("GET", "/api/nlp/registry", None),
                ("GET", "/api/nlp/benchmarks/lid", None), ("GET", "/api/nlp/research/v2", None), ("GET", "/api/nlp/experiments", None),
                ("GET", "/api/nlp/datasets/inventory", None), ("GET", "/api/nlp/datasets", None), ("GET", "/api/nlp/datasets/samples?lang=kn&limit=5", None),
                ("GET", "/api/nlp/models", None), ("GET", "/api/nlp/models/kn_logreg/features?n=5", None), ("GET", "/api/nlp/results", None),
                ("GET", "/api/nlp/lid/v2/info", None), ("GET", "/api/nlp/inference-log?n=5", None),
                ("POST", "/api/nlp/language-identification", {"text": T}), ("POST", "/api/nlp/language-identification", {"text": T, "version": "v2"}),
                ("POST", "/api/nlp/language-identification", {"text": T, "version": "v2", "token_tagger": "v2.0"}),
                ("POST", "/api/nlp/code-mixing", {"text": T}), ("POST", "/api/nlp/code-mixing", {"text": T, "version": "v2"}),
                ("POST", "/api/nlp/romanized/normalize", {"text": T}), ("POST", "/api/nlp/transliterate", {"text": "namaskara", "language": "kn"}),
                ("POST", "/api/nlp/sentiment", {"text": "Movie thumba chennagide"}), ("POST", "/api/nlp/sentiment", {"text": "Movie thumba chennagide", "lid_version": "v2"}),
                ("POST", "/api/nlp/compare", {"text": "Movie thumba chennagide"}), ("POST", "/api/nlp/analyze", {"text": "Movie thumba chennagide"}),
                ("POST", "/api/nlp/keywords", {"text": ART}), ("POST", "/api/nlp/summarize", {"text": ART, "n_sentences": 2}),
                ("POST", "/api/nlp/similarity", {"texts": ["a b c", "a b d"]}),
                ("POST", "/api/nlp/topics", {"documents": ["cricket match india", "phone camera battery", "india won the match", "battery of the phone"], "n_topics": 2})]:
    ep(m, p, b)
# ---------------------------------------------------------------- validation and limits
cases = [
    ("empty text", "POST", "/api/nlp/language-identification", {"text": ""}, 422),
    ("whitespace text", "POST", "/api/nlp/language-identification", {"text": "   \n "}, 422),
    ("2000 chars ok", "POST", "/api/nlp/language-identification", {"text": "naanu " * 333 + "ok"}, 200),
    ("2001 chars", "POST", "/api/nlp/language-identification", {"text": "a" * 2001}, 422),
    ("missing field", "POST", "/api/nlp/language-identification", {}, 422),
    ("wrong type", "POST", "/api/nlp/language-identification", {"text": 123}, 422),
    ("bad version", "POST", "/api/nlp/language-identification", {"text": "hi", "version": "v3"}, 422),
    ("not JSON", "POST", "/api/nlp/language-identification", None, 422),
    ("bad tagger", "POST", "/api/nlp/code-mixing", {"text": "hi", "version": "v2", "token_tagger": "x"}, 422),
    ("translit unsupported lang", "POST", "/api/nlp/transliterate", {"text": "hello", "language": "hi"}, 422),
    ("translit k=11", "POST", "/api/nlp/transliterate", {"text": "hello", "language": "kn", "k": 11}, 422),
    ("keywords too short", "POST", "/api/nlp/keywords", {"text": "hi there"}, 422),
    ("keywords 20000 chars", "POST", "/api/nlp/keywords", {"text": ((ART + " ") * 200)[:20000]}, 200),
    ("keywords 20001 chars", "POST", "/api/nlp/keywords", {"text": "a" * 20001}, 422),
    ("summarize one sentence", "POST", "/api/nlp/summarize", {"text": "Only one sentence"}, 422),
    ("summarize ratio 0", "POST", "/api/nlp/summarize", {"text": ART, "ratio": 0}, 422),
    ("topics 1 doc", "POST", "/api/nlp/topics", {"documents": ["x"], "n_topics": 2}, 422),
    ("topics n_topics 11", "POST", "/api/nlp/topics", {"documents": ["a b"] * 20, "n_topics": 11}, 422),
    ("topics stopwords only", "POST", "/api/nlp/topics", {"documents": ["the of and", "is a the", "and or", "the the"], "n_topics": 2}, 422),
    ("topics 500 docs", "POST", "/api/nlp/topics", {"documents": [f"doc {i} cricket phone india battery match" for i in range(500)], "n_topics": 3}, 200),
    ("topics 501 docs", "POST", "/api/nlp/topics", {"documents": ["a"] * 501, "n_topics": 3}, 422),
    ("similarity 1 text", "POST", "/api/nlp/similarity", {"texts": ["a"]}, 422),
    ("similarity 51 texts", "POST", "/api/nlp/similarity", {"texts": ["a b"] * 51}, 422),
    ("similarity 2 identical empty-ish", "POST", "/api/nlp/similarity", {"texts": ["!!", "??"]}, 200),
    ("sentiment bad model", "POST", "/api/nlp/sentiment", {"text": "x", "model": "bert"}, 422),
    ("features unknown model", "GET", "/api/nlp/models/xx_yy/features", None, 404),
    ("samples bad lang", "GET", "/api/nlp/datasets/samples?lang=fr", None, 422),
    ("samples limit 101", "GET", "/api/nlp/datasets/samples?limit=101", None, 422),
    ("unknown api route", "GET", "/api/nlp/does-not-exist", None, 404),
    ("companion removed", "GET", "/api/companion/status", None, 404),
    ("companion chat removed", "POST", "/api/companion/chat", {"message": "hi"}, 404),
    ("emoji only", "POST", "/api/nlp/language-identification", {"text": "😀😀", "version": "v2"}, 200),
    ("control chars", "POST", "/api/nlp/code-mixing", {"text": "naanu\u0000‍ office", "version": "v2"}, 200),
]
for label, m, p, b, e in cases:
    if b is None and m == "POST":
        t = time.perf_counter(); r = c.post(p, content=b"not json", headers={"Content-Type": "application/json"})
        res["validation"].append({"call": label, "status": r.status_code, "expected": e, "ok": r.status_code == e, "ms": round(1000 * (time.perf_counter() - t), 1)})
    else:
        ep(m, p, b, e, label)
# ---------------------------------------------------------------- latency (warm)
for label, p, b in [("lid v2", "/api/nlp/language-identification", {"text": T, "version": "v2"}), ("lid v1", "/api/nlp/language-identification", {"text": T}),
                    ("code-mixing v2", "/api/nlp/code-mixing", {"text": T, "version": "v2"}), ("transliterate (5 words)", "/api/nlp/transliterate", {"text": "naanu naale bengaluru ge hogthini", "language": "kn"}),
                    ("sentiment", "/api/nlp/sentiment", {"text": "Movie thumba chennagide, must watch"}), ("keywords yake", "/api/nlp/keywords", {"text": ART}),
                    ("lid v2, 2000 chars", "/api/nlp/language-identification", {"text": ("naanu office ge hogbeku " * 84)[:2000], "version": "v2"})]:
    ms = []
    for _ in range(15):
        t = time.perf_counter(); r = c.post(p, json=b); ms.append(1000 * (time.perf_counter() - t)); assert r.status_code == 200
    res["latency_ms"][label] = {"p50": round(statistics.median(ms), 1), "p95": round(sorted(ms)[int(0.95 * len(ms)) - 1], 1), "max": round(max(ms), 1)}
# ---------------------------------------------------------------- concurrency
_local = __import__("threading").local()


def one(i):
    # one keep-alive client per thread (a new TCP connection per request costs ~135 ms on Windows and would
    # measure the client, not the server)
    cl = getattr(_local, "c", None) or httpx.Client(base_url=B, timeout=60)
    _local.c = cl
    t = time.perf_counter()
    r = cl.post("/api/nlp/language-identification", json={"text": f"Naan college ku poren {i}", "version": "v2"})
    return r.status_code, 1000 * (time.perf_counter() - t)
for workers in (1, 8, 32):
    t = time.perf_counter()
    with ThreadPoolExecutor(workers) as ex:
        out = list(ex.map(one, range(400)))
    wall = time.perf_counter() - t
    res["concurrency"][f"{workers}_clients_400_requests_keepalive"] = {"all_200": all(s == 200 for s, _ in out), "errors": sum(s != 200 for s, _ in out),
                                                             "throughput_rps": round(400 / wall, 1), "p50_ms": round(statistics.median([m for _, m in out]), 1),
                                                             "p95_ms": round(sorted(m for _, m in out)[379], 1)}
# ---------------------------------------------------------------- static file safety
for path in ["/..%2f..%2fbackend%2f.env", "/%2e%2e/%2e%2e/backend/.env", "/assets/..%2f..%2f..%2fbackend%2f.env", "/backend/.env", "/../README.md", "/.git/config", "/api/../backend/.env"]:
    r = c.get(path)
    leaked = ("KEY" in r.text and "=" in r.text and "<html" not in r.text.lower()) or "[core]" in r.text
    res["security"].append({"path": path, "status": r.status_code, "content_type": r.headers.get("content-type"), "leaked": leaked})
r = c.options("/api/nlp/language-identification", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
res["security"].append({"cors_foreign_origin_allowed": r.headers.get("access-control-allow-origin") == "https://evil.example"})
res["security"].append({"openapi_docs_exposed": c.get("/docs").status_code == 200})
# ---------------------------------------------------------------- process: memory, startup time of a second instance
try:
    ps = subprocess.run(["powershell", "-NoProfile", "-Command",
                         "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*uvicorn*' -and $_.CommandLine -notlike '*8011*' } | ForEach-Object { Get-Process -Id $_.ProcessId } | Sort-Object WorkingSet64 -Descending | Select-Object -First 1 -ExpandProperty Id"],
                        capture_output=True, text=True).stdout.strip()
    mem = subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {ps}).WorkingSet64/1MB; (Get-Process -Id {ps}).PrivateMemorySize64/1MB"], capture_output=True, text=True).stdout.split()
    res["process"]["running_server_working_set_mb"] = round(float(mem[0]), 1)
    res["process"]["running_server_private_mb"] = round(float(mem[1]), 1)
except Exception as e:  # noqa: BLE001
    res["process"]["memory_error"] = str(e)
t = time.perf_counter()
proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--app-dir", "backend", "--port", "8011"], cwd=ROOT,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
ready = None
for _ in range(600):
    try:
        if httpx.get("http://127.0.0.1:8011/api/health", timeout=1).status_code == 200:
            ready = time.perf_counter() - t; break
    except Exception:  # noqa: BLE001
        time.sleep(0.25)
proc.terminate()
res["process"]["cold_start_to_healthy_seconds"] = round(ready, 1) if ready else None
# ---------------------------------------------------------------- summary
res["summary"] = {"endpoints_ok": f"{sum(e['ok'] for e in res['endpoints'])}/{len(res['endpoints'])}",
                  "validation_ok": f"{sum(v['ok'] for v in res['validation'])}/{len(res['validation'])}",
                  "validation_failures": [v for v in res["validation"] if not v["ok"]],
                  "endpoint_failures": [e for e in res["endpoints"] if not e["ok"]],
                  "security_leaks": [s for s in res["security"] if s.get("leaked") or s.get("cors_foreign_origin_allowed")]}
out = ROOT / "experiments" / "results" / "audit"
out.mkdir(parents=True, exist_ok=True)
(out / "api_audit.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps({k: res[k] for k in ("summary", "latency_ms", "concurrency", "process")}, indent=1, ensure_ascii=False))
print("security:", json.dumps(res["security"], ensure_ascii=False))
