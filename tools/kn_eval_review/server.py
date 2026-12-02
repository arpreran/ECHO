"""Local review tool for the Kannada sentiment evaluation set (research use only).

    E:\\ECHO\\.venv\\Scripts\\python tools\\kn_eval_review\\server.py          (any Python 3.9+ works; stdlib only)
    then open http://127.0.0.1:8765

Safeguards
  * The unverified source CSV is only ever opened for reading. Its sha256 is checked against build_report.json.
  * Progress is stored as {id: {label, notes, at}} in reviews/progress_<version>.json. Sentence text is never stored
    there, so it cannot drift from the source.
  * Exports are new, timestamped files in reviews/. Every original column and value is copied from the source CSV;
    only verified_label and verifier_notes are filled in. Proposed labels are never changed.
  * Binds to 127.0.0.1 only. No connection to the ECHO backend, no model code imported.

Review tasks (--task path/to/task.json) reuse the tool for other files, e.g. the blind second annotation:
  {"name": "...", "version": "...", "source": "<csv relative to the worktree>", "expected_sha256": "...",
   "review_dir": "<folder relative to the worktree>", "blind": true, "visible_columns": ["id", "text"]}
  In a blind task the server sends ONLY the visible columns to the browser, so earlier labels cannot be seen.
  Without --task the tool reviews the v0.1 evaluation set exactly as before.
"""
from __future__ import annotations

import csv, hashlib, io, json, os, sys, tempfile, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
EVAL_DIR = ROOT / "datasets" / "gold" / "kn_sentiment_eval"
VERSION = "v0.1"
SOURCE = EVAL_DIR / f"kn_sentiment_eval_{VERSION}_UNVERIFIED.csv"
# KN_REVIEW_DIR is only for automated tests, so they never touch your real progress file.
REVIEW_DIR = Path(os.environ["KN_REVIEW_DIR"]) if os.environ.get("KN_REVIEW_DIR") else EVAL_DIR / "reviews"
PROGRESS = REVIEW_DIR / f"progress_{VERSION}.json"
TASK: dict | None = None          # set by --task
EXPORT_STEM = f"kn_sentiment_eval_{VERSION}"
LABELS = {"positive", "negative", "neutral", "mixed", "drop"}
MAX_NOTES = 2000
LOCK = threading.Lock()


def rel(p: Path) -> str:
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(p)


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_source() -> tuple[list[str], list[dict], str]:
    raw = SOURCE.read_bytes()
    text = raw.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text, newline=""))
    rows = list(reader)
    return reader.fieldnames, rows, hashlib.sha256(raw).hexdigest()


def expected_hash() -> str | None:
    if TASK is not None:
        return TASK.get("expected_sha256")
    try:
        rep = json.loads((EVAL_DIR / "build_report.json").read_text(encoding="utf-8"))
        return rep["sha256"].get(SOURCE.name)
    except Exception:
        return None


def read_progress() -> dict:
    if PROGRESS.exists():
        return json.loads(PROGRESS.read_text(encoding="utf-8"))
    return {"version": VERSION, "source_sha256": None, "updated_at": 0, "reviews": {}}


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def validate_reviews(reviews: dict, ids: set[str]) -> dict:
    clean = {}
    for rid, r in reviews.items():
        if rid not in ids or not isinstance(r, dict):
            raise ValueError(f"unknown id {rid!r}")
        label = r.get("label") or ""
        notes = str(r.get("notes") or "")
        if label and label not in LABELS:
            raise ValueError(f"bad label {label!r} for {rid}")
        if len(notes) > MAX_NOTES:
            raise ValueError(f"notes too long for {rid}")
        if label or notes.strip():
            clean[rid] = {"label": label, "notes": notes, "at": int(r.get("at") or 0)}
    return clean


class Handler(BaseHTTPRequestHandler):
    server_version = "kn-eval-review/1"

    def log_message(self, fmt, *args):  # quiet
        pass

    def _send(self, code: int, body: bytes, ctype: str = "application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 5_000_000:
            raise ValueError("request too large")
        return json.loads(self.rfile.read(n).decode("utf-8") or "{}")

    def _same_origin(self) -> bool:
        origin = self.headers.get("Origin")
        return origin is None or origin == f"http://{self.headers.get('Host')}"

    def _route(self) -> str:
        # Route on the path only: a query string (?fbclid=…, ?utm_source=…) must not change which handler runs.
        return urlsplit(self.path).path

    def do_GET(self):
        path = self._route()
        if path in ("/", "/index.html"):
            return self._send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        if path == "/api/data":
            fields, rows, h = load_source()
            exp = expected_hash()
            blind = bool(TASK and TASK.get("blind"))
            if blind:                       # never send hidden columns to the browser
                keep = [c for c in TASK.get("visible_columns", ["id", "text"]) if c in fields]
                fields, rows = keep, [{c: r[c] for c in keep} for r in rows]
            return self._json(200, {"version": VERSION, "source_file": SOURCE.name, "fields": fields, "rows": rows,
                                    "source_sha256": h, "expected_sha256": exp, "hash_ok": exp == h,
                                    "blind": blind, "task": TASK.get("name") if TASK else None,
                                    "instructions": TASK.get("instructions") if TASK else None})
        if path == "/api/progress":
            with LOCK:
                return self._json(200, read_progress())
        return self._json(404, {"error": "not found"})

    def do_PUT(self):
        if self._route() != "/api/progress" or not self._same_origin():
            return self._json(403, {"error": "forbidden"})
        try:
            body = self._body()
            _, rows, h = load_source()
            reviews = validate_reviews(body.get("reviews") or {}, {r["id"] for r in rows})
            doc = {"version": VERSION, "source_file": SOURCE.name, "source_sha256": h,
                   "updated_at": int(body.get("updated_at") or time.time() * 1000), "reviews": reviews}
            with LOCK:
                write_atomic(PROGRESS, json.dumps(doc, ensure_ascii=False, indent=1).encode("utf-8"))
            return self._json(200, {"saved": len(reviews), "file": rel(PROGRESS)})
        except Exception as e:  # noqa: BLE001
            return self._json(400, {"error": str(e)})

    def do_POST(self):
        if self._route() != "/api/export" or not self._same_origin():
            return self._json(403, {"error": "forbidden"})
        try:
            body = self._body()
            fields, rows, h = load_source()
            reviews = validate_reviews(body.get("reviews") or {}, {r["id"] for r in rows})
            if "verified_label" not in fields:     # task files (e.g. the blind file) carry only id, text
                fields = fields + ["verified_label", "verifier_notes"]
            buf = io.StringIO(newline="")
            w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\r\n")
            w.writeheader()
            for r in rows:                      # original order, original values
                out = dict(r)
                rv = reviews.get(r["id"])
                out["verified_label"] = rv["label"] if rv else ""
                out["verifier_notes"] = rv["notes"] if rv else ""
                w.writerow(out)
            stamp = time.strftime("%Y%m%d-%H%M%S")
            done = sum(1 for r in reviews.values() if r["label"])
            name = f"{EXPORT_STEM}_REVIEWED_{stamp}_{done}of{len(rows)}.csv"
            data = buf.getvalue().encode("utf-8-sig")
            write_atomic(REVIEW_DIR / name, data)
            if sha256(SOURCE) != h:
                raise RuntimeError("source CSV changed during export")
            return self._json(200, {"file": rel(REVIEW_DIR / name), "name": name,
                                    "reviewed": done, "total": len(rows), "csv": data.decode("utf-8-sig")})
        except Exception as e:  # noqa: BLE001
            return self._json(400, {"error": str(e)})


def load_task(path: str) -> None:
    global TASK, SOURCE, VERSION, REVIEW_DIR, PROGRESS, EXPORT_STEM
    TASK = json.loads(Path(path).read_text(encoding="utf-8"))
    SOURCE = ROOT / TASK["source"]
    VERSION = TASK["version"]
    REVIEW_DIR = Path(os.environ["KN_REVIEW_DIR"]) if os.environ.get("KN_REVIEW_DIR") else ROOT / TASK["review_dir"]
    PROGRESS = REVIEW_DIR / f"progress_{VERSION}.json"
    EXPORT_STEM = f"{TASK['name']}_{VERSION}"


def main():
    if "--task" in sys.argv:
        load_task(sys.argv[sys.argv.index("--task") + 1])
    port = int(os.environ.get("KN_REVIEW_PORT", "8765"))
    if not SOURCE.exists():
        sys.exit(f"source CSV not found: {SOURCE}")
    _, rows, h = load_source()
    exp = expected_hash()
    print(f"source  {rel(SOURCE)}  rows={len(rows)}  sha256 {'OK' if exp == h else 'MISMATCH'}"
          + (f"  task={TASK['name']} blind={bool(TASK.get('blind'))}" if TASK else ""))
    print(f"progress {PROGRESS}")
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}/"
    print(f"open {url}   (Ctrl+C to stop)")
    if "--no-browser" not in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
