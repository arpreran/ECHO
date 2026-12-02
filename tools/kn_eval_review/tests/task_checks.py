"""API checks for review tasks (--task): the blind second-annotation task and the dev-set task.

    python task_checks.py <base url> <review dir> <blind|dev>

Run through run_tests.py, which starts the server with --task and a temporary KN_REVIEW_DIR.
"""
from __future__ import annotations

import csv, io, json, sys, urllib.request
from pathlib import Path

BASE, RDIR, MODE = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
ROOT = Path(__file__).resolve().parents[3]
results: list[bool] = []


def check(name: str, cond: bool, extra: str = "") -> None:
    results.append(bool(cond))
    print(f"{'PASS' if cond else 'FAIL'} {name}{'  ' + extra if extra else ''}")


def req(path: str, method: str = "GET", body=None, origin: str | None = None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method, headers={"Content-Type": "application/json"})
    if origin:
        r.add_header("Origin", origin)
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8")


task = json.loads((ROOT / "tools" / "kn_eval_review" / "tasks" / ("kn_second_annotation_v0.1.json" if MODE == "blind" else "kn_sentiment_dev_v0.1.json")).read_text(encoding="utf-8"))
src = ROOT / task["source"]
src_bytes = src.read_bytes()
st, raw = req("/api/data?utm_source=test")
d = json.loads(raw)
check("data loads (with a query string)", st == 200 and len(d["rows"]) > 0, f"{len(d['rows'])} rows")
check("source checksum OK against the task file", d["hash_ok"] is True)
check("task name reported", d["task"] == task["name"])
if MODE == "blind":
    check("blind flag set", d["blind"] is True)
    check("only id and text are sent", d["fields"] == ["id", "text"] and all(set(r) == {"id", "text"} for r in d["rows"]))
    for word in ("proposed_label", "adjudicated", "acceptable_alternative", "gloss_en", "category", "kn-eval-"):
        check(f"response contains no '{word}'", word not in raw)
    check("100 items, ids kn2a-001..100", [r["id"] for r in d["rows"]] == [f"kn2a-{i:03d}" for i in range(1, 101)])
else:
    check("not blind; proposed labels and glosses visible", d["blind"] is False and "proposed_label" in d["fields"] and "gloss_en" in d["fields"])
    check("184 rows, ids kn-dev-0001..0184", [r["id"] for r in d["rows"]] == [f"kn-dev-{i:04d}" for i in range(1, 185)])

first = d["rows"][0]["id"]
st, _ = req("/api/progress", "PUT", {"updated_at": 1, "reviews": {first: {"label": "neutral", "notes": "alt: negative", "at": 1}}}, origin=BASE)
check("save progress (same origin)", st == 200)
prog = json.loads((RDIR / f"progress_{task['version']}.json").read_text(encoding="utf-8"))
check("progress written to the task's review dir", prog["reviews"][first]["label"] == "neutral")
st, _ = req("/api/progress", "PUT", {"reviews": {}}, origin="https://evil.example")
check("foreign origin still rejected", st == 403)
st, _ = req("/api/progress", "PUT", {"reviews": {"kn-eval-0001": {"label": "neutral"}}}, origin=BASE)
check("ids from another dataset rejected", st == 400)
st, raw = req("/api/export", "POST", {"reviews": {first: {"label": "neutral", "notes": "alt: negative", "at": 1}}}, origin=BASE)
j = json.loads(raw)
check("export ok, named after the task", st == 200 and j["name"].startswith(f"{task['name']}_{task['version']}_REVIEWED_"), j.get("name", raw[:80]))
rows = list(csv.DictReader(io.StringIO((RDIR / j["name"]).read_bytes().decode("utf-8-sig"), newline="")))
src_rows = list(csv.DictReader(io.StringIO(src_bytes.decode("utf-8-sig"), newline="")))
cols = list(rows[0])
expect_cols = list(src_rows[0]) + ([] if "verified_label" in src_rows[0] else ["verified_label", "verifier_notes"])
check("export columns = source columns + verified_label/verifier_notes", cols == expect_cols, str(cols))
check("export keeps every source value", all(r[c] == s[c] for r, s in zip(rows, src_rows) for c in src_rows[0] if c not in ("verified_label", "verifier_notes")))
check("export carries the label and notes", rows[0]["verified_label"] == "neutral" and rows[0]["verifier_notes"] == "alt: negative")
check("source file byte-identical", src.read_bytes() == src_bytes)
print(f"{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
