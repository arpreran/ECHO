// Typed client for the ECHO backend. All requests go through the Vite proxy (/api).

export class ApiError extends Error {
  status: number
  retryable: boolean
  constructor(message: string, status: number, retryable = true) {
    super(message)
    this.status = status
    this.retryable = retryable
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(path, {
      ...init,
      headers: init?.body && !(init.body instanceof FormData) ? { 'Content-Type': 'application/json', ...init?.headers } : init?.headers,
    })
  } catch {
    throw new ApiError('Cannot reach the ECHO backend. Is it running on port 8000?', 0)
  }
  if (res.status === 204) return undefined as T
  const ct = res.headers.get('content-type') || ''
  const body = ct.includes('application/json') ? await res.json() : await res.text()
  if (!res.ok) {
    const d = (body as { detail?: unknown })?.detail
    let msg = typeof body === 'string' ? body : `Request failed (${res.status})`
    let retryable = res.status >= 500 || res.status === 429
    if (typeof d === 'string') msg = d
    else if (d && typeof d === 'object' && 'message' in d) {
      msg = String((d as { message: string }).message)
      retryable = Boolean((d as { retryable?: boolean }).retryable)
    } else if (Array.isArray(d)) msg = d.map((x: { msg?: string }) => x.msg).join('; ')
    throw new ApiError(msg, res.status, retryable)
  }
  return body as T
}

const post = <T>(path: string, data: unknown) => request<T>(path, { method: 'POST', body: JSON.stringify(data) })

// Model metadata, registries and experiment reports change only when experiments are re-run, so they are
// fetched once per session (concurrent callers share one request). Failed requests are not cached.
const cache = new Map<string, Promise<unknown>>()
function cached<T>(path: string): Promise<T> {
  let p = cache.get(path) as Promise<T> | undefined
  if (!p) {
    p = request<T>(path)
    cache.set(path, p)
    p.catch(() => cache.delete(path))
  }
  return p
}
export function clearApiCache() { cache.clear() }

// ------------------------------------------------------------------ types
export interface Health {
  status: string
  version: string
  started_at: string
  nlp_lab: { lid_ready: boolean; lid_v2_ready: boolean; sentiment_models: string[]; transliteration_languages: string[]; errors: string[]; short_text_fusion_alpha: number | null }
}

// NLP Lab
export interface TokenTag {
  token: string
  script: string
  lang: string
  confidence: number | null
  uncertain: boolean
  probabilities: Record<string, number> | null
}

export interface LIDResult {
  script_profile: { distribution: Record<string, number>; dominant_script: string | null; text_type: string; letter_count: number; emoji_count: number }
  primary_language: string
  primary_language_name: string
  confidence: number | null
  decision_source: string
  sentence_probabilities: Record<string, number> | null
  uncertain: boolean
  unsupported: boolean
  tokens: TokenTag[]
  word_language_counts: Record<string, number>
}

export interface CodeMixResult {
  tokens: TokenTag[]
  stats: {
    tokens: number; language_tokens: number; language_independent_tokens: number
    language_distribution: Record<string, number>; languages: string[]; is_code_mixed: boolean
    cmi: number; m_index: number; i_index: number; switch_points: number; spans: { lang: string; length: number }[]
  }
  script_mixing: Record<string, number>
  normalized: { basic: string; language_aware: string }
  normalization_rules: string[]
  uncertain_tokens: number
  language_names: Record<string, string>
}

export interface Explanation {
  target_class: string
  score: number
  bias: number
  non_token_contribution: number
  tokens: { token: string; normalized: string; lang: string; contribution: number }[]
  top_features: { feature: string; block: string; contribution: number }[]
  method: string
}

export interface SentimentPrediction {
  supported: boolean
  message?: string
  routing: { language: string | null; source: string; lid: { primary_language: string; primary_language_name: string; confidence: number | null; uncertain: boolean } | null }
  label?: 'positive' | 'negative' | 'neutral'
  model?: string
  model_kind?: string
  feature_config?: string
  feature_config_description?: string
  trained_on?: string
  language_name?: string
  decision_scores?: Record<string, number>
  probabilities?: Record<string, number> | null
  confidence?: number | null
  confidence_type?: string
  margin?: number
  test_macro_f1?: number
  test_accuracy?: number
  explanation?: Explanation
}

export interface Metrics {
  n: number; accuracy: number; macro_precision: number; macro_recall: number; macro_f1: number; weighted_f1?: number
  per_class: Record<string, { precision: number; recall: number; f1: number; support: number }>
  confusion_matrix: number[][]
}

export interface ModelInfo {
  id: string; language: string; language_name: string; model: string; model_kind: string
  feature_config: string; feature_config_description: string; C: number; train_size: number
  dev_macro_f1: number; test_metrics: Metrics; n_features: number
}

export type SentimentLang = 'auto' | 'kn' | 'ta' | 'ml'
export type ModelKind = 'logreg' | 'linear_svm'

// ------------------------------------------------------------- endpoints
export const api = {
  health: () => request<Health>('/api/health'),
  nlp: {
    status: () => request<{ lid_ready: boolean; sentiment_models: string[]; errors: string[] }>('/api/nlp/status'),
    lid: (text: string) => post<LIDResult>('/api/nlp/language-identification', { text }),
    codeMixing: (text: string) => post<CodeMixResult>('/api/nlp/code-mixing', { text }),
    sentiment: (text: string, model: ModelKind, language: SentimentLang) => post<SentimentPrediction>('/api/nlp/sentiment', { text, model, language }),
    compare: (text: string, language: SentimentLang) => post<{ supported: boolean; routing: SentimentPrediction['routing']; language_name?: string; results: SentimentPrediction[]; agree?: boolean }>('/api/nlp/compare', { text, language }),
    analyze: (text: string, model: ModelKind, language: SentimentLang) => post<{ language_identification: LIDResult; code_mixing: CodeMixResult; sentiment: SentimentPrediction }>('/api/nlp/analyze', { text, model, language }),
    models: () => cached<ModelInfo[]>('/api/nlp/models'),
    features: (id: string, n = 20) => request<{ id: string; classes: string[]; features: Record<string, { positive: { feature: string; block: string; weight: number }[]; negative: { feature: string; block: string; weight: number }[] }> }>(`/api/nlp/models/${id}/features?n=${n}`),
    results: () => cached<{ lid_results: LidResults | null; sentiment_results: SentimentResults | null; dataset_audit: DatasetAudit | null }>('/api/nlp/results'),
    datasets: () => request<{ sources: { name: string; use: string; licence: string; url: string; citation: string }[]; audit: DatasetAudit | null; lid_data: { word_data: unknown; sentence_data: Record<string, number> | null } }>('/api/nlp/datasets'),
    samples: (params: Record<string, string | number | undefined>) => {
      const q = new URLSearchParams()
      Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== '') q.set(k, String(v)) })
      return request<{ total: number; offset: number; limit: number; rows: { text: string; raw_label: string; label: string; lang: string; split: string; text_type: string }[] }>(`/api/nlp/datasets/samples?${q}`)
    },
  },
}

// Shapes of the experiment result files (subset used by the UI).
export interface LidEval { n: number; accuracy: number; macro_f1: number; per_class: Record<string, { precision: number; recall: number; 'f1-score': number; support: number }>; confusion_matrix: { labels: string[]; matrix: number[][] } }
export interface LidResults {
  seed: number; classes: string[]
  word_data: { by_split_lang: Record<string, number>; ambiguous_train_strings: number }
  word_model: { selected_C: number; dev_macro_f1: number; test: LidEval }
  sentence_data: Record<string, number>
  sentence_model: { selected_C: number; validation_macro_f1: number; test_overall: LidEval; test_by_source: Record<string, LidEval>; accuracy_by_length: Record<string, number>; n_by_length: Record<string, number> }
  langid_baseline: { description: string; test_overall: LidEval; test_by_source: Record<string, LidEval> }
  qualitative_probes: { text: string; primary: string; confidence: number | null; tokens: [string, string, number | null][] }[]
}
export interface Run { config: string; model: string; selected_C: number; dev_macro_f1: number; c_search: { C: number; dev_macro_f1: number }[]; n_features: number; test: Metrics & { by_text_type: Record<string, Metrics>; by_code_mixing: Record<string, Metrics> }; fit_seconds: number }
export interface Boot { delta_macro_f1: number; ci95: [number, number]; p_le_0: number; resamples: number }
export interface SentimentResults {
  seed: number; c_grid: Record<string, number[]>; configs: Record<string, string>
  per_language: Record<string, { majority_baseline: Metrics; runs: Record<string, Run> }>
  significance: Record<string, Record<string, Record<string, Boot> | Boot>>
  routing: Record<string, { config: string; pooled: Metrics; oracle_language_routing: Metrics; lid_routing: Metrics; lid_routing_language_accuracy: number; lid_routing_fallback_to_pooled: number; 'lid_routing vs pooled': Boot; 'oracle vs lid_routing': Boot }>
  deployed: Record<string, { config: string; C: number; dev_macro_f1: number }>
}
export interface DatasetAudit {
  source: string; label_mapping: Record<string, string | null>; excluded: string[]
  raw_audit: Record<string, { rows: number; by_split: Record<string, number>; raw_labels: Record<string, number>; text_type: Record<string, number> }>
  cleaning: Record<string, Record<string, number | Record<string, number>>>
  clean_label_distribution: Record<string, Record<string, number>>
  clean_text_type_distribution: Record<string, Record<string, number>>
  clean_code_mixed_share: Record<string, number>
  code_mixing_mean_cmi: Record<string, number>
  note: string
}

// ------------------------------------------------------------------ NLP Lab 2.0
export type V2Label = 'en' | 'kn' | 'ta' | 'ml' | 'te' | 'other_indic'
export interface V2Token {
  token: string; start: number; end: number; script: string
  label: string | null; probability: number | null; probability_type: string | null; uncertain: boolean
  alternatives: { label: string; probability: number }[]; source: string | null
  word_model_probabilities?: Record<string, number>
}
export interface V2Explanation { target_class: string; raw_score: number; bias: number; score_type: string; features: { feature: string; contribution: number }[]; method: string }
// research, opt-in (native_refine: true): Hindi vs Marathi in Devanagari, Urdu vs Sindhi in Arabic script
export interface NativeRefinement {
  applies: boolean; script: string | null; reason?: string; label?: string; best_guess?: string; label_name?: string
  status?: 'predicted' | 'uncertain'; probabilities?: Record<string, number>; probability_type?: string; threshold?: number
  short_input?: boolean; model_version?: string; licence_note?: string; note?: string
  evaluation?: Record<string, { n: number; accuracy: number; coverage_at_tau: number; selective_accuracy: number | null }>
}
export interface LIDv2Result {
  model_version: string
  label: string; label_name: string; forced_label: string | null; forced_label_name: string | null
  status: 'predicted' | 'uncertain' | 'insufficient_evidence' | 'unsupported_script'
  probability: number | null; probability_type: string; threshold: number | null
  probabilities: Record<string, number> | null; raw_scores: Record<string, number> | null
  alternatives: { label: string; probability: number }[]
  decision_source: string; text_type: string; short_input: boolean; n_word_tokens: number
  script_profile: LIDResult['script_profile']
  tokens: V2Token[]; token_language_counts: Record<string, number>
  explanation?: V2Explanation | null; notes: string[]
  token_tagger?: { id: TokenTagger; note: string }
}
export type TokenTagger = 'v1.1' | 'v2.0'
export interface CodeMixV2Metrics {
  status: 'ok' | 'insufficient_tokens'; tokens: number; language_tokens: number; language_independent_tokens: number
  uncertain_language_tokens: number; language_counts: Record<string, number>; language_distribution: Record<string, number>
  spans: { lang: string; length: number }[]; cmi: number | null; m_index: number | null; i_index: number | null
  switch_points: number | null; is_code_mixed: boolean | null; dominant_language: string | null; k?: number
  transitions?: { from: string; to: string; after_language_token: number }[]
}
export interface CodeMixV2Result {
  model_version: string; token_tagger: { id: TokenTagger; note: string }; tokens: V2Token[]; metrics: CodeMixV2Metrics
  sentence: Pick<LIDv2Result, 'label' | 'forced_label' | 'status' | 'probability' | 'probability_type' | 'decision_source' | 'text_type'>
  uncertain_tokens: number[]; definitions: Record<string, string>; language_names: Record<string, string>; limitations: string[]
}
export interface RomanizedResult {
  sentence: Partial<LIDv2Result>
  tokens: { token: string; start: number; end: number; script: string; label: string | null; probability: number | null; uncertain: boolean; basic: string; variant_key: string; folded: boolean }[]
  fold_rules: string[]; note: string
}
export interface TranslitCandidate { text: string; source: 'lexicon' | 'model'; attestations?: number; relative_score?: number }
export interface TranslitResult {
  language: string; language_name: string; input: string; output: string
  words: { input: string; start: number; end: number; candidates: TranslitCandidate[]; ambiguous: boolean; lid_label?: string; lid_note?: string | null }[]
  model: { id: string; test_top1?: number; test_top5?: number; test_cer?: number; train_pairs?: number }; notes: string[]
}
export interface KeywordResult { method: string; description: string; keywords: { keyphrase: string; score: number; frequency: number }[]; score_meaning: string; limitations: string[] }
export interface TopicResult {
  method: string; n_topics: number; n_documents: number; vocabulary_size: number; description: string; coherence_note: string
  topics: { topic: number; words: { word: string; weight: number }[]; coherence_umass: number | null; coherence_npmi: number | null; documents: number; label_hint: string }[]
  document_topics: { document: number; text: string; topic: number; distribution: number[] }[]
}
export interface SimilarityResult {
  texts: string[]; matrix_char_cosine: number[][]; thresholds: { duplicate: number; near_duplicate: number }; folding: string; limitations: string[]
  pairs: { a: number; b: number; char_tfidf_cosine: number; word_tfidf_cosine: number; folded_char_cosine: number; word_jaccard: number; verdict: string }[]
}
export interface SummaryResult {
  summary: string; n_input_sentences: number; n_selected: number; method: string; limitations: string[]
  sentences: { index: number; text: string; start: number; end: number; textrank_score: number; selected: boolean }[]
}
export interface ModuleStatus { id: string; name: string; page: string | null; endpoints: string[]; status: 'COMPLETE' | 'EXPERIMENTAL' | 'PARTIAL' | 'PLANNED'; evidence: string; limitations: string[] }
export interface RegistryModel {
  id: string; task: string; version: string; status: string; architecture: string; languages?: string; classes?: string[]
  training_data?: string; n_train?: unknown; n_train_sentences?: number; n_features?: number; hyperparameters?: Record<string, unknown>
  artifacts: { path: string; sha256_16: string | null }[]; trained?: string | null
  evaluation: ({ source: string; test_set: string; n?: number } & Record<string, unknown>)[]
  latency?: Record<string, unknown> | null; limitations: string[]
  training_status?: string; evaluation_status?: string; deployment?: string; dataset_manifest_sha256?: string
}
export interface SliceMetrics { n: number; accuracy: number; accuracy_ci95?: [number, number]; macro_f1: number; macro_f1_ci95?: [number, number]; weighted_f1: number; ece?: number; flagged_share?: number; accuracy_unflagged?: number | null }
export interface Confusion { rows_gold: string[]; cols_pred: string[]; matrix: number[][] }
export interface GridRow { feature: string; classifier: string; n_features: number; val_real_macro_f1: number; val_windows_macro_f1: number; selection_score: number; fit_seconds: number; predict_ms_per_1k: number }
export interface LidBenchmarks {
  systems: Record<string, string>; label_space: string[]; test_set_sizes: Record<string, number>
  sentence_slices: Record<string, Record<string, SliceMetrics>>
  other_tests: Record<string, Record<string, Record<string, unknown>>>
  short_windows_augmented: { note: string; by_window_length: Record<string, Record<string, number>> } & Record<string, unknown>
  confusion_matrices: Record<string, Record<string, Confusion>>
  calibration_reliability: Record<string, { ece: number; reliability: { bin: string; n: number; mean_conf: number; accuracy: number }[] } | null>
  model_selection: {
    benchmark_grid_validation: Record<string, GridRow>
    selection_rule: string
    short_text_ablation: { variants: Record<string, Record<string, { n: number; accuracy: number; macro_f1: number } | number>> } | null
    final_sentence_model: Record<string, unknown> | null; word_model: Record<string, unknown> | null; context_lambda: { grid: Record<string, { token_accuracy: number; token_macro_f1: number }>; selected_lambda: number } | null
  }
  'latency_v2.0'?: Record<string, number | string> | null; notes: string[]
}
export interface TranslitEval { language: string; selected_lm_weight: number; dakshina_test: { n_inputs: number; top1_accuracy: number; top5_accuracy: number; cer_top1: number; ms_per_word: number }; aksharantar_test_sample?: { n_inputs: number; top1_accuracy: number; top5_accuracy: number; cer_top1: number } }
export interface RoutingComparison {
  n_test: number; routing_accuracy_v1: number; routing_accuracy_v2: number; routing_coverage_v1: number; routing_coverage_v2: number
  routing_accuracy_v1_by_language: Record<string, number>; routing_accuracy_v2_by_language: Record<string, number>
  models: Record<string, Record<string, { pooled: { n: number; accuracy: number; macro_f1: number; weighted_f1: number }; by_language: Record<string, { n: number; accuracy: number; macro_f1: number }> }>>
  notes: string[]
}

export const api2 = {
  lid: (text: string, token_tagger: TokenTagger = 'v1.1', native_refine = false) =>
    post<LIDv2Result & { native_script_refinement?: NativeRefinement }>('/api/nlp/language-identification', native_refine ? { text, version: 'v2', token_tagger, native_refine } : { text, version: 'v2', token_tagger }),
  codeMixing: (text: string, token_tagger: TokenTagger = 'v1.1') => post<CodeMixV2Result>('/api/nlp/code-mixing', { text, version: 'v2', token_tagger }),
  romanized: (text: string) => post<RomanizedResult>('/api/nlp/romanized/normalize', { text }),
  transliterate: (text: string, language: 'kn' | 'ta' | 'ml' | 'te', k = 5) => post<TranslitResult>('/api/nlp/transliterate', { text, language, k }),
  keywords: (text: string, method: 'tfidf' | 'yake' | 'textrank', top = 10) => post<KeywordResult>('/api/nlp/keywords', { text, method, top }),
  topics: (documents: string[], n_topics: number, method: 'lda' | 'nmf') => post<TopicResult>('/api/nlp/topics', { documents, n_topics, method }),
  similarity: (texts: string[]) => post<SimilarityResult>('/api/nlp/similarity', { texts }),
  summarize: (text: string, n_sentences?: number) => post<SummaryResult>('/api/nlp/summarize', { text, n_sentences }),
  modules: () => cached<ModuleStatus[]>('/api/nlp/modules'),
  registry: () => cached<{ generated_at: string | null; generator?: string; models: RegistryModel[] }>('/api/nlp/registry'),
  lidBenchmarks: () => cached<LidBenchmarks>('/api/nlp/benchmarks/lid'),
  research: () => cached<{ transliteration: Record<string, TranslitEval>; sentiment_routing: RoutingComparison | null }>('/api/nlp/research/v2'),
  inventory: () => cached<DatasetInventory>('/api/nlp/datasets/inventory'),
  experiments: () => cached<{ generated_at: string; generator: string; experiments: Experiment[] }>('/api/nlp/experiments'),
  lidInfo: () => cached<Record<string, unknown>>('/api/nlp/lid/v2/info'),
  inferenceLog: (n = 50) => request<{ endpoint: string; ms: number; ok: boolean; at: string }[]>(`/api/nlp/inference-log?n=${n}`),
  sentiment: (text: string, model: ModelKind, language: SentimentLang, lid_version: 'v1' | 'v2') => post<SentimentPrediction>('/api/nlp/sentiment', { text, model, language, lid_version }),
}

export interface DatasetEntry {
  id: string; name: string; kind: 'source' | 'processed' | 'augmented' | 'synthetic' | 'gold'
  licence?: string; url?: string; citation?: string; languages?: string[]; used_for?: string; annotation?: string
  checksum?: string | null; file?: string; rows?: number | null; quality_status?: string
  split_by_label?: Record<string, Record<string, number>>; source_by_form?: Record<string, Record<string, number>>
  source_by_split?: Record<string, Record<string, number>>; length_buckets?: Record<string, Record<string, number>>
  clean_vs_flagged?: Record<string, Record<string, number>>; quality_flags?: Record<string, number>
  dedup?: Record<string, number>; sources?: Record<string, number>; attestation?: Record<string, number>; ambiguous_strings?: number
  labels_count?: Record<string, number>; tokens?: number; token_labels?: Record<string, number>
  by_language_split?: Record<string, Record<string, number>>; files?: string[]
  sentiment_cleaning?: Record<string, Record<string, unknown>>; sentiment_label_distribution?: Record<string, Record<string, number>>
}
export interface DatasetInventory { generated_at: string; generator: string; manifest: string; sources: DatasetEntry[]; derived: DatasetEntry[] }
export interface Experiment {
  id: string; title: string; category: string; date: string; script: string; status: string; models: string[]; dataset: string
  metrics: Record<string, number | string>; note: string; source: string; bytes: number
}

// ------------------------------------------------------------------ Sentiment v2 (research, opt-in)
export type SentimentClass = 'positive' | 'negative' | 'neutral' | 'mixed'
export interface SentimentWarning { code: string; message: string; detected?: string; selected?: string }
export interface Cue { cue: string; start: number; end: number; subtype: string }
export interface SentimentPredictionV2 {
  supported: boolean
  sentiment_version: 'v2'
  message?: string
  routing: SentimentPrediction['routing']
  script: { text_type: string; scripts: Record<string, number> }
  language: { detected: string; detected_name: string; lid_confidence: number | null; selected_by: string; model_language: string | null }
  warnings: SentimentWarning[]
  label?: SentimentClass
  classes?: SentimentClass[]
  model?: string
  model_kind?: string
  feature_config?: string
  feature_config_description?: string
  trained_on?: string
  language_name?: string
  decision_scores?: Record<string, number>
  probabilities?: Record<string, number>
  uncalibrated_probabilities?: Record<string, number> | null
  confidence?: number
  confidence_type?: string
  margin?: number | null
  abstained?: boolean
  abstention?: { enabled: boolean; threshold: number | null; chosen_on: string; reason: string | null }
  explanation?: Explanation
  test_macro_f1?: number
  model_version?: string
  artifact_sha256_16?: string
  licence_note?: string
  linguistic_evidence?: { negation: Cue[]; contrast: Cue[]; clauses: [number, number][]; used_by_model: boolean; status: string; method: string }
  model_metrics?: { dataset: string; macro_f1: number; note: string }
}
export interface BatchResultV2 {
  sentiment_version: 'v1' | 'v2'
  n: number
  results: ((SentimentPredictionV2 | SentimentPrediction) & { index: number; ok: boolean; error?: { code: string; message: string } })[]
  summary: { label_counts: Record<string, number>; abstained: number; unsupported: number; errors: number }
  ms: number
}
export interface PairedDelta { delta_macro_f1: number; ci95: [number, number]; p_delta_le_0: number }
export interface ModelInfoV2 {
  id: string; language: string; language_name: string; model: string; model_kind: string; feature_config: string; classes: string[]
  C: number; train_size: number; model_version: string; artifact_sha256_16: string; licence_note: string
  temperature: number; abstention_threshold: number; dev_macro_f1: number; n_features: number
  test_metrics: (Metrics & { macro_f1_ci95: [number, number]; calibration: { ece_15bin: number; brier: number; nll: number; mean_confidence: number; accuracy: number }; selective: { tau: number; coverage: number; selective_accuracy: number | null; full_accuracy: number } }) | null
  evaluation: {
    selected: { config: string; cues: boolean; aug: boolean; kind: string; C: number; dev_macro_f1_4: number; dev_macro_f1_3_nonmixed: number } | null
    abstention: { tau: number; dev_coverage: number; dev_selective_risk: number; target_risk: number; min_coverage: number; rule: string } | null
    v1_test_rows: { n: number; v1: { macro_f1: number }; v2: { macro_f1: number; share_predicted_mixed: number }; v2_minus_v1: PairedDelta; native_script: { n: number; v1: number; v2: number }; note?: string } | null
    indicsentiment: Record<string, { n: number; v1_polar_macro_f1: number; v2_polar_macro_f1: number; v2_minus_v1: PairedDelta; v2_prediction_share: Record<string, number> }> | null
  }
  kn_candidate: {
    status: string
    strict_3class: Metrics & { macro_f1_ci95: [number, number] }
    lenient_3class_macro_f1: number
    v1_strict_3class_macro_f1: number
    v2_minus_v1_strict_3class: PairedDelta
    four_class: Metrics & { macro_f1_ci95: [number, number] }
    mixed_rows: { n: number; recall: number; predicted_as: Record<string, number> }
    factual_neutral_false_polarity: { n: number; v1: number; v2: number }
    per_category_strict_acc: Record<string, { n: number; v1: number; v2: number }>
    per_script_3class_macro_f1: Record<string, { n: number; v1: number; v2: number }>
    calibration_4class: { ece_15bin: number; mean_confidence: number; accuracy: number }
    selective_4class: { tau: number; coverage: number; selective_accuracy: number | null; full_accuracy: number }
  } | null
}
export interface WikiAblation { status: string; weak_neutral_sentences: number; models: Record<string, Record<string, number | unknown> & { per_category_strict_acc: Record<string, number> }> }
export interface SentimentV2Info { sentiment_version: 'v2'; status: string; classes: string[]; models: ModelInfoV2[]; cue_detection: Record<string, string>; emotion: string; limitations: string[]; ablations?: { kn_wikipedia_weak_neutral: WikiAblation | null } }

export const apiV2 = {
  sentiment: (text: string, model: ModelKind, language: SentimentLang, lid_version: 'v1' | 'v2' = 'v1', abstain = true) =>
    post<SentimentPredictionV2>('/api/nlp/sentiment', { text, model, language, lid_version, abstain, sentiment_version: 'v2' }),
  compare: (text: string, language: SentimentLang, lid_version: 'v1' | 'v2' = 'v1', abstain = true) =>
    post<{ supported: boolean; sentiment_version: 'v2'; routing: SentimentPrediction['routing']; language_name?: string; results: SentimentPredictionV2[]; agree?: boolean; warnings?: SentimentWarning[] }>(
      '/api/nlp/compare', { text, language, lid_version, abstain, sentiment_version: 'v2' }),
  batch: (texts: string[], model: ModelKind, language: SentimentLang, sentiment_version: 'v1' | 'v2', lid_version: 'v1' | 'v2' = 'v1', abstain = true) =>
    post<BatchResultV2>('/api/nlp/sentiment/batch', { texts, model, language, sentiment_version, lid_version, abstain }),
  info: () => cached<SentimentV2Info>('/api/nlp/sentiment/v2/info'),
  features: (id: string, n = 20) => request<{ id: string; classes: string[]; features: Record<string, { positive: { feature: string; block: string; weight: number }[]; negative: { feature: string; block: string; weight: number }[] }> }>(`/api/nlp/models/${id}/features?n=${n}&sentiment_version=v2`),
}
