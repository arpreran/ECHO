# 5. Tamil and Malayalam evaluation strategy

## 5.1 Evaluation layers

| Layer | Data | Classes | Purpose | Claim it supports |
|---|---|---|---|---|
| L1 primary, in-domain | DCM test (ta 3,619, ml 1,555 cleaned 3-class; plus 510 ta and 131 ml Mixed_feelings rows for 4-class) | 3-class; 4-class separately | Like-for-like comparison with the production baseline | "Better on YouTube-comment sentiment" |
| L1b | DCM test after the stricter v2 cleaning (report 4.2) | same | Robustness to residual duplicates | same |
| L2 supplementary, out-of-domain | IndicSentiment ta / ml validation + test (product reviews, native script, translated) | **binary** (pos / neg) | Domain and register transfer | "Polarity transfers to formal native-script reviews" **only**. Never a 3- or 4-class claim |
| L3 behavioural probes | Unlabelled native-script text (e.g. Dakshina ta / ml Wikipedia test sentences, if approved) | – | Prediction-distribution shift on factual text (share of neutral, confidence) | None about accuracy |
| L4 independent, human-reviewed (**required for full claims**) | New ta and ml challenge sets, same 15 categories as the kn candidate | 4-class | Neutral factual, formal, negation, contrast, mixed, questions, romanized | "Reliable on neutral factual, negation, contrast and mixed for ta / ml" |

## 5.2 IndicSentiment protocol (L2)

- **Download:** ta and ml validation + test from the same source as the kn files (CC0), into
  `datasets/downloads/indicsentiment_{ta,ml}/`, hashed into the manifest, and run through the leakage audit first.
- **Use:** evaluation only. It is not used to tune anything, and the test split is used once per final model.
- **Scoring:** because there is no neutral or mixed class, report two scores:
  - (a) **polar accuracy / macro-F1** on the 2-class decision `argmax(P(pos), P(neg))`;
  - (b) the **share of reviews predicted neutral, mixed or abstained**. This is not accuracy, and is reported only
    as a description.
- **Rows with no label:** dropped and counted.
- **Recorded differences from DCM:**

| | DCM | IndicSentiment |
|---|---|---|
| Domain | movie-trailer comments | product reviews |
| Origin | native user text | translated from English |
| Script | mostly romanized | native script |
| Register | informal | formal |
| Classes | 3 + mixed | 2 |
| Labels | 67% positive in ta | about 50/50 |

- **Interpretation:** a drop on IndicSentiment says something about domain transfer, not about in-domain
  quality. The ta, ml and kn results are parallel translations of the same items, so they are not three
  independent confirmations.

## 5.3 Are human-reviewed ta / ml sets required?

**Yes, for any claim beyond in-domain 3-class sentiment and binary out-of-domain polarity.** Without them, v2 for
ta and ml can claim only:
- better or equal DCM-test macro-F1, per-class F1 and calibration;
- 4-class results on DCM (Mixed_feelings as annotated by DCM);
- binary polarity transfer on IndicSentiment.

It cannot claim correct handling of neutral factual statements, formal text, negation, contrast or questions in
Tamil or Malayalam. Those are exactly the failure types found in Kannada.

**Proposed specification (needs approval and native-speaker reviewers):**
- **Size:** about 360 sentences per language: the same 15 categories and the same guidelines (writer-expressed
  sentiment; factual event polarity = neutral; mixed requires both evaluations).
- **Annotation:** at least 1 native-speaker reviewer (2 recommended, for a real inter-annotator κ).
- **Script mix:**
  - ta: at least 25% romanized, because 80% of DCM ta is romanized;
  - ml: at least 25% romanized and 10% mixed script.
- **Drafting:** Claude can draft and gloss sentences as for kn. Drafts are clearly marked AI-generated, and every
  label is human-verified with the same review tool, adapted with a language parameter.
- **Leakage:** the leakage audit against DCM and IndicSentiment runs before any use.
- **Use:** test-only.

**Recommended order:** finish kn v2 first (data exists). Run ta/ml v2 experiments with L1 and L2 in parallel.
Hold any ta/ml production proposal that changes neutral or 4-class behaviour until the L4 sets exist.
