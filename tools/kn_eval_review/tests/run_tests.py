"""Run the review-tool checks against throwaway servers.

    E:\\ECHO\\.venv\\Scripts\\python tools\\kn_eval_review\\tests\\run_tests.py

Each suite gets its own server on a free 127.0.0.1 port, with KN_REVIEW_DIR set to a new temporary folder, so your real
progress file and exports in datasets/gold/kn_sentiment_eval/reviews/ are never read or written.
The browser suite needs Node >= 22 and Chrome (path from the CHROME env var, default: the standard install path).
"""
from __future__ import annotations

import os, shutil, socket, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SERVER = HERE.parent / "server.py"
ROOT = HERE.parents[2]


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start(review_dir: str, extra: list[str] | None = None):
    port = free_port()
    env = {**os.environ, "KN_REVIEW_DIR": review_dir, "KN_REVIEW_PORT": str(port)}
    proc = subprocess.Popen([sys.executable, str(SERVER), "--no-browser", *(extra or [])], env=env, cwd=ROOT,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(base + "/api/progress", timeout=1)
            return proc, base
        except Exception:
            time.sleep(0.1)
    proc.kill()
    raise SystemExit("server did not start")


def main() -> int:
    results = {}
    blind = ["--task", str(HERE.parent / "tasks" / "kn_second_annotation_v0.1.json")]
    dev = ["--task", str(HERE.parent / "tasks" / "kn_sentiment_dev_v0.1.json")]
    for name, cmd, extra in (("api", lambda base, d: [sys.executable, str(HERE / "api_checks.py"), base], None),
                             ("ui", lambda base, d: ["node", str(HERE / "ui_checks.mjs"), base + "/", d], None),
                             ("blind_api", lambda base, d: [sys.executable, str(HERE / "task_checks.py"), base, d, "blind"], blind),
                             ("blind_ui", lambda base, d: ["node", str(HERE / "ui_blind_checks.mjs"), base + "/", d], blind),
                             ("dev_api", lambda base, d: [sys.executable, str(HERE / "task_checks.py"), base, d, "dev"], dev)):
        if name.endswith("ui") and not shutil.which("node"):
            print("SKIP ui: node not found"); results[name] = None; continue
        d = tempfile.mkdtemp(prefix=f"kn_review_{name}_")
        proc, base = start(d, extra)
        try:
            env = {**os.environ, "AUDIT_OUT": str(Path(d) / "browser")}
            print(f"== {name} suite  (server {base}, review dir {d})", flush=True)
            results[name] = subprocess.run(cmd(base, d), env=env).returncode
        finally:
            proc.terminate(); proc.wait(10)
            shutil.rmtree(d, ignore_errors=True)
    print("summary:", {k: ("skipped" if v is None else "pass" if v == 0 else "FAIL") for k, v in results.items()})
    return 0 if all(v in (0, None) for v in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
