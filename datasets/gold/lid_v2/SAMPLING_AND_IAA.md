# ECHO LID v2 Gold Set — Sampling Methodology and Inter-Annotator Agreement

Version 0.1 · 2026-11-30 · Tooling: `experiments/lid_v2/gold_tools.py`

## 1. Purpose and size

1,250 items: 250 for each of the five primary languages (en, kn, ta, ml, te). The language a stratum is
sampled *for* (`target_language`) is a sampling device only; the gold label is whatever the annotators
decide. An item sampled for Kannada that turns out to be English is kept, labelled `en`.

## 2. Sampling frame (where candidates come from)

Only data that **no ECHO model has trained on** may enter the pool:

| Source | Split used | Licence | Used for |
|---|---|---|---|
| DravidianCodeMix-2020 sentiment (kn, ta, ml) | test only (after leakage removal in `build_datasets.py`) | CC BY 4.0 | informal romanized, native, mixed-script, code-mixed |
| DravidianCodeMix rows labelled `not-<lang>` | test only | CC BY 4.0 | informal English candidates (weak label only) |
| Dakshina v1.0 romanized sentences | test only | CC BY-SA 4.0 | formal romanized and native-script items, all four Dravidian languages |
| Tatoeba English | v2 test subsets only | CC BY 2.0 FR | English conversational items |
| Dakshina lexicons + Aksharantar AK-Freq | test only | CC BY-SA 4.0 / CC BY | ambiguous short words (strings attested as words in 2+ languages) |
| Elicitation (Section 4) | new | CC BY 4.0 (contributor consent) | strata with no suitable public text, above all informal Telugu |

The gold items' normalised keys are written to `blocklist_keys.txt` when the set is frozen;
`build_datasets.py` removes those keys from train and validation. Gold items are therefore never trained on.

## 3. Strata and quotas

Per Dravidian language (kn, ta, ml, te), 250 items:

| Stratum | Quota | kn / ta / ml source | te source |
|---|---:|---|---|
| `short_romanized` (1–3 words) | 55 | 40 DCM test + 15 elicited | 55 elicited |
| `romanized_conversational` (4–15 words) | 40 | 30 DCM test + 10 elicited | 40 elicited |
| `formal_romanized` (Dakshina) | 15 | Dakshina test | Dakshina test |
| `native_script` | 30 | 15 DCM test + 15 Dakshina test | 30 Dakshina test |
| `mixed_script` (native + Latin) | 10 | DCM test | 10 elicited |
| `code_mixed_en` (token-level focus) | 50 | 40 DCM test + 10 elicited | 50 elicited |
| `spelling_variation` | 25 | elicited | elicited |
| `ambiguous_short_word` | 25 | attested word lists | attested word lists |

English, 250 items:

| Stratum | Quota | Source |
|---|---:|---|
| `short_romanized` (1–3 words) | 80 | 60 Tatoeba short test + 20 DCM `not-<lang>` |
| `romanized_conversational` (4–15 words) | 60 | Tatoeba test |
| `informal_social` | 50 | DCM `not-<lang>` test rows |
| `english_with_entities` | 35 | DCM `not-<lang>` / elicited |
| `ambiguous_short_word` | 25 | strings attested both as English and as Dravidian words |

Sampling within a stratum is uniform random with seed 42, from a candidate list of **2× the quota**
(so that items annotators reject can be replaced in order, without re-sampling). The tool records the
size of every sampling frame in `candidates_manifest.json`.

Selection rules used to *find* candidates (they decide which stratum an item is offered for, never its
label):
* word count = tokens containing a letter (ECHO tokenizer);
* `code_mixed_en` candidates contain at least one word from the English reference lexicon and at least
  one word that is not in it;
* `ambiguous_short_word` candidates are romanized strings of 2–6 letters that are attested words in at
  least two of {en, kn, ta, ml, te} in the human-attested test word lists.

## 4. Elicitation protocol

Slots have an English scenario prompt (e.g. "Ask a friend whether they have eaten.") and a target
language. A writer fluent in that language types the message as they would really send it. Each writer
gets a balanced mix of scenarios; at most 30% of a stratum's items may come from one writer. For
`spelling_variation`, the writer gives the same message in the way they would normally type it **and**
one other way they have seen people type it (each becomes a separate item, linked by `variant_group`;
both items stay in the same split). Writers never annotate their own items.

## 5. Inter-annotator agreement (IAA)

1. **Pilot** — 50 items (10 per language, all strata). Two annotators each. Compute agreement (below).
   If sentence-level κ < 0.80 or token-level κ < 0.75, revise the guidelines and re-annotate the pilot.
2. **Main round** — remaining items, two independent annotators each.
3. **Statistics** (`gold_tools.py iaa`):
   * Cohen's κ for `sentence_label`, for `dominant_language` (on items both called `mixed`), and for
     token labels (pooled over aligned tokens), overall and per target language;
   * raw percentage agreement and the confusion table between annotators;
   * the share of items either annotator labelled `ambiguous`.
4. **Acceptance thresholds** — sentence κ ≥ 0.80, token κ ≥ 0.75 per language. A language below threshold
   is re-annotated after guideline clarification; the report keeps both rounds.
5. **Adjudication** — any disagreement or confidence-1 label goes to a third person who sees both
   annotations (not the weak label) and records a decision and reason.
6. **Promotion** — `status = gold` only for items where both annotators agree on all labels, or that were
   adjudicated. Elicited items additionally need two annotators other than the writer.
7. **Freezing** — `gold_tools.py promote` writes `gold_v<k>.jsonl`, its SHA-256, the IAA report, and
   `blocklist_keys.txt`. A frozen version is never edited; corrections go into a new version.

## 6. What the gold set can and cannot show

* It measures ECHO on short, informal, code-mixed text — what users type — which the automatic test
  sets (Wikipedia sentences, film comments) do not.
* 250 items per language gives a 95% confidence half-width of about ±6 percentage points on accuracy
  at 50–80% accuracy, and wider for individual strata (25–55 items). Strata-level numbers are indicative.
* `ambiguous` items are scored separately: a system is right if it abstains (`uncertain`) or outputs one
  of the annotated candidate languages.
