"""Tooling for the LID v2 human-annotated gold evaluation set.

    python experiments/lid_v2/gold_tools.py make-pool
        Sample UNVERIFIED candidates (test splits only) and elicitation slots;
        write datasets/gold/lid_v2/candidates_v0.jsonl, candidates_manifest.json and CSV templates.
    python experiments/lid_v2/gold_tools.py export --annotator A1 [--include-reserve]
        Write blank annotation sheets for one annotator (items + tokens CSV).
    python experiments/lid_v2/gold_tools.py fill-elicited elicitation_W1.csv
        Load writer-supplied texts into elicitation slots and tokenise them (offsets computed here).
    python experiments/lid_v2/gold_tools.py import annotations_items_A1.csv annotations_tokens_A1.csv
        Attach one annotator's labels to the working file.
    python experiments/lid_v2/gold_tools.py validate
    python experiments/lid_v2/gold_tools.py iaa
    python experiments/lid_v2/gold_tools.py promote --version 1
        Freeze items that are agreed or adjudicated into gold_v1.jsonl + blocklist_keys.txt.

Nothing here invents labels: make-pool writes empty annotation lists, and promote refuses
items without two independent human annotations (or an adjudication).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

WORKING = C.GOLD_DIR / "candidates_v0.jsonl"
SENT_LABELS = ["en", "kn", "ta", "ml", "te", "other_indic", "mixed", "ambiguous", "other_language", "not_language"]
TOKEN_LABELS = ["en", "kn", "ta", "ml", "te", "other_indic", "ne", "univ", "mixed", "ambiguous", "other"]
LANG_LABELS = ["en", "kn", "ta", "ml", "te", "other_indic"]

# Per target language: (stratum, [(frame, n_in_quota), ...], n_elicited). Quota = corpus + elicited.
# Every corpus frame is oversampled 2x; the extra half are ordered reserves (reserve = true).
PLAN = {}
for _l in ("kn", "ta", "ml"):
    PLAN[_l] = [("short_romanized", [("dcm_short", 40)], 15), ("romanized_conversational", [("dcm_conv", 30)], 10),
                ("formal_romanized", [("dak_rom", 15)], 0), ("native_script", [("dcm_native", 15), ("dak_native", 15)], 0),
                ("mixed_script", [("dcm_mixed_script", 10)], 0), ("code_mixed_en", [("dcm_codemixed", 40)], 10),
                ("spelling_variation", [], 25), ("ambiguous_short_word", [("ambiguous_words", 25)], 0)]
PLAN["te"] = [("short_romanized", [], 55), ("romanized_conversational", [], 40),
              ("formal_romanized", [("dak_rom", 15)], 0), ("native_script", [("dak_native", 30)], 0),
              ("mixed_script", [], 10), ("code_mixed_en", [], 50),
              ("spelling_variation", [], 25), ("ambiguous_short_word", [("ambiguous_words", 25)], 0)]
PLAN["en"] = [("short_romanized", [("en_short", 60), ("not_lang_short", 20)], 0),
              ("romanized_conversational", [("en_conv", 60)], 0), ("informal_social", [("not_lang", 50)], 0),
              ("english_with_entities", [], 35), ("ambiguous_short_word", [("ambiguous_words", 25)], 0)]
assert all(sum(sum(q for _, q in srcs) + e for _, srcs, e in v) == 250 for v in PLAN.values())

# Scenario prompts for elicitation (English instructions; writers answer in the target language).
SCENARIOS = [
    "Ask a friend whether they have eaten.", "Tell a friend you are going home now.", "Ask someone what they are doing.",
    "Say you will be late because of traffic.", "Ask your mother what is for dinner.", "Tell a friend the film was very good.",
    "Complain that the exam was hard.", "Ask a friend where they are.", "Say you are tired and going to sleep.",
    "Ask a colleague if the meeting is cancelled.", "Tell a friend to call you back.", "Say happy birthday to a friend.",
    "Ask the shopkeeper how much something costs.", "Tell someone you reached safely.", "Ask a friend to come to a cricket match.",
    "Say the internet is not working.", "Ask a sibling to bring something from the shop.", "Say the weather is very hot today.",
    "Ask a friend how they are.", "Tell a friend you got the job.", "Say sorry for not replying.", "Ask when the bus will come.",
    "Say you are coming in five minutes.", "Ask a friend to share the class notes.", "React to a funny video.",
    "Say thanks for the help.", "Ask if the office is open tomorrow.", "Tell a friend the food was too spicy.",
    "Say you are busy now and will talk later.", "Ask a friend which movie to watch this weekend.",
]
SPELLING_PROMPT = ("Write a common everyday message (any scenario above) the way you normally type it; then give one "
                   "other spelling of the same message that you have seen other people use. Each spelling is one item.")
ENTITY_PROMPT = "Write a short English comment about a film, actor, cricketer, city or brand from South India."


def rng_for(*parts) -> np.random.Generator:
    return np.random.default_rng(int(hashlib.md5("|".join(map(str, parts)).encode()).hexdigest(), 16) % (2 ** 32))


# ------------------------------------------------------------------ frames
def build_frames() -> dict:
    sents = [r for r in C.read_jsonl_gz(C.PROCESSED / "sentences.jsonl.gz") if r["split"] == "test"]
    not_lang = [r for r in C.read_jsonl_gz(C.PROCESSED / "dcm_not_language_pool.jsonl.gz") if r["source_split"] == "test"]
    words = [w for w in C.read_jsonl_gz(C.PROCESSED / "words.jsonl.gz") if w["split"] == "test" and w["human_attested"]]
    en_lex = english_reference_lexicon()

    def is_codemixed(text):
        alpha = [t["token"].lower() for t in C.tokens_with_offsets(text) if t["script"] == "Latin" and t["token"].isalpha()]
        return any(w in en_lex for w in alpha) and any(w not in en_lex for w in alpha)

    F = defaultdict(list)
    for r in sents:
        lab, src, form, n = r["label"], r["source"], r["form"], r["n_words"]
        if src == "dravidiancodemix" and form == "romanized":
            if n <= 3:
                F[("dcm_short", lab)].append(r)
            elif n <= 15:
                F[("dcm_conv", lab)].append(r)
                if is_codemixed(r["text"]):
                    F[("dcm_codemixed", lab)].append(r)
        if src == "dravidiancodemix" and form == "mixed_script":
            F[("dcm_mixed_script", lab)].append(r)
        if src == "dravidiancodemix" and form == "native":
            F[("dcm_native", lab)].append(r)
        if src == "dakshina" and r.get("variant") == "native" and n <= 15:
            F[("dak_native", lab)].append(r)
        if src == "dakshina" and r.get("variant") == "romanized" and 2 <= n <= 15 and r["clean"]:
            F[("dak_rom", lab)].append(r)
        if src == "tatoeba" and lab == "en":
            (F[("en_short", "en")] if n <= 3 else F[("en_conv", "en")] if n <= 15 else []).append(r)
    for r in not_lang:
        if C.text_type(r["text"]) == "romanized" and 4 <= C.n_word_tokens(r["text"]) <= 30:
            F[("not_lang", "en")].append({**r, "label": None})
        if C.text_type(r["text"]) == "romanized" and C.n_word_tokens(r["text"]) <= 3:
            F[("not_lang_short", "en")].append({**r, "label": None})
    for w in words:
        prim = [l for l in w["labels"] if l in C.PRIMARY]
        if len(prim) >= 2 and 2 <= w["length"] <= 6 and not w["named_entity"]:
            for l in prim:
                F[("ambiguous_words", l)].append({"text": w["word"], "source": "word-lists", "source_id": f"word:{w['word']}",
                                                  "label": None, "weak": "|".join(prim),
                                                  "licence": "CC BY-SA 4.0 / CC BY / CC BY 2.0 FR"})
    return F


def english_reference_lexicon() -> set[str]:
    from build_datasets import english_lexicon, load_tatoeba
    return english_lexicon(load_tatoeba())[0]


def make_item(lang, stratum, k, reserve, r=None, prompt=None):
    text = r["text"] if r else ""
    src = r["source"] if r else "elicited"
    if src == "dravidiancodemix" and r and str(r.get("raw_label", "")).lower().startswith("not"):
        src = "dravidiancodemix-not-language"
    return {"item_id": f"g2-{lang}-{stratum}-{k:04d}", "text": text, "origin": "corpus" if r else "elicited",
            "source": src, "source_id": r.get("source_id") if r else None,
            "licence": r.get("licence", "") if r else "CC BY 4.0 (contributor consent required)",
            "stratum": stratum, "target_language": lang,
            "weak_label": (r.get("weak") or r.get("label") or r.get("raw_label")) if r else None,
            "rank": k, "reserve": reserve, "prompt": prompt, "variant_group": None, "writer_id": None,
            "writer_intended_language": None, "status": "unverified",
            "tokens": [{"i": i, **t} for i, t in enumerate(C.tokens_with_offsets(text))] if text else [],
            "annotations": [], "adjudication": None, "gold": None}


def cmd_make_pool(_args) -> None:
    if WORKING.exists():
        sys.exit(f"{WORKING} exists; refusing to overwrite a working file that may hold annotations.")
    F = build_frames()
    items, frames_report, shortfalls = [], {}, {}
    used = set()
    for lang, plan in PLAN.items():
        for stratum, sources, n_elicit in plan:
            k = 0
            for frame_name, n in sources:
                fl = "en" if frame_name in ("en_short", "en_conv", "not_lang", "not_lang_short") else lang
                frame = [r for r in F[(frame_name, fl)] if C.norm_key(r["text"]) not in used]
                frames_report[f"{lang}/{stratum}/{frame_name}"] = len(frame)
                rng = rng_for(lang, stratum, frame_name)
                pick = [frame[i] for i in rng.permutation(len(frame))[:2 * n]]
                if len(pick) < 2 * n:
                    shortfalls[f"{lang}/{stratum}/{frame_name}"] = {"in_quota_needed": n, "reserves_needed": n,
                                                                     "available": len(pick)}
                for j, r in enumerate(pick):
                    used.add(C.norm_key(r["text"]))
                    items.append(make_item(lang, stratum, k, j >= n, r)); k += 1
            prng = rng_for(lang, stratum, "prompts")
            for j in range(n_elicit):
                prompt = (SPELLING_PROMPT if stratum == "spelling_variation" else ENTITY_PROMPT
                          if stratum == "english_with_entities" else SCENARIOS[int(prng.integers(len(SCENARIOS)))])
                items.append(make_item(lang, stratum, k, False, None, prompt)); k += 1
    WORKING.parent.mkdir(parents=True, exist_ok=True)
    save_items(items)
    inq = [it for it in items if not it["reserve"]]
    manifest = {"seed_rule": "numpy default_rng(md5(language|stratum|frame)) per frame",
                "status": "ALL UNVERIFIED - no human annotations yet. Not gold data.",
                "items_total": len(items), "items_in_quota": len(inq), "reserves": len(items) - len(inq),
                "frames": frames_report, "shortfalls": shortfalls,
                "in_quota_by_language": dict(Counter(it["target_language"] for it in inq)),
                "in_quota_by_language_origin": {"/".join(k): v for k, v in sorted(Counter((it["target_language"], it["origin"]) for it in inq).items())},
                "in_quota_by_language_stratum": {"/".join(k): v for k, v in sorted(Counter((it["target_language"], it["stratum"]) for it in inq).items())}}
    (C.GOLD_DIR / "candidates_manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    write_templates(items)
    print(json.dumps(manifest, indent=1))


# ------------------------------------------------------------------ io
def load_items(path=WORKING) -> list[dict]:
    return [json.loads(l) for l in open(path, encoding="utf-8")]


def save_items(items, path=WORKING) -> None:
    tmp = Path(str(path) + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    tmp.replace(path)


ITEM_COLS = ["item_id", "target_language", "stratum", "text", "annotator_id", "sentence_label", "dominant_language",
             "ambiguous_between", "confidence", "notes"]
TOKEN_COLS = ["item_id", "i", "token", "start", "end", "annotator_id", "token_label", "token_note"]


def write_templates(items, annotator: str = "", include_reserve: bool = True, suffix: str = "template") -> None:
    sel = [it for it in items if it["text"] and (include_reserve or not it["reserve"])]
    with open(C.GOLD_DIR / f"annotation_items_{suffix}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(ITEM_COLS)
        for it in sel:
            w.writerow([it["item_id"], it["target_language"], it["stratum"], it["text"], annotator, "", "", "", "", ""])
    with open(C.GOLD_DIR / f"annotation_tokens_{suffix}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(TOKEN_COLS)
        for it in sel:
            for t in it["tokens"]:
                w.writerow([it["item_id"], t["i"], t["token"], t["start"], t["end"], annotator, "", ""])
    with open(C.GOLD_DIR / f"elicitation_{suffix}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["item_id", "target_language", "stratum", "prompt", "writer_id", "text",
                                       "writer_intended_language", "variant_group"])
        for it in items:
            if it["origin"] == "elicited" and not it["text"]:
                w.writerow([it["item_id"], it["target_language"], it["stratum"], it["prompt"], "", "", "", ""])


def cmd_export(args) -> None:
    write_templates(load_items(), args.annotator, args.include_reserve, suffix=args.annotator)
    print("wrote sheets for", args.annotator)


def cmd_fill_elicited(args) -> None:
    items = {it["item_id"]: it for it in load_items()}
    n = 0
    for row in csv.DictReader(open(args.csv, encoding="utf-8-sig")):
        it = items[row["item_id"]]
        if it["origin"] != "elicited":
            sys.exit(f"{row['item_id']} is not an elicitation slot")
        if not row["text"].strip():
            continue
        if not row["writer_id"].strip():
            sys.exit(f"{row['item_id']}: writer_id is required")
        it.update(text=row["text"].strip(), writer_id=row["writer_id"].strip(),
                  writer_intended_language=row["writer_intended_language"].strip() or None,
                  variant_group=row.get("variant_group", "").strip() or None)
        it["tokens"] = [{"i": i, **t} for i, t in enumerate(C.tokens_with_offsets(it["text"]))]
        n += 1
    save_items(list(items.values()))
    print("filled", n, "elicited items")


def cmd_import(args) -> None:
    items = {it["item_id"]: it for it in load_items()}
    toks = defaultdict(dict)
    tnotes = defaultdict(dict)
    for row in csv.DictReader(open(args.tokens_csv, encoding="utf-8-sig")):
        toks[row["item_id"]][int(row["i"])] = row["token_label"].strip()
        tnotes[row["item_id"]][int(row["i"])] = row.get("token_note", "").strip()
    n, errors = 0, []
    for row in csv.DictReader(open(args.items_csv, encoding="utf-8-sig")):
        if not row["sentence_label"].strip():
            continue
        it = items[row["item_id"]]
        ann_id = row["annotator_id"].strip()
        if not ann_id:
            errors.append(f"{row['item_id']}: annotator_id missing"); continue
        if it.get("writer_id") and it["writer_id"] == ann_id:
            errors.append(f"{row['item_id']}: writers may not annotate their own items"); continue
        tl = [toks[row["item_id"]].get(t["i"], "") for t in it["tokens"]]
        ann = {"annotator_id": ann_id, "round": args.round, "sentence_label": row["sentence_label"].strip(),
               "dominant_language": row["dominant_language"].strip() or None,
               "ambiguous_between": [x for x in row["ambiguous_between"].replace(",", "|").split("|") if x.strip()],
               "token_labels": tl, "confidence": int(row["confidence"]) if row["confidence"].strip() else None,
               "notes": row["notes"].strip(), "token_notes": [tnotes[row["item_id"]].get(t["i"], "") for t in it["tokens"]]}
        errs = check_annotation(it, ann)
        if errs:
            errors += [f"{row['item_id']}: {e}" for e in errs]; continue
        it["annotations"] = [a for a in it["annotations"] if a["annotator_id"] != ann_id] + [ann]
        it["status"] = "double_annotated" if len({a["annotator_id"] for a in it["annotations"]}) >= 2 else "annotated"
        n += 1
    save_items(list(items.values()))
    print(f"imported {n} annotations; {len(errors)} rejected")
    for e in errors[:50]:
        print("  ", e)


def check_annotation(it, a) -> list[str]:
    e = []
    if a["sentence_label"] not in SENT_LABELS:
        e.append(f"bad sentence_label {a['sentence_label']!r}")
    if a["sentence_label"] == "mixed" and a["dominant_language"] not in LANG_LABELS:
        e.append("mixed needs dominant_language")
    if a["sentence_label"] == "ambiguous" and len(a["ambiguous_between"]) < 2:
        e.append("ambiguous needs >= 2 languages in ambiguous_between")
    if any(x not in LANG_LABELS for x in a["ambiguous_between"]):
        e.append("bad language in ambiguous_between")
    if len(a["token_labels"]) != len(it["tokens"]) or any(t not in TOKEN_LABELS for t in a["token_labels"]):
        e.append("every token needs a valid token_label")
    if a["confidence"] not in (1, 2, 3):
        e.append("confidence must be 1, 2 or 3")
    return e


def cmd_validate(_args) -> None:
    items = load_items()
    problems = []
    ids = Counter(it["item_id"] for it in items)
    problems += [f"duplicate id {k}" for k, v in ids.items() if v > 1]
    for it in items:
        for t in it["tokens"]:
            if it["text"][t["start"]:t["end"]] != t["token"]:
                problems.append(f"{it['item_id']}: offset mismatch for token {t['i']}")
        recomputed = [t["token"] for t in C.tokens_with_offsets(it["text"])]
        if recomputed != [t["token"] for t in it["tokens"]]:
            problems.append(f"{it['item_id']}: tokens differ from the ECHO tokenizer")
        for a in it["annotations"]:
            problems += [f"{it['item_id']}/{a['annotator_id']}: {e}" for e in check_annotation(it, a)]
        if it["status"] == "gold" and not it["gold"]:
            problems.append(f"{it['item_id']}: status gold without gold labels")
    keys = Counter(C.norm_key(it["text"]) for it in items if it["text"])
    problems += [f"duplicate text key {k!r}" for k, v in keys.items() if v > 1 and k]
    # gold candidates must never be in training data
    train_keys = {C.norm_key(r["text"]) for r in C.read_jsonl_gz(C.PROCESSED / "sentences.jsonl.gz") if r["split"] != "test"}
    problems += [f"{it['item_id']}: text occurs in train/val data" for it in items if it["text"] and C.norm_key(it["text"]) in train_keys]
    print(json.dumps({"items": len(items), "status": dict(Counter(it["status"] for it in items)),
                      "problems": len(problems)}, indent=1))
    for p in problems[:100]:
        print("  ", p)
    if problems:
        sys.exit(1)


# ------------------------------------------------------------------ IAA
def cohen_kappa(a: list, b: list) -> float | None:
    assert len(a) == len(b)
    n = len(a)
    if n == 0:
        return None
    labels = sorted(set(a) | set(b))
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[l] * cb[l] for l in labels) / (n * n)
    return 1.0 if pe == 1 else round((po - pe) / (1 - pe), 4)


def pairs_for(items, first="A", second="B"):
    """The first two distinct annotators of each double-annotated item (annotator identities may differ per item)."""
    out = []
    for it in items:
        anns = sorted({a["annotator_id"]: a for a in it["annotations"]}.values(), key=lambda a: a["annotator_id"])
        if len(anns) >= 2:
            out.append((it, anns[0], anns[1]))
    return out


def iaa_report(items) -> dict:
    pairs = pairs_for(items)

    def block(sub):
        sa = [a["sentence_label"] for _, a, _ in sub]; sb = [b["sentence_label"] for _, _, b in sub]
        mixed = [(a["dominant_language"], b["dominant_language"]) for _, a, b in sub
                 if a["sentence_label"] == b["sentence_label"] == "mixed"]
        ta, tb = [], []
        for _, a, b in sub:
            ta += a["token_labels"]; tb += b["token_labels"]
        return {"items": len(sub),
                "sentence_kappa": cohen_kappa(sa, sb),
                "sentence_agreement": round(sum(x == y for x, y in zip(sa, sb)) / len(sa), 4) if sa else None,
                "dominant_language_kappa": cohen_kappa([x for x, _ in mixed], [y for _, y in mixed]) if mixed else None,
                "tokens": len(ta), "token_kappa": cohen_kappa(ta, tb),
                "token_agreement": round(sum(x == y for x, y in zip(ta, tb)) / len(ta), 4) if ta else None,
                "ambiguous_share": round(sum("ambiguous" in (x, y) for x, y in zip(sa, sb)) / len(sa), 4) if sa else None,
                "sentence_confusion": {f"{x}|{y}": n for (x, y), n in Counter(zip(sa, sb)).most_common() if x != y}}

    rep = {"overall": block(pairs)}
    for lang in C.PRIMARY:
        rep[lang] = block([p for p in pairs if p[0]["target_language"] == lang])
    rep["thresholds"] = {"sentence_kappa": 0.80, "token_kappa": 0.75}
    rep["meets_thresholds"] = {k: (v["sentence_kappa"] or 0) >= 0.80 and (v["token_kappa"] or 0) >= 0.75
                               for k, v in rep.items() if isinstance(v, dict) and "sentence_kappa" in v and v["items"]}
    return rep


def cmd_iaa(_args) -> None:
    rep = iaa_report(load_items())
    (C.GOLD_DIR / "iaa_report.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(json.dumps(rep, indent=1))


# ------------------------------------------------------------------ promote
def needs_adjudication(a, b) -> bool:
    return (a["sentence_label"] != b["sentence_label"] or a["dominant_language"] != b["dominant_language"]
            or sorted(a["ambiguous_between"]) != sorted(b["ambiguous_between"]) or a["token_labels"] != b["token_labels"]
            or 1 in (a["confidence"], b["confidence"]))


def decide(it) -> dict | None:
    """Final labels for an item, or None if it is not ready. Never invents labels."""
    if it["adjudication"]:
        j = it["adjudication"]
        return {"sentence_label": j["sentence_label"], "dominant_language": j.get("dominant_language"),
                "ambiguous_between": j.get("ambiguous_between", []), "token_labels": j["token_labels"],
                "decided_by": "adjudication"}
    anns = list({a["annotator_id"]: a for a in it["annotations"]}.values())
    anns = [a for a in anns if a["annotator_id"] != it.get("writer_id")]
    if len(anns) < 2:
        return None
    a, b = anns[0], anns[1]
    if needs_adjudication(a, b):
        return None
    return {"sentence_label": a["sentence_label"], "dominant_language": a["dominant_language"],
            "ambiguous_between": sorted(a["ambiguous_between"]), "token_labels": a["token_labels"], "decided_by": "agreement"}


def cmd_promote(args) -> None:
    items = load_items()
    gold, pending = [], Counter()
    for it in items:
        if "exclude" in " ".join(a.get("notes", "") for a in it["annotations"]):
            it["status"] = "rejected"; continue
        g = decide(it)
        if g is None:
            if len(it["annotations"]) >= 2:
                it["status"] = "needs_adjudication"
            pending[it["status"]] += 1
            continue
        it["gold"], it["status"] = g, "gold"
        gold.append(it)
    out = C.GOLD_DIR / f"gold_v{args.version}.jsonl"
    if out.exists():
        sys.exit(f"{out} exists: frozen versions are never overwritten")
    save_items(items)
    with open(out, "w", encoding="utf-8") as f:
        for it in gold:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    (Path(str(out) + ".sha256")).write_text(C.sha256_file(out) + "  " + out.name + "\n")
    keys = sorted({C.norm_key(it["text"]) for it in gold})
    bl = C.GOLD_DIR / "blocklist_keys.txt"
    old = set(bl.read_text(encoding="utf-8").split("\n")) - {""} if bl.exists() else set()
    bl.write_text("\n".join(sorted(old | set(keys))) + "\n", encoding="utf-8")
    (C.GOLD_DIR / f"gold_v{args.version}_iaa.json").write_text(json.dumps(iaa_report(items), indent=1), encoding="utf-8")
    print(f"gold items: {len(gold)}; not ready: {dict(pending)}; blocklist size: {len(old | set(keys))}")
    print("Re-run build_datasets.py so the new blocklist removes gold texts from train/val.")


def main() -> None:
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("make-pool")
    e = sp.add_parser("export"); e.add_argument("--annotator", required=True); e.add_argument("--include-reserve", action="store_true")
    f = sp.add_parser("fill-elicited"); f.add_argument("csv")
    i = sp.add_parser("import"); i.add_argument("items_csv"); i.add_argument("tokens_csv")
    i.add_argument("--round", default="main", choices=["pilot", "main", "reannotation"])
    sp.add_parser("validate"); sp.add_parser("iaa")
    p = sp.add_parser("promote"); p.add_argument("--version", type=int, required=True)
    args = ap.parse_args()
    {"make-pool": cmd_make_pool, "export": cmd_export, "fill-elicited": cmd_fill_elicited, "import": cmd_import,
     "validate": cmd_validate, "iaa": cmd_iaa, "promote": cmd_promote}[args.cmd](args)


if __name__ == "__main__":
    main()
