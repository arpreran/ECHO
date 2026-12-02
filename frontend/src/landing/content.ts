import {
  ArrowLeftRight, FileText, GitCompareArrows, KeyRound, Languages, Layers, Shapes, Smile, Type,
  type LucideIcon,
} from 'lucide-react'

/** Language palette shared with the lab (kept in sync with lab/shared.tsx BASE colours). */
export const LANGS = [
  { id: 'kn', name: 'Kannada', glyph: 'ಕ', color: '#2dd4bf' },
  { id: 'ta', name: 'Tamil', glyph: 'த', color: '#f5b14c' },
  { id: 'ml', name: 'Malayalam', glyph: 'മ', color: '#4ade80' },
  { id: 'te', name: 'Telugu', glyph: 'తె', color: '#fb923c' },
  { id: 'en', name: 'English', glyph: 'En', color: '#93a4ff' },
] as const
export const LANG_BY_ID: Record<string, { name: string; color: string }> = {
  ...Object.fromEntries(LANGS.map((l) => [l.id, l])),
  other_indic: { name: 'Other Indic', color: '#e879f9' },
  univ: { name: 'Language-independent', color: '#52525b' },
}

/** The same greeting as people type it: native script and Latin letters. Plain words, not model output. */
export const GREETINGS = [
  'ನಮಸ್ಕಾರ', 'namaskara', 'வணக்கம்', 'vanakkam', 'നമസ്കാരം', 'namaskaram', 'నమస్కారం', 'namaskaram', 'hello',
]

export interface Capability { id: string; title: string; body: string; to: string; endpoint: string; icon: LucideIcon }

/** `id` matches /api/nlp/modules so the status badge is read live, never hardcoded. */
export const CAPABILITIES: Capability[] = [
  { id: 'lid', icon: Languages, title: 'Language Identification', to: '/lab/language', endpoint: 'POST /api/nlp/language-identification',
    body: 'Kannada, Tamil, Malayalam, Telugu, English and Other Indic, in native script or Latin letters, with calibrated probabilities and an explicit “uncertain” answer when evidence is weak.' },
  { id: 'romanized', icon: Type, title: 'Romanized Language Processing', to: '/lab/romanized', endpoint: 'POST /api/nlp/romanized/normalize',
    body: 'Normalises the many ways one word is spelt in Latin letters and shows the folding rules applied to every token.' },
  { id: 'codemix', icon: Layers, title: 'Code-Mixing Analysis', to: '/lab/code-mixing', endpoint: 'POST /api/nlp/code-mixing',
    body: 'Token-level languages with character offsets, switch points, and CMI, M-index and I-index with documented definitions.' },
  { id: 'transliteration', icon: ArrowLeftRight, title: 'Transliteration', to: '/lab/transliteration', endpoint: 'POST /api/nlp/transliterate',
    body: 'Romanized text to native script for four Dravidian languages, with ranked alternatives for ambiguous spellings.' },
  { id: 'sentiment', icon: Smile, title: 'Sentiment Analysis', to: '/lab/sentiment', endpoint: 'POST /api/nlp/sentiment',
    body: 'Per-language classifiers for Kannada, Tamil and Malayalam whose every prediction decomposes exactly into feature contributions.' },
  { id: 'keywords', icon: KeyRound, title: 'Keyword Extraction', to: '/lab/keywords', endpoint: 'POST /api/nlp/keywords',
    body: 'TF-IDF, YAKE and TextRank on the same text, so the effect of the method on the extracted terms is visible.' },
  { id: 'topics', icon: Shapes, title: 'Topic Modeling', to: '/lab/topics', endpoint: 'POST /api/nlp/topics',
    body: 'LDA and NMF over your own documents, reported with UMass and NPMI coherence instead of hand-picked examples.' },
  { id: 'similarity', icon: GitCompareArrows, title: 'Text Similarity', to: '/lab/similarity', endpoint: 'POST /api/nlp/similarity',
    body: 'TF-IDF cosine and Jaccard, plus a spelling-folded cosine so variant romanizations of the same words can still match.' },
  { id: 'summarization', icon: FileText, title: 'Text Summarization', to: '/lab/summarization', endpoint: 'POST /api/nlp/summarize',
    body: 'Extractive TextRank summaries that keep the original sentences and show the score that selected each one.' },
]

export const METHOD_STEPS = [
  { k: '01', title: 'Licensed corpora', body: 'Dakshina, Aksharantar, DravidianCodeMix and Tatoeba, downloaded with checksums and provenance recorded for every row.' },
  { k: '02', title: 'Leakage-free splits', body: 'Train, validation and test are split by a normalised text key, and the overlap between them is checked, not assumed.' },
  { k: '03', title: 'Inspectable models', body: 'Character and word n-gram features with linear classifiers. Every weight can be read, and sentiment explanations reproduce the model score exactly.' },
  { k: '04', title: 'Calibration and abstention', body: 'Temperature scaling and abstention thresholds are fitted on validation data. Below the threshold the answer is “uncertain”.' },
  { k: '05', title: 'Same-data comparison', body: 'Old and new models are scored by the same code on the same test split, with bootstrap confidence intervals and calibration error.' },
  { k: '06', title: 'Registry and audit', body: 'Each model artifact is recorded with its training data, hyperparameters, checksum and the file each metric comes from.' },
]

export const STACK = [
  { layer: 'Interface', items: ['React 19', 'TypeScript', 'Vite', 'Tailwind CSS', 'Recharts'], note: 'Lazy-loaded page per tool, command palette, deep links' },
  { layer: 'API', items: ['FastAPI', 'Pydantic', 'Uvicorn'], note: 'Validated requests, typed responses, OpenAPI docs' },
  { layer: 'Engines', items: ['Script ID', 'LID v1.1', 'LID v2.0', 'Code-mixing', 'Transliteration', 'Sentiment', 'Text mining'], note: 'backend/nlp_lab: models load once at start-up' },
  { layer: 'Artifacts', items: ['scikit-learn', 'NumPy', 'SciPy', 'joblib'], note: 'models/, registry.json, experiments/results/*.json' },
]

export const PRINCIPLES = [
  'No generative AI and no external AI API: every prediction comes from models and rules in this repository.',
  'Runs on a laptop CPU. No GPU, no API keys.',
  'Every number in the interface is read from an experiment output file.',
]

/** Sentences sent to the live analyser. The output shown is whatever the backend returns. */
export const LIVE_SAMPLES = [
  { lang: 'Kannada · English', text: 'Naanu office ge hogbeku but meeting ide' },
  { lang: 'Tamil · English', text: 'Padam semma mass ah irukku, but climax konjam slow' },
  { lang: 'Malayalam · English', text: 'Ee movie kandittu nalla feel aayi, but story weak aanu' },
]

/** In-page sections linked from the landing navigation. */
export const SECTIONS = [
  { id: 'about', label: 'About' },
  { id: 'capabilities', label: 'Capabilities' },
  { id: 'methodology', label: 'Methodology' },
  { id: 'architecture', label: 'Architecture' },
]
