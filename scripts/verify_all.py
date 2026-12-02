"""Run every automated check against the research build and record the real counts.

    E:\\ECHO\\.venv\\Scripts\\python scripts\\verify_all.py http://127.0.0.1:8010

Needs the research app running (scripts/run_research_app.ps1). Writes deliverables/presentation_facts.json and
deliverables/verification_log.txt. Each suite's own pass/fail lines are parsed; nothing is assumed.
"""
from __future__ import annotations

import json, os, re, subprocess, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8010").rstrip("/")
PY = sys.executable
SHOTS = ROOT / "deliverables" / "screenshots"


def run(name, cmd, cwd, env=None, parse="pytest"):
    t = time.time()
    p = subprocess.run(cmd, cwd=cwd, env={**os.environ, **(env or {})}, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = p.stdout + p.stderr
    if parse == "pytest":
        m = re.search(r"(\d+) passed", out); f = re.search(r"(\d+) failed", out); e = re.search(r"(\d+) error", out)
        passed, total = int(m.group(1)) if m else 0, (int(m.group(1)) if m else 0) + (int(f.group(1)) if f else 0) + (int(e.group(1)) if e else 0)
    elif parse == "vitest":
        m = re.search(r"Tests\s+(\d+) passed(?: \((\d+)\))?", out); f = re.search(r"Tests\s+(\d+) failed", out)
        passed = int(m.group(1)) if m else 0; total = passed + (int(f.group(1)) if f else 0)
    elif parse == "uiaudit":
        m = re.search(r"UI checks: (\d+), passed (\d+)", out)
        total, passed = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    else:   # PASS/FAIL line counters (review tool, CDP suites)
        passed, total = len(re.findall(r"^PASS ", out, re.M)), len(re.findall(r"^(PASS|FAIL) ", out, re.M))
    ok = p.returncode == 0 and passed == total and total > 0
    print(f"{'OK  ' if ok else 'FAIL'} {name}: {passed}/{total}  ({time.time() - t:.0f}s)", flush=True)
    return {"name": name, "passed": passed, "total": total, "exit_code": p.returncode, "ok": ok, "tail": out[-1500:]}


def main() -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    suites = [
        run("backend pytest (v1 + v2)", [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider"], ROOT / "backend"),
        run("review tool (5 suites)", [PY, str(ROOT / "tools" / "kn_eval_review" / "tests" / "run_tests.py")], ROOT, parse="lines"),
        run("second-annotation analysis (synthetic)", [PY, str(ROOT / "experiments" / "sentiment_v2_research" / "stage3" / "test_analyze_second_annotation.py")], ROOT, parse="lines"),
        run("frontend unit (vitest)", ["npx.cmd" if os.name == "nt" else "npx", "vitest", "run"], ROOT / "frontend", parse="vitest"),
        run("browser: Sentiment v2 + v1 default", ["node", str(ROOT / "scripts" / "e2e" / "sentiment_v2_ui.mjs"), BASE], ROOT, env={"AUDIT_OUT": str(SHOTS)}, parse="lines"),
        run("browser: platform additions (native-script refinement)", ["node", str(ROOT / "scripts" / "e2e" / "platform_ui.mjs"), BASE], ROOT,
            env={"AUDIT_OUT": str(SHOTS)}, parse="lines"),
        run("browser: full-app regression audit (ui_audit)", ["node", str(ROOT / "scripts" / "e2e" / "ui_audit.mjs"), BASE], ROOT,
            env={"AUDIT_OUT": str(ROOT / "deliverables" / "build" / "ui_audit"), "ECHO_URL": BASE}, parse="uiaudit"),
    ]
    text = "ಕಂಪನಿಯ ವಾರ್ಷಿಕ ಸಭೆ ನಾಳೆ ಬೆಳಿಗ್ಗೆ ಹತ್ತು ಗಂಟೆಗೆ ನಡೆಯಲಿದೆ."
    def post(body):
        r = urllib.request.Request(BASE + "/api/nlp/sentiment", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(r).read())
    v1, v2 = post({"text": text}), post({"text": text, "sentiment_version": "v2"})
    facts = {"generated": time.strftime("%Y-%m-%dT%H:%M:%S"), "base_url": BASE,
             "tests_passed": sum(s["passed"] for s in suites), "tests_total": sum(s["total"] for s in suites),
             "suites": [{k: s[k] for k in ("name", "passed", "total", "exit_code", "ok")} for s in suites],
             "v1_factual_example": {"text": text, "gloss": "The company's annual meeting will be held tomorrow at ten in the morning.",
                                    "v1_label": v1["label"], "v1_confidence": v1["confidence"], "v2_label": v2["label"], "v2_confidence": v2["confidence"],
                                    "v2_abstained": v2["abstained"]}}
    (ROOT / "deliverables").mkdir(exist_ok=True)
    (ROOT / "deliverables" / "presentation_facts.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8")
    (ROOT / "deliverables" / "verification_log.txt").write_text("\n\n".join(f"== {s['name']}: {s['passed']}/{s['total']} exit {s['exit_code']}\n{s['tail']}" for s in suites), encoding="utf-8")
    print(json.dumps({k: facts[k] for k in ("tests_passed", "tests_total")}), "v1 factual example:", facts["v1_factual_example"]["v1_label"], "| v2:", facts["v1_factual_example"]["v2_label"])
    sys.exit(0 if all(s["ok"] for s in suites) else 1)


if __name__ == "__main__":
    main()
