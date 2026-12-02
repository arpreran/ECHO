import { Smile } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Badge, Empty, ErrorState, Panel, Segmented, Skeleton, Tabs, useAsync } from '../components/ui'
import { api, api2, type ModelKind, type SentimentLang, type SentimentPrediction } from '../lib/api'
import { GlobalFeatures } from './Explainability'
import { PageHeader, Workspace } from './LabLayout'
import { ExplanationView, ModelControls, SENT_COLOR, SentimentSummary, TextInput } from './shared'
import { Limitations, ModelCard, Note } from './v2'
import { V2Panel } from './SentimentV2'

type V2Tab = 'analyse' | 'compare' | 'batch' | 'evaluation' | 'features'
const V2_TABS: { value: V2Tab; label: string }[] = [
  { value: 'analyse', label: 'Analyse & explain' }, { value: 'compare', label: 'LR vs SVM' }, { value: 'batch', label: 'Batch' },
  { value: 'evaluation', label: 'Evaluation' }, { value: 'features', label: 'Model features (global)' },
]

const SAMPLES = [
  { text: 'Movie thumba chennagide, must watch', note: 'Kannada–English, positive' },
  { text: 'Padam kollam, pakshe climax mosham aayi', note: 'Malayalam, mixed' },
  { text: 'Trailer semma mass, waiting for the movie', note: 'Tamil–English' },
  { text: 'Worst movie ever, waste of money', note: 'English' },
  { text: 'ಚಿತ್ರ ತುಂಬಾ ಚೆನ್ನಾಗಿದೆ', note: 'Kannada script' },
]

export function Sentiment() {
  const [params, setParams] = useSearchParams()
  const tab = (params.get('tab') === 'features' ? 'features' : 'analyse') as 'analyse' | 'features'
  const gen = params.get('gen') === 'v2' ? 'v2' : 'v1'
  const v2tab = (V2_TABS.some((t) => t.value === params.get('tab')) ? params.get('tab') : 'analyse') as V2Tab
  const [text, setText] = useState(SAMPLES[0].text)
  const [model, setModel] = useState<ModelKind>('logreg')
  const [lang, setLang] = useState<SentimentLang>('auto')
  const [lidv, setLidv] = useState<'v1' | 'v2'>('v1')
  const [res, setRes] = useState<SentimentPrediction | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [loading, setLoading] = useState(false)
  const models = useAsync(() => api.nlp.models())
  const routing = useAsync(() => api2.research())
  const run = async (l: SentimentLang = lang) => {
    setLoading(true); setErr(null)
    try { setRes(await api2.sentiment(text, model, l, lidv)) } catch (e) { setErr(e) } finally { setLoading(false) }
  }
  const r = routing.data?.sentiment_routing

  const analyse = (
    <Workspace
      main={
        <>
          <TextInput value={text} onChange={setText} onSubmit={() => void run()} loading={loading} submitLabel="Classify" samples={SAMPLES} rows={3}>
            <ModelControls model={model} setModel={setModel} lang={lang} setLang={setLang} />
            {lang === 'auto' && <Segmented size="sm" value={lidv} onChange={setLidv} options={[{ value: 'v1', label: 'Route v1.1' }, { value: 'v2', label: 'Route v2.0' }]} />}
          </TextInput>
          {err != null && <ErrorState error={err} onRetry={() => void run()} />}
          {!res && !err && <Empty icon={<Smile className="size-5" />} title="Classify a comment" hint="Positive, neutral or negative, with the exact contribution of every token and feature to the score." />}
          {res && (
            <>
              <Panel title="Prediction" actions={res.supported && res.label ? <Badge tone={res.label === 'positive' ? 'pos' : res.label === 'negative' ? 'neg' : 'neu'}>{res.label}</Badge> : null}>
                <SentimentSummary p={res} />
                {!res.supported && (
                  <div className="mt-4 flex flex-wrap gap-2">{(['kn', 'ta', 'ml'] as const).map((l) => <button key={l} onClick={() => { setLang(l); void run(l) }} className="focus-ring rounded-md border border-line px-2.5 py-1 text-[12px] text-fog hover:border-line-strong hover:text-snow">Run the {l} model anyway</button>)}</div>
                )}
              </Panel>
              {res.explanation && (
                <Panel title={<span>Why <span className="capitalize" style={{ color: SENT_COLOR[res.label!] }}>{res.label}</span>?</span>} eyebrow="exact linear decomposition">
                  <ExplanationView ex={res.explanation} />
                </Panel>
              )}
            </>
          )}
        </>
      }
      aside={
        <>
          <ModelCard title="Sentiment models" registryId={res?.supported ? `sentiment-${res.trained_on}_${res.model_kind}` : undefined} rows={[
            ['Data', 'DravidianCodeMix-2020 (YouTube comments)'],
            ['Languages', 'Kannada · Tamil · Malayalam'],
            ['Features', 'word / char TF-IDF (+ LID features)'],
            ['Router', lang !== 'auto' ? 'manual' : lidv === 'v1' ? 'LID v1.1 (default)' : 'LID v2.0'],
          ]}>
            <div className="mt-3 border-t border-line pt-3">
              <div className="eyebrow mb-1.5">Test macro-F1 (cleaned test split)</div>
              {models.loading ? <Skeleton className="h-16" /> : (
                <table className="w-full text-[12px]"><tbody>{models.data?.map((m) => (
                  <tr key={m.id}><td className="py-0.5 text-fog">{m.language_name}</td><td className="text-mist">{m.model_kind === 'logreg' ? 'LR' : 'SVM'}</td><td className="num text-right text-snow">{m.test_metrics.macro_f1.toFixed(3)}</td></tr>
                ))}</tbody></table>
              )}
            </div>
          </ModelCard>
          {r && (
            <Panel title="Routing evidence">
              <p className="text-[12px] text-fog">Language routing accuracy on {r.n_test.toLocaleString()} test comments: <span className="num text-snow">v1.1 {(r.routing_accuracy_v1 * 100).toFixed(1)}%</span> · <span className="num text-snow">v2.0 {(r.routing_accuracy_v2 * 100).toFixed(1)}%</span>.</p>
              <Note>v1.1 stays the default router: v2.0 routing was measured and was not better (Kannada worse). See Model Benchmarking.</Note>
            </Panel>
          )}
          <Limitations items={['Trained on movie-trailer comments; other domains are not evaluated.', 'No Telugu or English sentiment model exists in ECHO.', 'Linear SVM reports decision scores, which are not probabilities.']} />
        </>
      }
    />
  )

  return (
    <div className="space-y-5">
      <PageHeader eyebrow="Text Analysis" title="Sentiment Analysis">
        {gen === 'v2'
          ? 'Sentiment v2 (research): positive, negative, neutral or mixed for Kannada, Tamil and Malayalam, with calibrated confidence, abstention, negation/contrast evidence and batch analysis. v1 stays the production default.'
          : 'Three-class sentiment for Kannada, Tamil and Malayalam, including romanized and code-mixed comments. Both classifiers are linear, so each prediction decomposes exactly into feature contributions.'}
      </PageHeader>
      <div className="flex flex-wrap items-center gap-3">
        <span className="eyebrow">Model generation</span>
        <Segmented size="sm" value={gen} onChange={(g) => setParams(g === 'v2' ? { gen: 'v2' } : {})}
          options={[{ value: 'v1', label: 'v1 · production (3 classes)' }, { value: 'v2', label: 'v2 · research (4 classes)' }]} />
        {gen === 'v2' && <Badge tone="warn">research · opt-in · not the production default</Badge>}
      </div>
      {gen === 'v1' ? (
        <>
          <Tabs value={tab} onChange={(t) => setParams(t === 'features' ? { tab: 'features' } : {})} tabs={[{ value: 'analyse', label: 'Analyse & explain' }, { value: 'features', label: 'Model features (global)' }]} />
          {tab === 'analyse' ? analyse : <GlobalFeatures />}
        </>
      ) : (
        <>
          <Tabs value={v2tab} onChange={(t) => setParams(t === 'analyse' ? { gen: 'v2' } : { gen: 'v2', tab: t })} tabs={V2_TABS} />
          <V2Panel tab={v2tab} />
        </>
      )}
    </div>
  )
}
