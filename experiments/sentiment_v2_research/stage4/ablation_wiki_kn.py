"""Kannada ablation (research-only, decision D8): add Dakshina Wikipedia sentences as weak NEUTRAL training data.

    E:\\ECHO\\.venv\\Scripts\\python experiments\\sentiment_v2_research\\stage4\\ablation_wiki_kn.py

Why an ablation and not the deployed model: no clean selection data measures factual / formal Kannada (the dev set
is still unverified, DCM dev has ~no native neutral), so the choice cannot be made on dev; the candidate must not
choose it. The configuration and C of each classifier are copied unchanged from the dev-selected v2 model
(results/kn.json); only the training data changes. Weak labels: Dakshina kn dev split, native and human romanization
(sentences >= 4 words, sampled with seed 42). Dakshina is CC BY-SA 4.0: research-only.
Writes results/kn_wiki_ablation.json; saves models/sentiment_v2/experimental/kn_<kind>_wiki.joblib (not served by default).
"""
from __future__ import annotations

import json, sys
from pathlib import Path

sys.argv = [sys.argv[0], "kn"]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import train_v2 as T  # noqa: E402  (helpers; LANG = kn)

import joblib  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

DAK = T.ROOT / "datasets" / "raw" / "dakshina_v1.0_full" / "dakshina_dataset_v1.0" / "kn" / "romanized"
N_SENT = 600


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    base = json.loads((HERE / "results" / "kn.json").read_text(encoding="utf-8"))
    lid = T.LIDSystem.load()
    raw = T.load_all()
    df = T.clean_v2(raw, "kn")
    sp = {s: df[df.split == s].reset_index(drop=True) for s in ("train", "dev", "test")}
    nat = [l.strip() for l in open(DAK / "kn.romanized.rejoined.dev.native.txt", encoding="utf-8")]
    rom = [l.strip() for l in open(DAK / "kn.romanized.rejoined.dev.roman.txt", encoding="utf-8")]
    idx = [i for i, l in enumerate(nat) if len(l.split()) >= 4]
    pick = np.random.default_rng(T.SEED).choice(idx, size=N_SENT, replace=False)
    wiki = [nat[i] for i in pick] + [rom[i] for i in pick]
    V = {s: T.prepare_v2(d.text.tolist(), lid, "kn") for s, d in sp.items()}
    Vw = T.prepare_v2(wiki, lid, "kn")
    trom = sp["train"][sp["train"].text_type == "romanized"]
    aug_txt = T.augment(trom.text.tolist(), lid, "kn")
    aug = pd.DataFrame({"text": aug_txt, "label": trom.label.values})
    aug = aug[aug.text.map(T.strong_key) != trom.text.map(T.strong_key).values].reset_index(drop=True)
    Va = T.prepare_v2(aug.text.tolist(), lid, "kn")
    import csv, io
    cand = list(csv.DictReader(io.StringIO(T.CAND.read_bytes().decode("utf-8-sig"), newline="")))
    VC = T.prepare_v2([r["text"] for r in cand], lid, "kn")
    g = np.array([r["adjudicated_label"] for r in cand]); cats = np.array([r["category"] for r in cand])
    three = g != "mixed"
    fn_mask = (g == "neutral") & np.isin(cats, ["neutral_factual_everyday", "neutral_formal", "factual_event_polarity"])
    isrows = [json.loads(l) for l in open(T.ROOT / "datasets" / "downloads" / "indicsentiment_kn" / "kn_test.jsonl", encoding="utf-8") if l.strip()]
    isrows = [r for r in isrows if r["LABEL"] in ("Positive", "Negative")]
    yi = np.array([r["LABEL"].lower() for r in isrows]); Vi = T.prepare_v2([r["INDIC REVIEW"] for r in isrows], lid, "kn")
    out = {"status": "ABLATION, research-only (Dakshina CC BY-SA 4.0, decision D8); not selected, not served by default",
           "weak_neutral_sentences": len(wiki), "models": {}}
    for kind, ev in base["models"].items():
        sel = ev["selected"]
        Xin = pd.concat([V["train"]] + ([Va] if sel["aug"] else []) + [Vw], ignore_index=True)
        yin = np.concatenate([sp["train"].label.values] + ([aug.label.values] if sel["aug"] else []) + [np.array(["neutral"] * len(wiki))])
        ft = T.make_features_v2(sel["config"], sel["cues"])
        clf = T.make_classifier(kind, sel["C"]).fit(ft.fit_transform(Xin), yin)
        m = T.SentimentModelV2(ft, clf, sel["config"], sel["cues"], kind, "kn", meta={})
        sdev = m.scores(ft.transform(V["dev"])); ydv = sp["dev"].label.values
        m.temperature = T.fit_temperature(sdev, np.array([m.classes.index(y) for y in ydv]))
        pdv = m.proba(sdev); prdv = np.array(m.classes)[pdv.argmax(1)]
        m.tau = T.choose_tau(pdv.max(1), prdv == ydv, T.TARGET_RISK, T.MIN_COVERAGE)["tau"]
        pc, ppc, _ = m.predict_views(VC)
        pte, _, _ = m.predict_views(V["test"])
        s2 = m.scores(ft.transform(Vi))
        pol = np.where(s2[:, m.classes.index("positive")] >= s2[:, m.classes.index("negative")], "positive", "negative")
        base_c = ev["kn_candidate"]
        res = {"config": sel, "dev_macro_f1_4": T.r4(T.mf1(ydv, prdv, T.CLASSES4)), "base_dev_macro_f1_4": sel["dev_macro_f1_4"],
               "dcm_test_4class_macro_f1": T.r4(T.mf1(sp["test"].label.values, pte, T.CLASSES4)), "base_dcm_test_4class_macro_f1": ev["test_4class"]["macro_f1"],
               "candidate_strict_3class_macro_f1": T.r4(T.mf1(g[three], pc[three], T.CLASSES)), "base_candidate_strict_3class_macro_f1": base_c["strict_3class"]["macro_f1"],
               "candidate_strict_ci95": T.boot_ci(g[three], pc[three], T.CLASSES),
               "candidate_4class_macro_f1": T.r4(T.mf1(g, pc, T.CLASSES4)), "base_candidate_4class_macro_f1": base_c["four_class"]["macro_f1"],
               "factual_neutral_false_polarity": T.r4(np.isin(pc[fn_mask], ["positive", "negative"]).mean()),
               "base_factual_neutral_false_polarity": base_c["factual_neutral_false_polarity"]["v2"],
               "per_category_strict_acc": {c: T.r4((pc[cats == c] == g[cats == c]).mean()) for c in sorted(set(cats))},
               "indicsentiment_test_polar_macro_f1": T.r4(T.mf1(yi, pol, ["negative", "positive"])),
               "base_indicsentiment_test_polar_macro_f1": ev["indicsentiment"]["test"]["v2_polar_macro_f1"]}
        out["models"][kind] = res
        d = T.MODELS_DIR / "sentiment_v2" / "experimental"; d.mkdir(parents=True, exist_ok=True)
        m.meta = {"model_version": f"sentiment-kn-{kind}-2.0.0-research+wiki-ablation", "licence_note": "research-only (Dakshina CC BY-SA 4.0, D8)"}
        joblib.dump(m, d / f"kn_{kind}_wiki.joblib", compress=3)
        print(kind, json.dumps({k: v for k, v in res.items() if k not in ("per_category_strict_acc", "config")}), flush=True)
        print("   cats", res["per_category_strict_acc"], flush=True)
    (HERE / "results" / "kn_wiki_ablation.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
