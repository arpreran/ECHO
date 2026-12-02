"""API checks for tools/kn_eval_review/server.py. Run through run_tests.py, which starts a server whose progress and
exports go to a temporary folder (KN_REVIEW_DIR):  python api_checks.py <base url>"""
import csv, hashlib, io, json, sys, urllib.request, urllib.error
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
BASE = sys.argv[1]
SRC = Path(__file__).resolve().parents[3] / "datasets" / "gold" / "kn_sentiment_eval" / "kn_sentiment_eval_v0.1_UNVERIFIED.csv"
before = hashlib.sha256(SRC.read_bytes()).hexdigest()
ok = []


def req(method, path, body=None, headers=None):
    h = {"Content-Type": "application/json", **(headers or {})}
    r = urllib.request.Request(BASE + path, method=method, data=json.dumps(body).encode() if body is not None else None, headers=h)
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def check(name, cond):
    ok.append(cond); print(("PASS " if cond else "FAIL ") + name)


s, d = req("GET", "/api/data")
check("GET /api/data 200, 357 rows, checksum OK", s == 200 and len(d["rows"]) == 357 and d["hash_ok"])
ids = [r["id"] for r in d["rows"]]
check("ids unique and sequential", len(set(ids)) == 357 and ids[0] == "kn-eval-0001" and ids[-1] == "kn-eval-0357")
s, p = req("GET", "/api/progress")
check("empty progress initially", s == 200 and p["reviews"] == {})
reviews = {"kn-eval-0001": {"label": "positive", "notes": "", "at": 1},
           "kn-eval-0002": {"label": "drop", "notes": "ಅಸಹಜ ವಾಕ್ಯ, comma, \"quote\"\nnewline", "at": 2},
           "kn-eval-0050": {"label": "mixed", "notes": "", "at": 3},
           "kn-eval-0100": {"label": "", "notes": "note only", "at": 4},
           "kn-eval-0101": {"label": "", "notes": "   ", "at": 5}}
s, r = req("PUT", "/api/progress", {"updated_at": 10, "reviews": reviews})
check("PUT valid progress 200, empty rows pruned", s == 200 and r["saved"] == 4)
s, p = req("GET", "/api/progress")
check("progress round-trips; stores no sentence text", p["reviews"]["kn-eval-0002"]["notes"].startswith("ಅಸಹಜ")
      and "text" not in json.dumps(p["reviews"]) and p["source_sha256"] == before)
s, r = req("PUT", "/api/progress", {"reviews": {"kn-eval-0001": {"label": "great"}}})
check("bad label rejected (400)", s == 400)
s, r = req("PUT", "/api/progress", {"reviews": {"kn-eval-9999": {"label": "positive"}}})
check("unknown id rejected (400)", s == 400)
s, r = req("PUT", "/api/progress", {"reviews": {"kn-eval-0001": {"label": "positive", "notes": "x" * 2001}}})
check("over-long notes rejected (400)", s == 400)
s, r = req("PUT", "/api/progress", {"reviews": {}}, {"Origin": "http://evil.example"})
check("cross-origin write rejected (403)", s == 403)
s, r = req("POST", "/api/export", {"reviews": {}}, {"Origin": "http://evil.example"})
check("cross-origin export rejected (403)", s == 403)
s, p = req("GET", "/api/progress")
check("rejected writes left progress unchanged", len(p["reviews"]) == 4)
s, r = req("POST", "/api/export", {"reviews": p["reviews"]})
check("export 200", s == 200 and r["reviewed"] == 3 and r["total"] == 357)
out = Path(r["file"]) if Path(r["file"]).is_absolute() else None
exp_rows = list(csv.DictReader(io.StringIO(r["csv"])))
src_rows = list(csv.DictReader(io.StringIO(SRC.read_bytes().decode("utf-8-sig"))))
same = all(a[k] == b[k] for a, b in zip(src_rows, exp_rows) for k in a if k not in ("verified_label", "verifier_notes"))
check("export: same 357 rows, order, ids, text and every original column (incl. proposed_label)", len(exp_rows) == 357 and same)
check("export: verified_label / notes filled only where reviewed",
      exp_rows[0]["verified_label"] == "positive" and exp_rows[1]["verified_label"] == "drop"
      and exp_rows[1]["verifier_notes"] == reviews["kn-eval-0002"]["notes"] and exp_rows[99]["verified_label"] == ""
      and exp_rows[99]["verifier_notes"] == "note only" and sum(bool(x["verified_label"]) for x in exp_rows) == 3)
disk = out.read_bytes() if out else b""
check("export file on disk is UTF-8 with BOM and matches response", disk.startswith(b"\xef\xbb\xbf") and disk.decode("utf-8-sig") == r["csv"])
check("export header identical to source header", r["csv"].splitlines()[0] == SRC.read_bytes().decode("utf-8-sig").splitlines()[0])
s, r = req("GET", "/../../backend/.env")
check("no file serving beyond the page (404)", s == 404)
# ---- regression: query strings must not change routing (they used to return {"error": "not found"})
def get_raw(path):
    try:
        with urllib.request.urlopen(BASE + path) as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", ""), e.read()


page = get_raw("/")[2]
for q in ("/?utm_source=chatgpt.com", "/?fbclid=test", "/index.html?source=test", "/?", "/index.html?a=1&b=%E0%B2%95"):
    s_, ct, b = get_raw(q)
    check(f"GET {q} -> 200 review page", s_ == 200 and ct.startswith("text/html") and b == page)
for q in ("/api/data?source=test", "/api/data?x=1&y=2"):
    s_, ct, b = get_raw(q)
    check(f"GET {q} -> 200, 357 rows", s_ == 200 and len(json.loads(b)["rows"]) == 357)
s_, ct, b = get_raw("/api/progress?source=test")
check("GET /api/progress?source=test -> 200, same progress", s_ == 200 and json.loads(b)["reviews"] == req("GET", "/api/progress")[1]["reviews"])
for q in ("/nope?fbclid=1", "/api/unknown?x=1", "/index.htm?x"):
    check(f"GET {q} -> still 404", get_raw(q)[0] == 404)
s, r = req("PUT", "/api/progress?source=test", {"updated_at": 20, "reviews": p["reviews"]}, {"Origin": BASE})
check("PUT /api/progress?source=test with same Origin -> 200", s == 200 and r["saved"] == 4)
s, r = req("POST", "/api/export?source=test", {"reviews": p["reviews"]}, {"Origin": BASE})
check("POST /api/export?source=test with same Origin -> 200", s == 200 and r["reviewed"] == 3)
host = BASE.split("://", 1)[1]
for o in ("https://evil.example", f"https://{host}", f"http://{host}.evil.example", "null", "http://localhost:1"):
    s1, _ = req("PUT", "/api/progress?source=test", {"reviews": {}}, {"Origin": o})
    s2, _ = req("POST", "/api/export?fbclid=x", {"reviews": {}}, {"Origin": o})
    check(f"foreign Origin {o!r} still rejected with a query string (PUT {s1}, POST {s2})", s1 == 403 and s2 == 403)
check("PUT to an unknown path with a query -> 403", req("PUT", "/api/data?x=1", {"reviews": {}})[0] == 403)
check("progress unchanged by rejected writes", len(req("GET", "/api/progress")[1]["reviews"]) == 4)

after = hashlib.sha256(SRC.read_bytes()).hexdigest()
check("source CSV byte-identical after all operations", before == after)
print(f"{sum(ok)}/{len(ok)} passed")
sys.exit(0 if all(ok) else 1)
