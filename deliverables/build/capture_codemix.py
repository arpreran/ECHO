"""Capture the real code-mixing outputs used on the presentation's code-mixing slides.

    python deliverables/build/capture_codemix.py http://127.0.0.1:8010

Calls POST /api/nlp/code-mixing exactly as the Code-Mixing Analyzer page does (version v2, default token tagger
v1.1), plus the experimental v2.0 tagger for comparison, and writes codemix_examples.json next to this file.
"""
import json, sys, urllib.request
from pathlib import Path

B = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:8010"
TEXTS = {"metrics_sample": "nan office ge hogbeku today, traffic thumba jaasti ide",   # the page's default sample
         "worked_example": "Naanu office ge hogbeku but meeting ide."}


def post(path, body):
    r = urllib.request.Request(B + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r, timeout=60).read())


out = {"server": B, "endpoint": "/api/nlp/code-mixing", "health": json.loads(urllib.request.urlopen(B + "/api/health").read())["version"]}
for key, text in TEXTS.items():
    out[key] = {"text": text,
                "v1.1": post("/api/nlp/code-mixing", {"text": text, "version": "v2", "token_tagger": "v1.1"}),
                "v2.0": post("/api/nlp/code-mixing", {"text": text, "version": "v2", "token_tagger": "v2.0"})}
Path(__file__).with_name("codemix_examples.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("wrote codemix_examples.json")
