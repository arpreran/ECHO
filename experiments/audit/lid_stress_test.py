"""LID diagnostic stress test (audit, December 2026).

    python experiments/audit/lid_stress_test.py

A DIAGNOSTIC probe, not a gold test set: the inputs and their expected labels were written by the auditor
(the user's examples plus additional ones), not by annotators, and are not used for training or tuning.
Expected label for a code-mixed sentence = its Indic matrix language. 'ambiguous' items accept any Indic
label or an abstention. Runs the deployed systems exactly as the API does (LID v2.0 sentence decision with
the default v1.1 token tagger; v1.1 for comparison).
Output: experiments/results/audit/lid_stress_test.json
"""
from __future__ import annotations

import json
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from nlp_lab.service import NLPService, _v1_label_to_v2  # noqa: E402

CASES: list[tuple[str, str, str]] = [
    # (category, expected, text) ------------------------------------------------ user's examples
    ("romanized short sentence", "kn", "Naanu manege hoguttiddene."), ("romanized short sentence", "kn", "Naanu office ge hogbeku."),
    ("romanized short / informal", "kn", "Hegiddiya?"), ("romanized short / informal", "kn", "Yen madthidiya?"),
    ("romanized short sentence", "kn", "Ivattu college ide."),
    ("romanized short sentence", "ta", "Naan veetukku poren."), ("romanized short / informal", "ta", "Enna panra?"),
    ("romanized short / informal", "ta", "Saptiya?"), ("romanized short sentence", "ta", "Naan nalla irukken."),
    ("romanized short sentence", "ml", "Njan veettil pokunnu."), ("romanized short / informal", "ml", "Sughamano?"),
    ("romanized short sentence", "ml", "Enikku manassilayi."),
    ("romanized short sentence", "te", "Nenu intiki velthunnanu."), ("romanized short / informal", "te", "Ela unnav?"),
    ("romanized short sentence", "te", "Naku ardham ayyindi."),
    ("english", "en", "I am going home."), ("english", "en", "What are you doing?"), ("english", "en", "I have an examination tomorrow."),
    ("code-mixed", "kn", "Naanu office ge hogbeku but meeting ide."), ("code-mixed", "ta", "Naan college ku poren but today holiday."),
    ("code-mixed", "ml", "Njan office-il aanu but work illa."), ("code-mixed", "te", "Nenu college ki vellali but class ledu."),
    # ---------------------------------------------------------------- additional (auditor-written)
    ("romanized short sentence", "kn", "Ninna hesaru enu?"), ("romanized short sentence", "kn", "Nanage gottilla."),
    ("romanized short / informal", "kn", "Oota aaytha?"), ("romanized short / informal", "kn", "Swalpa adjust maadi."),
    ("romanized long", "kn", "Naanu ivattu beligge bega eddu office ge hogi kelasa mugisi sanje mane ge bande."),
    ("spelling variant", "kn", "hegidiyaaa"), ("spelling variant", "kn", "yenu madtha idiya"),
    ("romanized short sentence", "ta", "Unga peru enna?"), ("romanized short / informal", "ta", "Romba nandri."),
    ("romanized short / informal", "ta", "Enna aachu?"), ("romanized short sentence", "ta", "Naalaikku paakkalaam."),
    ("romanized long", "ta", "Naan inniki kaalaila seekiram ezhunthu office ku poitu saayangalam veetukku vanthen."),
    ("spelling variant", "ta", "enna panrey"), ("spelling variant", "ta", "saapteeya"),
    ("romanized short sentence", "ml", "Ente peru Arun aanu."), ("romanized short sentence", "ml", "Ningal evide aanu?"),
    ("romanized short / informal", "ml", "Enthu patti?"), ("romanized short sentence", "ml", "Kurachu kazhinju varam."),
    ("romanized long", "ml", "Njan innu raavile neerathe ezhunnettu officil poyi vaikunneram veetil thirichu vannu."),
    ("spelling variant", "ml", "sugamano"), ("spelling variant", "ml", "manasilaayi"),
    ("romanized short sentence", "te", "Meeru ela unnaru?"), ("romanized short sentence", "te", "Naa peru Ravi."),
    ("romanized short / informal", "te", "Emi chestunnav?"), ("romanized short sentence", "te", "Repu kaluddam."),
    ("romanized long", "te", "Nenu ivvala podduna tvaraga lechi office ki velli saayantram intiki vachanu."),
    ("spelling variant", "te", "ela unnavu ra"), ("spelling variant", "te", "ardham ayindi"),
    ("english", "en", "See you tomorrow at the station."), ("english short", "en", "thanks"), ("english short", "en", "ok bye"),
    ("english", "en", "The meeting was postponed because the manager is travelling."),
    ("native script", "kn", "ನಾನು ಮನೆಗೆ ಹೋಗುತ್ತಿದ್ದೇನೆ"), ("native script", "ta", "நான் வீட்டுக்கு போகிறேன்"),
    ("native script", "ml", "ഞാൻ വീട്ടിൽ പോകുന്നു"), ("native script", "te", "నేను ఇంటికి వెళ్తున్నాను"),
    ("mixed script", "kn", "ನಾನು office ಗೆ ಹೋಗಬೇಕು"), ("mixed script", "ta", "நான் college போறேன்"),
    ("mixed script", "ml", "ഞാൻ office-ൽ ആണ്"), ("mixed script", "te", "నేను college కి వెళ్ళాలి"),
    ("code-mixed", "kn", "Meeting cancel aaytu, so naanu mane ge hogtini."), ("code-mixed", "ta", "Exam ku padikkanum but mood illa."),
    ("code-mixed", "ml", "Bus miss aayi, ini late aakum."), ("code-mixed", "te", "Traffic chala undi, late avthundi."),
    ("code-mixed", "kn", "Movie thumba chennagide, must watch."), ("code-mixed", "ta", "Trailer semma mass, waiting for the movie."),
    ("ambiguous single word", "ambiguous", "nan"), ("ambiguous single word", "ambiguous", "illa"), ("ambiguous single word", "ambiguous", "amma"),
    ("ambiguous single word", "ambiguous", "ra"),
]

# Auditor-written token labels for the code-mixed items (diagnostic; NOT human gold). 'x' = not scored (punct).
TOKEN_REF = {
    "Naanu office ge hogbeku but meeting ide.": "kn en kn kn en en kn x",
    "Naan college ku poren but today holiday.": "ta en ta ta en en en x",
    "Njan office-il aanu but work illa.": "ml en x ml ml en en ml x",
    "Nenu college ki vellali but class ledu.": "te en te te en en te x",
    "Meeting cancel aaytu, so naanu mane ge hogtini.": "en en kn x en kn kn kn kn x",
    "Exam ku padikkanum but mood illa.": "en ta ta en en ta x",
    "Traffic chala undi, late avthundi.": "en te te x en te x",
}


def main() -> None:
    svc = NLPService()
    rows, t0 = [], time.time()
    for cat, exp, text in CASES:
        v2 = svc.language_identification(text, "v2")
        v1 = svc.language_identification(text, "v1")
        v1_lab = _v1_label_to_v2(v1["primary_language"])
        lab, forced, st = v2["label"], v2["forced_label"], v2["status"]
        if exp == "ambiguous":
            ok = lab in ("uncertain", "kn", "ta", "ml", "te", "other_indic")
        else:
            ok = lab == exp
        abst = st == "uncertain"
        if ok:
            cat_fail = None
        elif abst and forced == exp:
            cat_fail = "abstained (best guess correct)"
        elif abst:
            cat_fail = "abstained (best guess wrong)"
        elif lab == "en":
            cat_fail = "English over-prediction"
        elif lab == "other_indic":
            cat_fail = "other-Indic over-prediction"
        elif exp == "en":
            cat_fail = "English input labelled Indic"
        else:
            cat_fail = f"Dravidian confusion {exp}->{lab}"
        row = {"category": cat, "text": text, "expected": exp, "v2_label": lab, "v2_forced": forced, "v2_status": st,
               "v2_probability": v2["probability"], "v2_correct": ok, "failure": cat_fail,
               "v1_label": v1_lab, "v1_confidence": v1["confidence"],
               "v1_correct": (v1_lab in ("kn", "ta", "ml", "te", "other_indic")) if exp == "ambiguous" else v1_lab == exp,
               "tokens_v11": [(t["token"], t["label"]) for t in v2["tokens"]]}
        if text in TOKEN_REF:
            ref = TOKEN_REF[text].split()
            for tagger in ("v1.1", "v2.0"):
                toks = svc.language_identification(text, "v2", tagger)["tokens"]
                assert len(toks) == len(ref), (text, [t["token"] for t in toks])
                pairs = [(r, t["label"]) for r, t in zip(ref, toks) if r != "x"]
                row[f"token_agreement_{tagger}"] = round(sum(a == b for a, b in pairs) / len(pairs), 3)
                row[f"token_errors_{tagger}"] = [(t["token"], r, t["label"]) for r, t in zip(ref, toks) if r != "x" and r != t["label"]]
        rows.append(row)
    by_cat = {}
    for r in rows:
        c = by_cat.setdefault(r["category"], {"n": 0, "v2_correct": 0, "v2_abstained": 0, "v1_correct": 0})
        c["n"] += 1; c["v2_correct"] += r["v2_correct"]; c["v1_correct"] += r["v1_correct"]; c["v2_abstained"] += r["v2_status"] == "uncertain"
    by_lang = {}
    for r in rows:
        c = by_lang.setdefault(r["expected"], {"n": 0, "v2_correct": 0, "v1_correct": 0})
        c["n"] += 1; c["v2_correct"] += r["v2_correct"]; c["v1_correct"] += r["v1_correct"]
    tok = {t: round(sum(r[f"token_agreement_{t}"] for r in rows if f"token_agreement_{t}" in r) / len(TOKEN_REF), 3) for t in ("v1.1", "v2.0")}
    out = {"note": __doc__.strip().splitlines()[3:7], "n": len(rows),
           "v2_correct": sum(r["v2_correct"] for r in rows), "v1_correct": sum(r["v1_correct"] for r in rows),
           "v2_abstained": sum(r["v2_status"] == "uncertain" for r in rows),
           "failures": dict(Counter(r["failure"] for r in rows if r["failure"])),
           "by_category": by_cat, "by_expected_language": by_lang,
           "token_agreement_mean_over_7_codemixed": tok, "rows": rows, "seconds": round(time.time() - t0, 1)}
    p = ROOT / "experiments" / "results" / "audit"
    p.mkdir(parents=True, exist_ok=True)
    (p / "lid_stress_test.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"n={out['n']} v2 correct={out['v2_correct']} (abstained {out['v2_abstained']}) v1.1 correct={out['v1_correct']}")
    print("failures:", out["failures"])
    for k, v in by_cat.items():
        print(f"  {k:30s} n={v['n']:2d} v2={v['v2_correct']} abst={v['v2_abstained']} v1.1={v['v1_correct']}")
    print("by language:", by_lang)
    print("token agreement (diagnostic):", tok)
    for r in rows:
        if not r["v2_correct"]:
            print(f"  FAIL [{r['category']}] {r['text']!r} exp={r['expected']} v2={r['v2_label']}/{r['v2_forced']} p={r['v2_probability']} v1.1={r['v1_label']} :: {r['failure']}")


if __name__ == "__main__":
    main()
