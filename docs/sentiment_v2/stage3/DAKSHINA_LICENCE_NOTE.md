# Dakshina v1.0: licence obligations and research-only rule (decision D8)

**Decision D8 (2026-12-02):** Dakshina stays research-only for sentiment. Its text is **not** added to any
production sentiment training data.

## Licence

| Item | Value |
|---|---|
| Dataset | Dakshina v1.0 (Roark et al., 2020, LREC), Google Research |
| Licence | Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0), as recorded in ECHO's dataset registry (`GET /api/nlp/datasets`) |
| Local copy | `datasets/raw/dakshina_v1.0_full/` (a junction to `E:\ECHO\datasets\raw\dakshina_v1.0_full`, gitignored) |

## What CC BY-SA 4.0 requires when the material is shared

1. **Attribution:** credit the creators, link the licence, and say whether changes were made.
2. **ShareAlike:** adapted material that is shared must be released under CC BY-SA 4.0 or a compatible licence.
3. **No additional restrictions:** no legal or technical measures that stop others doing what the licence allows.

**Model weights:** whether weights trained on CC BY-SA text are "adapted material" is legally unsettled. This
project takes the **conservative reading**: any artifact that contains or is derived from Dakshina text may carry
the ShareAlike obligation.

## Rules for the sentiment v2 work

| Use | Allowed? |
|---|---|
| Unlabelled behavioural probe (e.g. share of factual Wikipedia sentences predicted neutral) | Yes (research; results only, no text redistributed) |
| Weak-neutral training data in **research** experiments (plan E6) | Yes, research only; such models are never proposed for production |
| Dakshina text in any **production** sentiment model's training data | **No** (D8) |
| Redistributing Dakshina sentences in a sentiment dataset | No; datasets built here contain no Dakshina text (the leakage audit confirms 0 overlap) |

## Points for the owner (no action taken)

1. **Existing production modules already use Dakshina.** The ECHO LID models (v1 and v2) and the transliteration
   models were trained on Dakshina lexicons and sentences (see `datasets/processed/lid_v2/manifest.json` and the
   dataset registry). That predates this work and is outside the sentiment scope, but the same ShareAlike
   considerations may apply to those artifacts if they are ever distributed. Attribution is already shown on the
   Dataset Explorer page.
2. **Experiment E5 needs a decision.** E5 (romanized ↔ native augmentation) would generate training text with
   ECHO's transliteration models, which were trained on Dakshina. The generated text is not Dakshina text, but it
   comes from a Dakshina-derived model.
   - **Recommendation:** treat E5-augmented models as research-only under D8 unless the owner decides otherwise.
   - **Alternative:** a transliterator trained on non-ShareAlike data could produce production-eligible
     augmentation. That would need its own evaluation and a licence check. An example is Aksharantar, which the
     project docs list as "CC BY (manually collected), CC0 (mined)" (`docs/ECHO_NLP_LAB_2.0.md`); it is present in
     the main checkout.
