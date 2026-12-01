"""Stage 3: baseline benchmark of the existing LID systems on the cleaned v2 test sets.

Systems (none is retrained here):
  v1.1   deployed 13-class system: models/lid + backend/nlp_lab (commit fde4874), short-input fusion
         alpha from experiments/results/short_text_lid.json -- exactly what NLPService loads.
  v1.0   historical 5-class system (en, kn, ta, ml, hi) restored from commit 5869594 into
         models/lid_v2/baselines/v1_0_5class (models + code), alpha 0.25. Source of the
         historical 95.94% / 72.79% / 74.19% figures.
  langid off-the-shelf langid.py 1.1.6 (reference only; sentence level).

Every system is run through its own public decision function (LIDSystem.identify / .tag), so the
numbers describe what the application returns, not a re-implementation.

    python experiments/lid_v2/baseline.py predict --system v1.1     (also v1.0, langid)
    python experiments/lid_v2/baseline.py report
Outputs in experiments/results/lid_v2/: predictions_<system>.jsonl.gz, baseline_report.json
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
import time
from collections import Counter
from pathlib import Path

import joblib
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

V10_DIR = C.MODELS_V2 / "baselines" / "v1_0_5class"
SYSTEMS = ("v1.1", "v1.0", "langid")
REPORT_SYSTEMS = SYSTEMS + ("v2.0",)   # v2.0 predictions come from train_v2.py predict-test


# ===================================================================== systems
def load_system(name: str):
    if name == "v1.1":
        from nlp_lab.lid import LIDSystem
        alpha = json.loads((C.ROOT / "experiments/results/short_text_lid.json").read_text())["selected_alpha"]
        return LIDSystem.load(short_text_alpha=alpha), alpha
    if name == "v1.0":
        sys.path.insert(0, str(V10_DIR))
        L10 = importlib.import_module("nlp_lab_v10.lid")
        alpha = json.loads((V10_DIR / "short_text_lid.json").read_text())["selected_alpha"]
        lid = L10.LIDSystem(joblib.load(V10_DIR / "word_lid.joblib"), joblib.load(V10_DIR / "sentence_lid.joblib"), alpha)
        return lid, alpha
    raise ValueError(name)


LANGID_MAP = {"en": "en", "kn": "kn", "ta": "ta", "ml": "ml", "te": "te",
              **{c: C.OTHER_INDIC for c in ("hi", "mr", "gu", "pa", "bn", "ur", "sd", "si", "ne", "or", "as")}}


def sentence_record(lid, text: str) -> dict:
    r = lid.identify(text)
    prim = r["primary_language"]
    pred = C.to_v2(prim)
    sp = r["sentence_probabilities"]
    if r["decision_source"] == "unicode-script":
        conf = 1.0
    elif sp:
        conf = C.merge_probs(sp).get(pred) if pred in C.V2_LABELS else None
    else:
        conf = None
    return {"pred_raw": prim, "pred": pred, "conf": None if conf is None else round(float(conf), 5),
            "uncertain": bool(r["uncertain"]), "decision_source": r["decision_source"]}


# ================================================================= predict
def cmd_predict(args) -> None:
    C.RESULTS.mkdir(parents=True, exist_ok=True)
    sents = [r for r in C.read_jsonl_gz(C.PROCESSED / "sentences.jsonl.gz") if r["split"] == "test"]
    variants = C.read_jsonl_gz(C.PROCESSED / "spelling_variants_test.jsonl.gz")
    cm = C.read_jsonl_gz(C.PROCESSED / "codemix_synthetic_test.jsonl.gz")
    t0 = time.time()
    out_rows = []
    if args.system == "langid":
        import langid
        for kind, rows in (("sentence", sents), ("spelling_variant", variants)):
            for r in rows:
                code = langid.classify(r["text"])[0]
                out_rows.append({"kind": kind, "id": r["id"], "pred_raw": code, "pred": LANGID_MAP.get(code, "other"),
                                 "conf": None, "uncertain": False})
    else:
        lid, alpha = load_system(args.system)
        for k, r in enumerate(sents):
            out_rows.append({"kind": "sentence", "id": r["id"], **sentence_record(lid, r["text"])})
            if k % 10000 == 0:
                print(args.system, "sentences", k, f"{time.time() - t0:.0f}s", flush=True)
        for r in variants:
            out_rows.append({"kind": "spelling_variant", "id": r["id"], **sentence_record(lid, r["text"])})
        # token level (synthetic code-mixed): the system's own tagger, on the exact text
        for e in cm:
            tags = lid.tag(e["text"])
            assert [t.token for t in tags] == [t["token"] for t in e["tokens"]]
            out_rows.append({"kind": "token_tags", "id": e["id"], "pred_raw": [t.lang for t in tags],
                             "conf": [t.confidence for t in tags], "uncertain": [bool(t.uncertain) for t in tags]})
        # word level: the word model alone (what the token decoder starts from)
        words = [w for w in C.read_jsonl_gz(C.PROCESSED / "words.jsonl.gz") if w["split"] == "test"]
        P = lid.word_model.predict_proba([w["word"] for w in words])
        classes = list(lid.word_model.classes_)
        for w, row in zip(words, P):
            merged = C.merge_probs(dict(zip(classes, row)))
            pred = max(merged, key=merged.get)
            out_rows.append({"kind": "word", "id": w["word"], "pred_raw": classes[int(row.argmax())], "pred": pred,
                             "pred_merged_argmax": pred, "pred_raw_v2": C.to_v2(classes[int(row.argmax())]),
                             "conf": round(float(merged[pred]), 5)})
    n = C.write_jsonl_gz(C.RESULTS / f"predictions_{args.system}.jsonl.gz", out_rows)
    print(f"{args.system}: wrote {n} predictions in {time.time() - t0:.0f}s")


# ================================================================== report
def selective(rows) -> dict:
    if not rows:
        return {}
    unc = np.array([r["uncertain"] for r in rows]); ok = np.array([r["pred"] == r["gold"] for r in rows])
    err = ~ok
    return {"flagged_share": round(float(unc.mean()), 4),
            "accuracy_unflagged": round(float(ok[~unc].mean()), 4) if (~unc).any() else None,
            "accuracy_flagged": round(float(ok[unc].mean()), 4) if unc.any() else None,
            "errors_flagged_share": round(float(unc[err].mean()), 4) if err.any() else None,
            "flagged_that_are_errors": round(float(err[unc].mean()), 4) if unc.any() else None}


def score(rows, with_ci=False, with_cal=False) -> dict:
    if not rows:
        return {"n": 0}
    y = [r["gold"] for r in rows]; p = [r["pred"] for r in rows]
    m = C.classification_metrics(y, p, C.V2_LABELS)
    if with_ci and len(rows) >= 30:
        m["accuracy_ci95"] = C.bootstrap_ci(y, p, "accuracy", n=500)
        m["macro_f1_ci95"] = C.bootstrap_ci(y, p, "macro_f1", n=300)
    if with_cal:
        cr = [r for r in rows if r.get("conf") is not None]
        if cr:
            m["calibration"] = C.calibration([r["conf"] for r in cr], [r["pred"] == r["gold"] for r in cr])
    if rows and "uncertain" in rows[0]:
        m["uncertain_flag"] = selective(rows)
    return m


def sentence_slices(rows) -> dict:
    rom = [r for r in rows if r["form"] == "romanized"]
    S = {
        "all": rows,
        "native_script": [r for r in rows if r["form"] == "native"],
        "mixed_script": [r for r in rows if r["form"] == "mixed_script"],
        "romanized_all": rom,
        "romanized_clean": [r for r in rom if r["clean"]],
        "romanized_formal_dakshina": [r for r in rom if r["source"] == "dakshina"],
        "romanized_informal_dcm": [r for r in rom if r["source"] == "dravidiancodemix"],
        "romanized_english_tatoeba": [r for r in rom if r["source"] == "tatoeba"],
        "romanized_short_1to3": [r for r in rom if r["n_words"] <= 3],
        "romanized_short_1to3_clean": [r for r in rom if r["n_words"] <= 3 and r["clean"]],
        "romanized_single_word_clean": [r for r in rom if r["n_words"] == 1 and r["clean"]],
        "romanized_long_8plus": [r for r in rom if r["n_words"] >= 8],
        "romanized_short_informal_dcm": [r for r in rom if r["n_words"] <= 3 and r["source"] == "dravidiancodemix"],
        "romanized_primary_only_clean": [r for r in rom if r["clean"] and r["gold"] in C.PRIMARY],
    }
    for b in ("1", "2-3", "4-7", "8-15", "16+"):
        S[f"romanized_len_{b}"] = [r for r in rom if r["length_bucket"] == b]
    return S


def cmd_report(_args) -> None:
    sents = {r["id"]: r for r in C.read_jsonl_gz(C.PROCESSED / "sentences.jsonl.gz") if r["split"] == "test"}
    variants = {r["id"]: r for r in C.read_jsonl_gz(C.PROCESSED / "spelling_variants_test.jsonl.gz")}
    cm = {e["id"]: e for e in C.read_jsonl_gz(C.PROCESSED / "codemix_synthetic_test.jsonl.gz")}
    words = {w["word"]: w for w in C.read_jsonl_gz(C.PROCESSED / "words.jsonl.gz") if w["split"] == "test"}
    report = {"test_set_sizes": {"sentences": len(sents), "spelling_variants": len(variants), "codemix_synthetic": len(cm),
                                 "words": len(words)},
              "label_space": C.V2_LABELS,
              "notes": ["v1.0 cannot output Telugu (te) and has no Telugu-script rule: its te recall is 0 by design.",
                        "Single-class subsets (e.g. Tatoeba) have macro-F1 = F1 of that class.",
                        "conf = model probability of the predicted v2 class (13 v1 classes summed into 6); 1.0 for script-rule decisions.",
                        "codemix_synthetic is SYNTHETIC; v1.1's decoder thresholds were tuned (experiments/context_lid.py) "
                        "on code-mixed sentences built from the same Dakshina test sentences, which favours v1.1 slightly.",
                        "Word-level English test strings were in v1's English vocabulary source (Tatoeba counts) only "
                        "through the train hash split; test strings are unseen by v1 for English."]}
    for system in REPORT_SYSTEMS:
        f = C.RESULTS / f"predictions_{system}.jsonl.gz"
        if not f.exists():
            continue
        preds = C.read_jsonl_gz(f)
        R = {}
        # ---- sentences
        rows = []
        for p in preds:
            if p["kind"] == "sentence":
                s = sents[p["id"]]
                rows.append({**p, "gold": s["label"], "form": s["form"], "source": s["source"], "n_words": s["n_words"],
                             "length_bucket": s["length_bucket"], "clean": s["clean"]})
        main_slices = {"all", "romanized_all", "romanized_clean", "romanized_short_1to3_clean", "romanized_informal_dcm",
                       "native_script", "romanized_long_8plus", "romanized_primary_only_clean"}
        R["sentence"] = {k: score(v, with_ci=k in main_slices, with_cal=k.startswith("romanized"))
                         for k, v in sentence_slices(rows).items()}
        R["sentence_by_source_form_length"] = {
            f"{src}/{form}/{lb}": {"n": len(g), "accuracy": round(float(np.mean([r['pred'] == r['gold'] for r in g])), 4)}
            for (src, form, lb), g in _group(rows, lambda r: (r["source"], r["form"], r["length_bucket"])).items()}
        # ---- spelling variants (paired with unmodified parents)
        sv = []
        by_id = {r["id"]: r for r in rows}
        for p in preds:
            if p["kind"] == "spelling_variant":
                v = variants[p["id"]]
                parent = by_id.get(v["parent_id"])
                sv.append({**p, "gold": v["label"], "parent_correct": parent is not None and parent["pred"] == v["label"]})
        if sv:
            R["spelling_variants"] = score(sv)
            par = [r for r in sv if r["parent_correct"]]
            R["spelling_variants"]["accuracy_when_parent_correct"] = round(float(np.mean([r["pred"] == r["gold"] for r in par])), 4) if par else None
            R["spelling_variants"]["parent_accuracy"] = round(float(np.mean([r["parent_correct"] for r in sv])), 4)
        # ---- tokens (synthetic code-mixed)
        tok_rows, cmi_err, mixed_agree = [], [], []
        for p in preds:
            if p["kind"] != "token_tags":
                continue
            e = cm[p["id"]]
            gold_l, pred_l = [], []
            for t, pr, cf, un in zip(e["tokens"], p["pred_raw"], p["conf"], p["uncertain"]):
                pv = C.to_v2(pr)
                if t["gold"] in C.V2_LABELS:
                    tok_rows.append({"gold": t["gold"], "pred": pv, "conf": cf, "uncertain": un})
                    gold_l.append(t["gold"]); pred_l.append(pv)
            g_cmi, p_cmi = _cmi(gold_l), _cmi(pred_l)
            cmi_err.append(abs(g_cmi - p_cmi))
            mixed_agree.append((g_cmi > 0) == (p_cmi > 0))
        if tok_rows:
            R["tokens_synthetic_codemix"] = score(tok_rows)
            R["tokens_synthetic_codemix"]["cmi_mean_abs_error"] = round(float(np.mean(cmi_err)), 2)
            R["tokens_synthetic_codemix"]["code_mixed_indicator_agreement"] = round(float(np.mean(mixed_agree)), 4)
        # ---- words (word model alone)
        wr = []
        for p in preds:
            if p["kind"] != "word":
                continue
            w = words[p["id"]]
            wr.append({**p, "gold_set": w["labels"], "gold": w["labels"][0], "ambiguous": w["ambiguous"],
                       "seen": w["seen_by_v1"], "ne": w["named_entity"], "sources": w["sources"], "len": w["length"],
                       "human": w["human_attested"]})
        if wr:
            single = [r for r in wr if not r["ambiguous"] and not r["ne"] and r["human"]]
            unseen = [r for r in single if not r["seen"]]
            R["words"] = {
                "single_label_human_attested": score(single, with_cal=True),
                "single_label_unseen_by_v1": score(unseen, with_cal=True),
                "unseen_by_v1_len_le3": score([r for r in unseen if r["len"] <= 3]),
                "unseen_by_v1_len_4to6": score([r for r in unseen if 4 <= r["len"] <= 6]),
                "unseen_by_v1_len_7plus": score([r for r in unseen if r["len"] >= 7]),
                "aksharantar_AK_Freq_common_words": score([r for r in single if "aksharantar-AK-Freq" in r["sources"]]),
                "ambiguous_strings_set_membership_accuracy": round(float(np.mean([r["pred"] in r["gold_set"] for r in wr if r["ambiguous"]])), 4)
                if any(r["ambiguous"] for r in wr) else None,
                "n_ambiguous_strings": sum(r["ambiguous"] for r in wr),
            }
        report[system] = R
    report["gold_set"] = {"status": "pending human annotation; no gold results exist yet"}
    (C.RESULTS / "baseline_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("wrote", C.RESULTS / "baseline_report.json")


def _group(rows, key):
    g = {}
    for r in rows:
        g.setdefault(key(r), []).append(r)
    return g


def _cmi(labels: list[str]) -> float:
    lang = [l for l in labels if l in C.V2_LABELS]
    if not lang:
        return 0.0
    return 100.0 * (1 - max(Counter(lang).values()) / len(lang))


def main() -> None:
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("predict"); p.add_argument("--system", choices=SYSTEMS, required=True)
    sp.add_parser("report")
    a = ap.parse_args()
    {"predict": cmd_predict, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    main()
