// Single source of truth for navigation: sidebar, breadcrumbs and the command palette all read it.
import { Activity, BookOpen, Boxes, CaseSensitive, Copy, Database, FileText, FlaskConical, Gauge, History, KeyRound, Languages, Layers, Shapes, Smile, Trophy, Type, type LucideIcon } from 'lucide-react'

export type Status = 'stable' | 'experimental'
export interface NavItem { to: string; label: string; icon: LucideIcon; group: string; status?: Status; keywords?: string; description: string; end?: boolean }

export const NAV: NavItem[] = [
  { to: '/lab', end: true, label: 'Research Dashboard', icon: Gauge, group: 'Overview', description: 'Modules, models, datasets and latest results', keywords: 'home overview status health' },
  { to: '/lab/workbench', label: 'Pipeline Workbench', icon: FlaskConical, group: 'Overview', description: 'Language ID, code-mixing and sentiment on one input', keywords: 'analyze end-to-end' },

  { to: '/lab/language', label: 'Language Detector', icon: Languages, group: 'Language Intelligence', description: 'Sentence and word-level language identification', keywords: 'lid detect identify script' },
  { to: '/lab/romanized', label: 'Romanized Language Lab', icon: CaseSensitive, group: 'Language Intelligence', status: 'experimental', description: 'Spelling variation, variant keys and candidates', keywords: 'romanized spelling variant phonetic' },
  { to: '/lab/code-mixing', label: 'Code-Mixing Analyzer', icon: Layers, group: 'Language Intelligence', status: 'experimental', description: 'Token languages, switches, CMI, M-index, I-index', keywords: 'code switching cmi tokens' },
  { to: '/lab/transliteration', label: 'Transliteration Studio', icon: Type, group: 'Language Intelligence', description: 'Romanized to Kannada, Tamil, Malayalam, Telugu script', keywords: 'native script convert' },

  { to: '/lab/sentiment', label: 'Sentiment Analysis', icon: Smile, group: 'Text Analysis', description: 'Positive / neutral / negative with exact explanations', keywords: 'polarity explain' },
  { to: '/lab/keywords', label: 'Keyword Extraction', icon: KeyRound, group: 'Text Analysis', status: 'experimental', description: 'TF-IDF, YAKE and TextRank keyphrases', keywords: 'keyphrase yake textrank' },
  { to: '/lab/topics', label: 'Topic Modeling', icon: Shapes, group: 'Text Analysis', status: 'experimental', description: 'LDA and NMF with coherence', keywords: 'lda nmf clusters' },
  { to: '/lab/similarity', label: 'Text Similarity', icon: Copy, group: 'Text Analysis', status: 'experimental', description: 'Lexical similarity and duplicate detection', keywords: 'duplicate cosine jaccard' },
  { to: '/lab/summarization', label: 'Text Summarization', icon: FileText, group: 'Text Analysis', status: 'experimental', description: 'Extractive TextRank summaries', keywords: 'summary textrank' },

  { to: '/lab/registry', label: 'Model Registry', icon: Boxes, group: 'Research', description: 'Every model artifact, its data and evaluations', keywords: 'models versions artifacts' },
  { to: '/lab/benchmarks', label: 'Model Benchmarking', icon: Trophy, group: 'Research', description: 'Old vs new on identical test data', keywords: 'compare metrics confusion calibration latency' },
  { to: '/lab/datasets', label: 'Dataset Explorer', icon: Database, group: 'Research', description: 'Sources, licences, splits and quality', keywords: 'data licence splits' },
  { to: '/lab/experiments', label: 'Experiment History', icon: History, group: 'Research', description: 'Every experiment output, dated and sourced', keywords: 'runs history results' },
  { to: '/lab/methodology', label: 'Methodology', icon: BookOpen, group: 'Research', description: 'Methods, metrics and limitations', keywords: 'methods paper reproduce' },
]

export const GROUPS = ['Overview', 'Language Intelligence', 'Text Analysis', 'Research']

export function findNav(pathname: string): NavItem | undefined {
  return [...NAV].sort((a, b) => b.to.length - a.to.length).find((n) => (n.end ? pathname === n.to : pathname === n.to || pathname.startsWith(n.to + '/')))
}

export const ActivityIcon = Activity
