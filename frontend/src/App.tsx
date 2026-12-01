import { lazy, Suspense, type ComponentType } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { LabLayout } from './lab/LabLayout'

// Route-level code splitting: each page (and heavy libraries such as recharts) loads on first visit.
function page(load: () => Promise<Record<string, unknown>>, name: string) {
  return lazy(() => load().then((m) => ({ default: m[name] as ComponentType })))
}
const Landing = page(() => import('./pages/Landing'), 'Landing')
const Overview = page(() => import('./lab/Overview'), 'Overview')
const Workbench = page(() => import('./lab/Workbench'), 'Workbench')
const LanguageDetector = page(() => import('./lab/LanguageDetector'), 'LanguageDetector')
const RomanizedLab = page(() => import('./lab/RomanizedLab'), 'RomanizedLab')
const CodeMixing = page(() => import('./lab/CodeMixing'), 'CodeMixing')
const Transliteration = page(() => import('./lab/Transliteration'), 'Transliteration')
const Sentiment = page(() => import('./lab/Sentiment'), 'Sentiment')
const Keywords = page(() => import('./lab/TextMining'), 'Keywords')
const Topics = page(() => import('./lab/TextMining'), 'Topics')
const Similarity = page(() => import('./lab/TextMining'), 'Similarity')
const Summarization = page(() => import('./lab/TextMining'), 'Summarization')
const ModelRegistry = page(() => import('./lab/ModelRegistry'), 'ModelRegistry')
const ModelDetail = page(() => import('./lab/ModelRegistry'), 'ModelDetail')
const Benchmarks = page(() => import('./lab/Benchmarks'), 'Benchmarks')
const DatasetExplorer = page(() => import('./lab/DatasetExplorer'), 'DatasetExplorer')
const ExperimentHistory = page(() => import('./lab/ExperimentHistory'), 'ExperimentHistory')
const Methodology = page(() => import('./lab/Methodology'), 'Methodology')

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Suspense fallback={null}><Landing /></Suspense>} />
      <Route path="/lab" element={<LabLayout />}>
        <Route index element={<Overview />} />
        <Route path="workbench" element={<Workbench />} />
        <Route path="language" element={<LanguageDetector />} />
        <Route path="romanized" element={<RomanizedLab />} />
        <Route path="code-mixing" element={<CodeMixing />} />
        <Route path="transliteration" element={<Transliteration />} />
        <Route path="sentiment" element={<Sentiment />} />
        <Route path="keywords" element={<Keywords />} />
        <Route path="topics" element={<Topics />} />
        <Route path="similarity" element={<Similarity />} />
        <Route path="summarization" element={<Summarization />} />
        <Route path="registry" element={<ModelRegistry />} />
        <Route path="registry/:id" element={<ModelDetail />} />
        <Route path="benchmarks" element={<Benchmarks />} />
        <Route path="datasets" element={<DatasetExplorer />} />
        <Route path="experiments" element={<ExperimentHistory />} />
        <Route path="methodology" element={<Methodology />} />
        {/* retired routes, kept so old links keep working */}
        <Route path="explainability" element={<Navigate to="/lab/sentiment?tab=features" replace />} />
        <Route path="models" element={<Navigate to="/lab/benchmarks?tab=sentiment" replace />} />
        <Route path="analytics" element={<Navigate to="/lab/benchmarks?tab=v1" replace />} />
        <Route path="*" element={<Navigate to="/lab" replace />} />
      </Route>
      <Route path="/companion/*" element={<Navigate to="/lab" replace />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
