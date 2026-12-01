import { Panel } from '../components/ui'
import { PageHeader } from './LabLayout'

const V2_STEPS = [
  ['Data (LID v2)', 'experiments/lid_v2/build_datasets.py builds sentence and word data from Dakshina v1.0, Aksharantar, DravidianCodeMix and Tatoeba with provenance per row. Upstream splits are kept; a text whose normalised key (NFC, case-folded, letters and digits only) occurs in train is removed from validation and test, and validation keys are removed from test. A key labelled with two languages is dropped everywhere. Rows whose label describes the comment thread rather than the text (all words English, capitalised Wikipedia titles) are flagged and excluded from training and from the "clean" test slices. Checksums of every input are in datasets/processed/lid_v2/manifest.json.'],
  ['Label space', 'en, kn, ta, ml, te and other_indic. Script is reported separately from language. "Uncertain", "insufficient evidence" and "unsupported script" are decisions, never gold classes.'],
  ['Short-text strategy', 'The sentence model is trained on (1) clean training sentences, (2) AUGMENTED 1–3-word windows cut from those sentences, each traceable to its parent (windows of Indic sentences made only of English-lexicon words are dropped), and (3) human-attested lexicon words. Inputs of three words or fewer get their own abstention threshold. The ablation on Model Benchmarking shows what each part contributes on validation data.'],
  ['Model selection', 'Feature sets: word-bounded character 2–5 and 2–6-grams, word 1–2-grams, and their fusion (concatenated TF-IDF blocks). Classifiers: Logistic Regression, Linear SVM, Complement Naive Bayes. The configuration with the best mean of validation macro-F1 on sentences and on short windows is selected, then its hyperparameter is swept on validation data. The test split is used once, after every choice is fixed.'],
  ['Calibration and abstention', 'Classifier scores are turned into probabilities by temperature scaling fitted on validation data (minimum negative log-likelihood). The abstention threshold is the smallest probability for which the error rate among accepted validation inputs is at most 5%, chosen separately for short (≤ 3 words) and longer inputs. Calibration is reported as expected calibration error over 10 equal-width bins.'],
  ['Token-level tagging', 'Native-script tokens: script rule. Latin words: calibrated word-model distribution multiplied by a sentence prior, (1 − λ)·p_sentence + λ/6, renormalised. λ is chosen on a synthetic code-mixed validation set. The result is a heuristic token confidence, labelled as such.'],
  ['Transliteration', 'For each language, a channel P(Latin chunk | native code point) is learned by forward–backward EM over Dakshina training pairs, with phonological constraints (a consonant may absorb only its inherent "a"; vowel signs emit only vowels; virama emits nothing or a final vowel). Decoding is a beam search scored by channel log-probability plus a Witten–Bell character 5-gram LM over training native words. The LM weight is chosen on the dev lexicon; metrics are on the test lexicon (unseen native words).'],
  ['Metrics', 'Accuracy; per-class precision, recall and F1; macro-F1 averaged over the gold classes PRESENT in the evaluated slice (fixing the v1 bug that averaged over all 13 classes); weighted F1; confusion matrices; 95% percentile bootstrap CIs; ECE; latency. All reports are generated from prediction files.'],
]

const STEPS = [
  ['Script identification', 'Each character is mapped to a Unicode block (Kannada U+0C80–0CFF, Tamil U+0B80–0BFF, Malayalam U+0D00–0D7F, Telugu U+0C00–0C7F, Devanagari U+0900–097F, Bengali U+0980–09FF, Gurmukhi U+0A00–0A7F, Gujarati U+0A80–0AFF, Sinhala U+0D80–0DFF, Arabic U+0600–06FF, Latin). A text is native, romanized, mixed-script or other. Native-script words get their language directly from the script; Devanagari is reported as Hindi or Marathi and Arabic script as Urdu or Sindhi, because the script alone cannot separate them.'],
  ['Sentence-level Romanized LID', 'Latin-script words of a text → character 1–4-gram TF-IDF (word-bounded, sublinear tf) → multinomial Logistic Regression over English and Romanized Kannada, Tamil, Malayalam, Telugu, Hindi, Marathi, Gujarati, Punjabi, Bengali, Urdu, Sindhi and Sinhala. Training: Dakshina romanized sentences (dev split), DravidianCodeMix Latin-script comments (train split, “not-<language>” rows excluded), Tatoeba English. Groups were capped at 8,000 sentences; C was chosen on a 10% validation slice.'],
  ['Word-level LID', 'Character 1–5-gram TF-IDF + Logistic Regression trained on Dakshina’s attested romanization lexicons (Kannada, Tamil, Malayalam, Hindi), words from Dakshina’s human-romanized sentences (the other eight languages) and English vocabulary from Tatoeba (words seen ≥ 3 times, hash-split). At inference, a word the model is sure about keeps its language and counts as evidence; every other word picks, among the languages evidenced elsewhere in the sentence, the one its letters favour, so a shared word like “nan” follows its sentence. Confidence below 0.6 is flagged as uncertain.'],
  ['Code-mixing statistics', 'Over language-tagged tokens (numbers, emoji, punctuation and URLs are language-independent): CMI = 100·(1 − max_lang / (n − u)); M-index = (1 − Σp²)/((k − 1)Σp²); I-index = switch points/(n − 1). Script variants of one language count as one language.'],
  ['Normalisation', 'Basic: NFC, lowercase, URLs/mentions/numbers replaced with placeholders, character elongation inside words reduced to two. Language-aware: words tagged as Romanized Indic also get a spelling-variant key (collapse repeated letters; ph→f, w→v, q→k, ck→k, z→j); joiners are removed from native-script words.'],
  ['Sentiment features', 'Word uni+bigram TF-IDF (min_df 2) and/or character 2–5-gram TF-IDF (word-bounded, ≤300k features), on basic or language-aware text, optionally plus LID-derived features (share of English, Romanized and native-script tokens, CMI, I-index, log switch points, script type, code-mixed flag).'],
  ['Classifiers', 'Logistic Regression (lbfgs, class_weight=balanced) and Linear SVM (LinearSVC, class_weight=balanced). C was selected by dev macro-F1 from {0.3, 1, 3, 10} (LR) or {0.03, 0.1, 0.3, 1} (SVM). One model per language, plus a pooled model for the routing experiment.'],
  ['Evaluation', 'Official DravidianCodeMix train/dev/test splits after removing excluded labels, conflicting and exact duplicates, and test/dev items whose normalised text appears in train (or test items appearing in dev). Metrics: accuracy, macro precision/recall/F1, weighted F1, confusion matrices, per script type and per LID-estimated code-mixing status. Paired bootstrap (1,000 resamples) for differences. Seed 42 everywhere.'],
  ['Explainability', 'For a linear model, score_k(x) = Σ_j x_j·w_kj + b_k exactly. Feature contributions x_j·w_kj are reported for the predicted class; character n-gram contributions are shared among the tokens containing them, so token scores plus non-token features plus bias reproduce the model score (checked by an automated test).'],
]

const LIMITS = [
  'NLP Lab 2.0: no human-annotated gold set exists yet. Annotation guidelines, sampling plan and tooling are in datasets/gold/lid_v2; until it is complete, token-level code-mixing accuracy is known only on synthetic data.',
  'NLP Lab 2.0: Telugu data is formal Dakshina text only; there is no informal romanized Telugu in training or test.',
  'NLP Lab 2.0: validation and test data come from the same corpora, so the reported numbers are in-domain; chat messages may differ.',
  'NLP Lab 2.0: NER, POS tagging and emotion detection are PLANNED, not implemented: no labelled data or validated model for these languages is available in the project.',
  '(v1 historical) Sentiment data are YouTube movie-trailer comments; performance on other domains (including companion chat) is not measured.',
  'The 3-class task drops Mixed_feelings and maps unknown_state to neutral. That is a modelling choice, not the original annotation scheme.',
  'Kannada has only 561 test comments after cleaning, so its confidence intervals are wide. Native-script Kannada is particularly scarce.',
  'Word-level LID is evaluated on dictionary words out of context; no gold word-level annotation of code-mixed sentences was available. Code-mixing statistics therefore inherit word-LID errors (~72% accuracy on held-out words).',
  'Sentence LID accuracy falls to 72.8% for 1–3-word inputs. The app adds the word model for such inputs (weight chosen on validation data), which raises held-out short-input accuracy to 74.2%. Informal Kannada such as “Yeno hengidiyaa” is still misclassified because those forms are missing from the training data.',
  'Dataset-language labels for DravidianCodeMix comments are inherited from the file they came from; some comments are mostly English.',
  'Many configurations were compared without multiple-comparison correction.',
]

export function Methodology() {
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Methodology" title="How the NLP Lab works">
        Only Python, scikit-learn, NumPy, SciPy, pandas, Unicode processing and regular expressions are used. No generative AI, external AI API, LLM, or
        pretrained transformer (MuRIL, XLM-R, IndicBERT, …) is involved in any prediction, experiment or metric. The off-the-shelf langid.py baseline is a
        Naive Bayes classifier.
      </PageHeader>
      <Panel title="NLP Lab 2.0 pipeline" eyebrow="LID v2.0, code-mixing, transliteration">
        <ol className="space-y-4">
          {V2_STEPS.map(([t, d], i) => (
            <li key={t} className="grid grid-cols-[32px_1fr] gap-3">
              <span className="grid size-7 place-items-center rounded-lg bg-cyan-glow/15 font-mono text-xs text-cyan-300">{i + 1}</span>
              <div><h3 className="text-sm font-semibold text-white">{t}</h3><p className="mt-1 text-sm leading-relaxed text-mist">{d}</p></div>
            </li>
          ))}
        </ol>
      </Panel>
      <Panel title="Version 1.1 pipeline (retained: v1 API, Companion tagging, sentiment features)">
        <ol className="space-y-4">
          {STEPS.map(([t, d], i) => (
            <li key={t} className="grid grid-cols-[32px_1fr] gap-3">
              <span className="grid size-7 place-items-center rounded-lg bg-violet-glow/15 font-mono text-xs text-violet-300">{i + 1}</span>
              <div><h3 className="text-sm font-semibold text-white">{t}</h3><p className="mt-1 text-sm leading-relaxed text-mist">{d}</p></div>
            </li>
          ))}
        </ol>
      </Panel>
      <div className="grid gap-6 lg:grid-cols-2">
        <Panel title="Reproduce">
          <pre className="overflow-x-auto rounded-xl bg-ink-900 p-4 font-mono text-xs text-fog">{`.venv\\Scripts\\python experiments\\train_lid.py
.venv\\Scripts\\python experiments\\run_sentiment.py`}</pre>
          <p className="mt-3 text-xs text-mist">Outputs: models/lid/*.joblib, models/sentiment/*.joblib, experiments/results/lid_results.json, sentiment_results.json, dataset_audit.json.</p>
        </Panel>
        <Panel title="Known limitations">
          <ul className="list-disc space-y-1.5 pl-5 text-sm text-mist">{LIMITS.map((l) => <li key={l}>{l}</li>)}</ul>
        </Panel>
      </div>
    </div>
  )
}
