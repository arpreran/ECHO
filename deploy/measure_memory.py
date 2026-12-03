"""Measure the deployment container's memory per request (cgroup v2 counters), to size hosting honestly.

    python deploy/measure_memory.py <container-name> <base-url>

Replays the golden request set (scripts/audit/golden_compare.py: every endpoint and option) plus Sentiment v2,
batch and the native-script refiner, one request at a time, and after each request reads memory.current and
memory.peak inside the container. Prints the steady-state memory, the overall peak and the requests that raised
the peak. Writes deploy/memory_report.json.
"""
from __future__ import annotations

import json, subprocess, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "audit"))
import golden_compare  # noqa: E402

NAME, BASE = sys.argv[1], sys.argv[2].rstrip("/")


def mem() -> tuple[int, int]:
    out = subprocess.run(["docker", "exec", NAME, "cat", "/sys/fs/cgroup/memory.current", "/sys/fs/cgroup/memory.peak"],
                         capture_output=True, text=True).stdout.split()
    return int(out[0]) // 1048576, int(out[1]) // 1048576


def call(method, path, body):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={"Content-Type": "application/json"})
    t = time.perf_counter()
    try:
        urllib.request.urlopen(req, timeout=120).read()
    except urllib.error.HTTPError:
        pass
    return round(1000 * (time.perf_counter() - t), 1)


def main() -> None:
    extra = [("POST", "/api/nlp/sentiment", {"text": "ಊಟ ರುಚಿಯಾಗಿತ್ತು, ಆದರೆ ಸೇವೆ ನಿಧಾನ", "sentiment_version": "v2"}),
             ("POST", "/api/nlp/compare", {"text": "Padam kollam, pakshe climax mosham aayi", "sentiment_version": "v2"}),
             ("POST", "/api/nlp/sentiment/batch", {"texts": ["ಚಿತ್ರ ಚೆನ್ನಾಗಿದೆ"] * 100, "sentiment_version": "v2"}),
             ("GET", "/api/nlp/sentiment/v2/info", None),
             ("POST", "/api/nlp/language-identification", {"text": "मी आज ऑफिसला जाणार आहे", "native_refine": True})]
    reqs = golden_compare.requests() + extra
    cur0, peak0 = mem()
    rows, last_peak, slow = [], peak0, []
    for m, path, body in reqs:
        ms = call(m, path, body)
        cur, peak = mem()
        if peak > last_peak + 5:
            rows.append({"method": m, "path": path, "body": (json.dumps(body, ensure_ascii=False)[:80] if body else None), "peak_mb": peak, "rise_mb": peak - last_peak})
        last_peak = peak
        slow.append((ms, m, path))
    cur, peak = mem()
    rep = {"container": NAME, "requests": len(reqs), "start_current_mb": cur0, "start_peak_mb": peak0, "end_current_mb": cur, "end_peak_mb": peak,
           "peak_raising_requests": rows, "slowest_ms": sorted(slow, reverse=True)[:8]}
    (ROOT / "deploy" / "memory_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: rep[k] for k in ("requests", "start_current_mb", "start_peak_mb", "end_current_mb", "end_peak_mb")}))
    for r in rows:
        print(f"  +{r['rise_mb']:5d} MB -> peak {r['peak_mb']} MB   {r['method']} {r['path']} {r['body'] or ''}")
    print("slowest:", rep["slowest_ms"][:5])


if __name__ == "__main__":
    main()
