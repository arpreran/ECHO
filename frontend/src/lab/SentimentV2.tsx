// Sentiment v2 (research): four classes, calibrated confidence, abstention, evidence, batch, evaluation.
// Opt-in from the Sentiment page; the v1 (production) workflow there is unchanged.
import { AlertTriangle, Download, FlaskConical, ListChecks, ShieldQuestion } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Badge, Button, Empty, ErrorState, Loading, Panel, Segmented, Select, Stat, Toggle, num, pct, useAsync } from '../components/ui'
import { apiV2, type ModelInfoV2, type ModelKind, type SentimentLang, type SentimentPredictionV2 } from '../lib/api'
import { chartAxis, chartGrid, chartTooltip } from './charts'
import { Workspace } from './LabLayout'
import { ExplanationView, ModelControls, ProbBars, SENT_COLOR, TextInput } from './shared'
import { KV, Limitations, ModelCard, Note } from './v2'

const V2_SAMPLES = [
  { text: 'ಕಂಪನಿಯ ವಾರ್ಷಿಕ ಸಭೆ ನಾಳೆ ಬೆಳಿಗ್ಗೆ ಹತ್ತು ಗಂಟೆಗೆ ನಡೆಯಲಿದೆ.', note: 'Kannada, factual (neutral)' },
  { text: 'ಊಟ ರುಚಿಯಾಗಿತ್ತು, ಆದರೆ ಸೇವೆ ತುಂಬಾ ನಿಧಾನವಾಗಿತ್ತು.', note: 'Kannada, contrast (mixed)' },
  { text: 'ಈ ಚಿತ್ರ ನನಗೆ ಸ್ವಲ್ಪವೂ ಇಷ್ಟವಾಗಲಿಲ್ಲ.', note: 'Kannada, negation' },
  { text: 'Movie thumba chennagide, must watch', note: 'Kannada–English, romanized' },
  { text: 'Padam kollam, pakshe climax mosham aayi', note: 'Malayalam, contrast' },
  { text: 'Trailer semma mass, waiting for the movie', note: 'Tamil–English' },
  { text: 'Worst movie ever, waste of money', note: 'English (unsupported)' },
]

const LABEL_TONE = { positive: 'pos', negative: 'neg', neutral: 'neu', mixed: 'warn' } as const

// ------------------------------------------------------------------ one prediction
export function V2Result({ p }: { p: SentimentPredictionV2 }) {
  return (
    <div className="space-y-4">
      {p.warnings?.length > 0 && (
        <div className="space-y-1.5">
          {p.warnings.map((w) => (
            <div key={w.code} className="flex items-start gap-2 rounded-md border border-warn/25 bg-warn/[0.04] px-3 py-2 text-[12.5px] text-fog" data-warning={w.code}>
              <AlertTriangle className="mt-0.5 size-3.5 shrink-0 text-warn" /><span><span className="font-mono text-[11px] text-warn">{w.code}</span> · {w.message}</span>
            </div>
          ))}
        </div>
      )}
      {!p.supported ? (
        <div className="rounded-xl border border-warn/30 bg-warn/5 p-4 text-sm text-fog">{p.message}</div>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-3">
            <span className="v2-label text-[26px] font-semibold capitalize tracking-tight" style={{ color: SENT_COLOR[p.label!] }}>{p.label}</span>
            {p.abstained ? <Badge tone="warn" dot>not confident · best guess</Badge> : <Badge tone="pos" dot>confident</Badge>}
            <Badge tone="violet">{p.model}</Badge>
            <Badge>{p.language_name} model · {p.feature_config}</Badge>
          </div>
          <div className="flex flex-wrap gap-2 text-[11.5px]">
            <Badge tone="cyan">language: {p.language.detected_name}{p.language.lid_confidence != null ? ` (${pct(p.language.lid_confidence, 0)})` : ''}</Badge>
            <Badge>script: {p.script.text_type.replace('_', ' ')}</Badge>
            <Badge>{p.language.selected_by === 'user' ? 'model chosen manually' : `routed by ${p.routing.source === 'lid-v2' ? 'LID v2.0' : 'LID v1.1'}`}</Badge>
            <Badge>{p.model_version}</Badge>
            <Badge>sha {p.artifact_sha256_16}</Badge>
          </div>
          <div>
            <div className="eyebrow mb-2">calibrated probability · confidence {pct(p.confidence)} · abstain below {pct(p.abstention?.threshold ?? null, 0)}</div>
            <ProbBars probs={p.probabilities!} colorFor={(k) => SENT_COLOR[k]} />
            <p className="mt-2 text-[11px] text-mist">{p.confidence_type}. {p.abstained ? p.abstention?.reason + '.' : ''}</p>
          </div>
          <div className="grid grid-cols-4 gap-2">
            {Object.entries(p.decision_scores ?? {}).map(([k, v]) => (
              <div key={k} className="rounded-md border border-line px-3 py-2 text-center"><div className="text-[11px] capitalize text-mist">{k} score</div><div className="font-mono text-sm tabular-nums" style={{ color: SENT_COLOR[k] }}>{v.toFixed(3)}</div></div>
            ))}
          </div>
          <p className="text-xs text-mist">{p.model_metrics?.note} Model-level 4-class macro-F1 on {p.model_metrics?.dataset}: <span className="text-fog">{num(p.model_metrics?.macro_f1)}</span>. {p.licence_note}</p>
        </>
      )}
    </div>
  )
}

export function EvidenceView({ text, p }: { text: string; p: SentimentPredictionV2 }) {
  const ev = p.linguistic_evidence
  if (!ev) return null
  const marks = [...ev.negation.map((c) => ({ ...c, kind: 'negation' })), ...ev.contrast.map((c) => ({ ...c, kind: 'contrast' }))].sort((a, b) => a.start - b.start)
  const parts: { s: string; kind?: string }[] = []
  let at = 0
  for (const m of marks) { if (m.start > at) parts.push({ s: text.slice(at, m.start) }); parts.push({ s: text.slice(m.start, m.end), kind: m.kind }); at = m.end }
  parts.push({ s: text.slice(at) })
  return (
    <div className="space-y-3">
      <p className="evidence-text text-[17px] leading-relaxed text-snow">
        {parts.map((x, i) => x.kind ? (
          <mark key={i} data-cue={x.kind} className="rounded px-1 text-snow" style={{ background: x.kind === 'negation' ? 'rgba(248,113,113,0.25)' : 'rgba(245,176,65,0.25)', boxShadow: `inset 0 -2px 0 ${x.kind === 'negation' ? '#f87171' : '#f5b041'}` }}>{x.s}</mark>
        ) : <span key={i}>{x.s}</span>)}
      </p>
      <div className="flex flex-wrap gap-2 text-[11.5px]">
        <Badge tone="neg">negation cues: {ev.negation.length}</Badge>
        <Badge tone="warn">contrast markers: {ev.contrast.length}</Badge>
        {ev.clauses.length > 1 && <Badge>{ev.clauses.length} clauses</Badge>}
        <Badge tone={ev.used_by_model ? 'violet' : 'neutral'}>{ev.used_by_model ? 'cue features used by this model' : 'cues shown only (not model features)'}</Badge>
      </div>
      <Note>{ev.method} Status: {ev.status}.</Note>
    </div>
  )
}

// ------------------------------------------------------------------ analyse
export function V2Analyse() {
  const [text, setText] = useState(V2_SAMPLES[0].text)
  const [model, setModel] = useState<ModelKind>('logreg')
  const [lang, setLang] = useState<SentimentLang>('auto')
  const [lidv, setLidv] = useState<'v1' | 'v2'>('v1')
  const [abstain, setAbstain] = useState(true)
  const [res, setRes] = useState<{ text: string; p: SentimentPredictionV2 } | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [loading, setLoading] = useState(false)
  const run = async (l: SentimentLang = lang) => {
    setLoading(true); setErr(null)
    try { setRes({ text, p: await apiV2.sentiment(text, model, l, lidv, abstain) }) } catch (e) { setErr(e) } finally { setLoading(false) }
  }
  const p = res?.p
  return (
    <Workspace
      main={
        <>
          <TextInput value={text} onChange={setText} onSubmit={() => void run()} loading={loading} submitLabel="Classify (v2)" samples={V2_SAMPLES} rows={3}>
            <ModelControls model={model} setModel={setModel} lang={lang} setLang={setLang} />
            {lang === 'auto' && <Segmented size="sm" value={lidv} onChange={setLidv} options={[{ value: 'v1', label: 'Route v1.1' }, { value: 'v2', label: 'Route v2.0' }]} />}
            <Toggle checked={abstain} onChange={setAbstain} label="Abstain when unsure" />
          </TextInput>
          {err != null && <ErrorState error={err} onRetry={() => void run()} />}
          {!res && err == null && <Empty icon={<FlaskConical className="size-5" />} title="Classify with Sentiment v2" hint="Positive, negative, neutral or mixed, with calibrated confidence, abstention, negation/contrast evidence and an exact explanation." />}
          {p && (
            <>
              <Panel title="Prediction (v2, research)" actions={p.supported && p.label ? <Badge tone={LABEL_TONE[p.label]}>{p.label}</Badge> : null}>
                <V2Result p={p} />
                {!p.supported && <div className="mt-4 flex flex-wrap gap-2">{(['kn', 'ta', 'ml'] as const).map((l) => <button key={l} onClick={() => { setLang(l); void run(l) }} className="focus-ring rounded-md border border-line px-2.5 py-1 text-[12px] text-fog hover:border-line-strong hover:text-snow">Run the {l} model anyway</button>)}</div>}
              </Panel>
              {p.supported && <Panel title="Negation and contrast evidence" eyebrow="rule-based cues"><EvidenceView text={res!.text} p={p} /></Panel>}
              {p.explanation && <Panel title={<span>Why <span className="capitalize" style={{ color: SENT_COLOR[p.label!] }}>{p.label}</span>?</span>} eyebrow="exact linear decomposition"><ExplanationView ex={p.explanation} /></Panel>}
            </>
          )}
        </>
      }
      aside={<V2Aside />}
    />
  )
}

function V2Aside() {
  const info = useAsync(() => apiV2.info())
  return (
    <>
      <ModelCard title="Sentiment v2 (research)" rows={[
        ['Classes', 'positive · negative · neutral · mixed'],
        ['Data', 'DravidianCodeMix-2020 (4-class)'],
        ['Selection', 'DravidianCodeMix dev only'],
        ['Confidence', 'temperature-calibrated on dev'],
        ['Abstention', 'threshold chosen on dev'],
      ]}>
        <div className="mt-3 border-t border-line pt-3">
          <div className="eyebrow mb-1.5">Test macro-F1, 4-class (DravidianCodeMix)</div>
          {info.loading ? <Loading rows={2} /> : (
            <table className="w-full text-[12px]"><tbody>{info.data?.models.map((m) => (
              <tr key={m.id}><td className="py-0.5 text-fog">{m.language_name}</td><td className="text-mist">{m.model_kind === 'logreg' ? 'LR' : 'SVM'}</td><td className="num text-right text-snow">{num(m.test_metrics?.macro_f1)}</td></tr>
            ))}</tbody></table>
          )}
        </div>
      </ModelCard>
      {info.data && <Limitations items={info.data.limitations} />}
    </>
  )
}

// ------------------------------------------------------------------ compare
export function V2Compare() {
  const [text, setText] = useState(V2_SAMPLES[1].text)
  const [lang, setLang] = useState<SentimentLang>('auto')
  const [res, setRes] = useState<Awaited<ReturnType<typeof apiV2.compare>> | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [loading, setLoading] = useState(false)
  const run = async () => { setLoading(true); setErr(null); try { setRes(await apiV2.compare(text, lang)) } catch (e) { setErr(e) } finally { setLoading(false) } }
  return (
    <div className="space-y-5">
      <TextInput value={text} onChange={setText} onSubmit={run} loading={loading} submitLabel="Compare LR vs SVM" samples={V2_SAMPLES} rows={3}><ModelControls lang={lang} setLang={setLang} /></TextInput>
      {err != null && <ErrorState error={err} onRetry={run} />}
      {res && !res.supported && <p className="text-sm text-warn">Unsupported language for automatic routing; choose kn, ta or ml to compare anyway.</p>}
      {res?.supported && (
        <>
          <div>{res.agree ? <Badge tone="pos">Both v2 models agree</Badge> : <Badge tone="warn">v2 models disagree</Badge>}</div>
          <div className="grid gap-5 lg:grid-cols-2">
            {res.results.map((p) => (
              <Panel key={p.model_kind} title={p.model}>
                <V2Result p={p} />
                {p.explanation && <div className="mt-5 border-t border-line pt-4"><ExplanationView ex={p.explanation} /></div>}
              </Panel>
            ))}
          </div>
        </>
      )}
    </div>
  )
}

// ------------------------------------------------------------------ batch
const csvCell = (v: unknown) => { const s = String(v ?? ''); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s }

export function V2Batch() {
  const [text, setText] = useState(V2_SAMPLES.map((s) => s.text).join('\n'))
  const [model, setModel] = useState<ModelKind>('logreg')
  const [lang, setLang] = useState<SentimentLang>('auto')
  const [gen, setGen] = useState<'v1' | 'v2'>('v2')
  const [res, setRes] = useState<Awaited<ReturnType<typeof apiV2.batch>> | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [loading, setLoading] = useState(false)
  const lines = useMemo(() => text.split('\n').map((l) => l.trim()).filter(Boolean), [text])
  const run = async () => { setLoading(true); setErr(null); try { setRes(await apiV2.batch(lines.slice(0, 100), model, lang, gen)) } catch (e) { setErr(e) } finally { setLoading(false) } }
  const download = () => {
    if (!res) return
    const head = ['index', 'text', 'ok', 'supported', 'label', 'confidence', 'abstained', 'detected_language', 'script', 'model_version', 'warnings', 'error']
    const rows = res.results.map((r) => {
      const v = r as SentimentPredictionV2 & { index: number; ok: boolean; error?: { message: string } }
      return [r.index, lines[r.index], r.ok, v.supported, v.label ?? '', v.confidence ?? '', v.abstained ?? '', v.language?.detected ?? '', v.script?.text_type ?? '',
        v.model_version ?? '', (v.warnings ?? []).map((w) => w.code).join(' '), v.error?.message ?? ''].map(csvCell).join(',')
    })
    const blob = new Blob(['﻿' + [head.join(','), ...rows].join('\r\n')], { type: 'text/csv;charset=utf-8' })
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = `echo_sentiment_${gen}_batch.csv`; a.click(); URL.revokeObjectURL(a.href)
  }
  return (
    <div className="space-y-5">
      <Panel title="Batch analysis" eyebrow={`${lines.length} line${lines.length === 1 ? '' : 's'} · max 100`}>
        <textarea aria-label="Batch input, one text per line" value={text} onChange={(e) => setText(e.target.value)} rows={8}
          className="focus-ring w-full rounded-lg border border-line bg-ink-900/60 p-3 text-[14px] text-snow placeholder:text-mist" placeholder="One comment per line" />
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <Segmented size="sm" value={gen} onChange={setGen} options={[{ value: 'v1', label: 'v1 (production)' }, { value: 'v2', label: 'v2 (research)' }]} />
          <ModelControls model={model} setModel={setModel} lang={lang} setLang={setLang} />
          <Button variant="primary" onClick={() => void run()} loading={loading} disabled={!lines.length || lines.length > 100} icon={<ListChecks className="size-4" />}>Analyse batch</Button>
          {res && <Button onClick={download} icon={<Download className="size-4" />}>Download CSV</Button>}
        </div>
        {lines.length > 100 && <p className="mt-2 text-[12px] text-warn">At most 100 lines per batch.</p>}
      </Panel>
      {err != null && <ErrorState error={err} onRetry={run} />}
      {res && (
        <Panel title={`Results (${res.sentiment_version})`} eyebrow={`${res.ms} ms`} padded={false}>
          <div className="flex flex-wrap gap-2 px-4 pt-3 text-[12px]">
            {Object.entries(res.summary.label_counts).map(([k, v]) => <Badge key={k} tone={LABEL_TONE[k as keyof typeof LABEL_TONE] ?? 'neutral'}>{k}: {v}</Badge>)}
            <Badge tone="warn">abstained: {res.summary.abstained}</Badge><Badge>unsupported: {res.summary.unsupported}</Badge><Badge tone="neg">errors: {res.summary.errors}</Badge>
          </div>
          <div className="scroll-thin overflow-x-auto p-2">
            <table className="table-pro batch-table">
              <thead><tr><th>#</th><th>Text</th><th>Label</th><th>Confidence</th><th>Language</th><th>Script</th><th>Notes</th></tr></thead>
              <tbody>{res.results.map((r) => {
                const v = r as SentimentPredictionV2 & { index: number; ok: boolean; error?: { message: string } }
                return (
                  <tr key={r.index}>
                    <td className="num text-mist">{r.index + 1}</td>
                    <td className="max-w-[360px] truncate text-fog" title={lines[r.index]}>{lines[r.index]}</td>
                    <td>{!r.ok ? <Badge tone="neg">error</Badge> : !v.supported ? <Badge>unsupported</Badge> : <span className="font-medium capitalize" style={{ color: SENT_COLOR[v.label!] }}>{v.label}</span>}</td>
                    <td className="num">{v.confidence != null ? pct(v.confidence) : '—'}{v.abstained && <ShieldQuestion className="ml-1 inline size-3.5 text-warn" aria-label="abstained" />}</td>
                    <td className="text-mist">{v.language?.detected_name ?? (v as { routing?: { lid?: { primary_language_name: string } } }).routing?.lid?.primary_language_name ?? '—'}</td>
                    <td className="text-mist">{v.script?.text_type?.replace('_', ' ') ?? '—'}</td>
                    <td className="text-[11.5px] text-mist">{r.ok ? (v.warnings ?? []).map((w) => w.code).join(', ') : v.error?.message}</td>
                  </tr>
                )
              })}</tbody>
            </table>
          </div>
        </Panel>
      )}
    </div>
  )
}

// ------------------------------------------------------------------ evaluation
export function V2Evaluation() {
  const info = useAsync(() => apiV2.info())
  if (info.loading) return <Panel><Loading rows={6} /></Panel>
  if (info.error) return <ErrorState error={info.error} onRetry={info.reload} />
  const ms = info.data!.models
  const kn = ms.find((m) => m.id === 'kn_logreg')?.kn_candidate
  const knS = ms.find((m) => m.id === 'kn_linear_svm')?.kn_candidate
  return (
    <div className="space-y-5">
      <Panel title="v2 vs v1 on the same held-out rows" eyebrow="DravidianCodeMix test · 3-class rows used by v1 · v2 'mixed' counted as an error" padded={false}>
        <div className="scroll-thin overflow-x-auto"><table className="table-pro eval-table">
          <thead><tr><th>Model</th><th>Selected (on dev)</th><th>v1 macro-F1</th><th>v2 macro-F1</th><th>Δ [95% CI]</th><th>Native-script rows v1 → v2</th><th>4-class test F1</th><th>ECE</th><th>Coverage at τ</th></tr></thead>
          <tbody>{ms.map((m) => <EvalRow key={m.id} m={m} />)}</tbody>
        </table></div>
        <div className="px-4 pb-3"><Note>Each test set was evaluated once, after selection on dev. Kannada DravidianCodeMix test is development-contaminated (decision D2); the Kannada candidate below is the primary Kannada benchmark.</Note></div>
      </Panel>
      {kn && knS && <CandidatePanel lr={kn} svm={knS} />}
      <Panel title="IndicSentiment (supplementary, out-of-domain, binary)" eyebrow="product reviews · positive vs negative scores only" padded={false}>
        <div className="scroll-thin overflow-x-auto"><table className="table-pro">
          <thead><tr><th>Model</th><th>Split</th><th>v1 polar macro-F1</th><th>v2 polar macro-F1</th><th>Δ [95% CI]</th><th>v2 predicted neutral / mixed</th></tr></thead>
          <tbody>{ms.flatMap((m) => Object.entries(m.evaluation.indicsentiment ?? {}).filter(([s]) => s === 'test').map(([s, v]) => (
            <tr key={m.id + s}><td className="text-fog">{m.language_name} · {m.model_kind === 'logreg' ? 'LR' : 'SVM'}</td><td className="text-mist">{s} (n={v.n})</td>
              <td className="num">{num(v.v1_polar_macro_f1)}</td><td className="num text-snow">{num(v.v2_polar_macro_f1)}</td><td className="num"><Delta d={v.v2_minus_v1} /></td>
              <td className="num text-mist">{pct(v.v2_prediction_share.neutral)} / {pct(v.v2_prediction_share.mixed)}</td></tr>
          )))}</tbody>
        </table></div>
        <div className="px-4 pb-3"><Note>Translated, 13-way parallel items with no neutral or mixed class: the three languages are not independent evidence, and this does not measure 4-class quality.</Note></div>
      </Panel>
      {info.data!.ablations?.kn_wikipedia_weak_neutral && <AblationPanel a={info.data!.ablations.kn_wikipedia_weak_neutral} kn={ms.find((m) => m.id === 'kn_logreg')?.kn_candidate} />}
      <Limitations items={info.data!.limitations} />
    </div>
  )
}

function AblationPanel({ a, kn }: { a: import('../lib/api').WikiAblation; kn?: ModelInfoV2['kn_candidate'] }) {
  const lr = a.models.logreg as Record<string, number> & { per_category_strict_acc: Record<string, number> }
  const rows: [string, number | undefined, number | undefined][] = [
    ['Candidate strict 3-class macro-F1', lr.base_candidate_strict_3class_macro_f1, lr.candidate_strict_3class_macro_f1],
    ['Factual neutral called polar', lr.base_factual_neutral_false_polarity, lr.factual_neutral_false_polarity],
    ['Formal opinion accuracy', kn?.per_category_strict_acc.formal_opinion?.v2, lr.per_category_strict_acc.formal_opinion],
    ['Strong positive accuracy', kn?.per_category_strict_acc.strong_positive?.v2, lr.per_category_strict_acc.strong_positive],
    ['Strong negative accuracy', kn?.per_category_strict_acc.strong_negative?.v2, lr.per_category_strict_acc.strong_negative],
    ['DCM dev 4-class macro-F1 (selection data)', lr.base_dev_macro_f1_4, lr.dev_macro_f1_4],
  ]
  return (
    <Panel title="Ablation: Kannada + Wikipedia sentences as weak neutral (LR)" eyebrow="not deployed · research-only (Dakshina CC BY-SA)" padded={false}>
      <div className="scroll-thin overflow-x-auto"><table className="table-pro ablation-table">
        <thead><tr><th>Measure</th><th>v2 (deployed)</th><th>v2 + Wikipedia neutral</th></tr></thead>
        <tbody>{rows.map(([k, b, w]) => <tr key={k}><td className="text-fog">{k}</td><td className="num">{num(b)}</td><td className="num text-snow">{num(w)}</td></tr>)}</tbody>
      </table></div>
      <div className="px-4 pb-3"><Note>Factual sentences become neutral, but formal and strong opinions collapse to neutral too: the model learns "formal native script = neutral". It also scores lower on the only clean selection data (DCM dev), so it is not used. Fixing factual neutral needs verified native-script training and development data.</Note></div>
    </Panel>
  )
}

function Delta({ d }: { d: { delta_macro_f1: number; ci95: [number, number] } }) {
  const sig = d.ci95[0] > 0 ? 'text-pos' : d.ci95[1] < 0 ? 'text-neg' : 'text-mist'
  return <span className={sig}>{d.delta_macro_f1 >= 0 ? '+' : ''}{d.delta_macro_f1.toFixed(3)} <span className="text-mist">[{d.ci95[0].toFixed(3)}, {d.ci95[1].toFixed(3)}]</span></span>
}

function EvalRow({ m }: { m: ModelInfoV2 }) {
  const e = m.evaluation, s = e.selected
  return (
    <tr>
      <td className="text-fog">{m.language_name} · {m.model_kind === 'logreg' ? 'LR' : 'SVM'}</td>
      <td className="font-mono text-[11px] text-mist">{s ? `${s.config}${s.cues ? '+cues' : ''}${s.aug ? '+translit' : ''} · C=${s.C}` : '—'}</td>
      <td className="num">{num(e.v1_test_rows?.v1.macro_f1)}</td>
      <td className="num text-snow">{num(e.v1_test_rows?.v2.macro_f1)}</td>
      <td className="num">{e.v1_test_rows && <Delta d={e.v1_test_rows.v2_minus_v1} />}</td>
      <td className="num text-mist">{num(e.v1_test_rows?.native_script.v1)} → <span className="text-snow">{num(e.v1_test_rows?.native_script.v2)}</span></td>
      <td className="num">{num(m.test_metrics?.macro_f1)}</td>
      <td className="num">{num(m.test_metrics?.calibration.ece_15bin)}</td>
      <td className="num">{pct(m.test_metrics?.selective.coverage)} <span className="text-mist">(acc {pct(m.test_metrics?.selective.selective_accuracy ?? null)})</span></td>
    </tr>
  )
}

function CandidatePanel({ lr, svm }: { lr: NonNullable<ModelInfoV2['kn_candidate']>; svm: NonNullable<ModelInfoV2['kn_candidate']> }) {
  const [which, setWhich] = useState<'lr' | 'svm'>('lr')
  const c = which === 'lr' ? lr : svm
  const cats = Object.entries(c.per_category_strict_acc).map(([k, v]) => ({ cat: k.replace(/_/g, ' '), v1: v.v1, v2: v.v2 }))
  return (
    <Panel title="Kannada evaluation candidate (357 sentences)" eyebrow="PROVISIONAL · unfrozen until the second annotation" actions={<Segmented size="sm" value={which} onChange={setWhich} options={[{ value: 'lr', label: 'LR' }, { value: 'svm', label: 'SVM' }]} />}>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Strict 3-class macro-F1" value={`${c.v1_strict_3class_macro_f1.toFixed(3)} → ${c.strict_3class.macro_f1.toFixed(3)}`} hint={<>v1 → v2 · Δ <Delta d={c.v2_minus_v1_strict_3class} /></>} />
        <Stat label="Factual neutral called polar" value={`${pct(c.factual_neutral_false_polarity.v1, 0)} → ${pct(c.factual_neutral_false_polarity.v2, 0)}`} hint={`${c.factual_neutral_false_polarity.n} factual / formal neutral sentences`} />
        <Stat label="Mixed recall (v2 only)" value={pct(c.mixed_rows.recall, 0)} hint={`${c.mixed_rows.n} mixed sentences; v1 has no mixed class`} />
        <Stat label="4-class macro-F1 (v2)" value={c.four_class.macro_f1.toFixed(3)} hint={`95% CI [${c.four_class.macro_f1_ci95.join(', ')}] · ECE ${num(c.calibration_4class.ece_15bin)}`} />
      </div>
      <div className="mt-5 h-[300px]">
        <ResponsiveContainer>
          <BarChart data={cats} margin={{ left: -12, right: 8, bottom: 40 }}>
            <CartesianGrid {...chartGrid} /><XAxis dataKey="cat" {...chartAxis} interval={0} angle={-30} textAnchor="end" height={60} /><YAxis domain={[0, 1]} {...chartAxis} />
            <Tooltip {...chartTooltip} formatter={(v: number) => v.toFixed(2)} /><Legend wrapperStyle={{ fontSize: 12 }} verticalAlign="top" />
            <Bar isAnimationActive={false} dataKey="v1" name="v1 strict accuracy" fill="#52525b" barSize={10} /><Bar isAnimationActive={false} dataKey="v2" name="v2 strict accuracy" fill="#a89bff" barSize={10} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <KV rows={[
        ['Lenient 3-class macro-F1 (v2)', num(c.lenient_3class_macro_f1)],
        ['Per script (v1 → v2)', Object.entries(c.per_script_3class_macro_f1).map(([s, v]) => `${s} ${num(v.v1, 2)} → ${num(v.v2, 2)} (n ${v.n})`).join(' · ')],
        ['Abstention on the candidate', `coverage ${pct(c.selective_4class.coverage, 0)}, accuracy on kept ${pct(c.selective_4class.selective_accuracy ?? null, 0)} vs all ${pct(c.selective_4class.full_accuracy, 0)}`],
      ]} />
      <Note>{c.status}. Never used for training, selection, calibration or thresholds.</Note>
    </Panel>
  )
}

// ------------------------------------------------------------------ global features (v2 models)
export function V2GlobalFeatures() {
  const info = useAsync(() => apiV2.info())
  const [id, setId] = useState('kn_logreg')
  const [cls, setCls] = useState<'positive' | 'negative' | 'neutral' | 'mixed'>('mixed')
  const feats = useAsync(() => apiV2.features(id, 20), [id])
  return (
    <Panel title="Global explanation (v2): strongest features per class" actions={info.data && <Select value={id} onChange={setId} options={info.data.models.map((m) => ({ value: m.id, label: `${m.language_name} · ${m.model}` }))} />}>
      <div className="mb-4"><Segmented value={cls} onChange={setCls} options={[{ value: 'positive', label: 'Positive' }, { value: 'neutral', label: 'Neutral' }, { value: 'negative', label: 'Negative' }, { value: 'mixed', label: 'Mixed' }]} /></div>
      {feats.loading ? <Loading /> : feats.error ? <ErrorState error={feats.error} onRetry={feats.reload} /> : feats.data && (
        <div className="grid gap-6 md:grid-cols-2">
          {(['positive', 'negative'] as const).map((dir) => (
            <div key={dir}>
              <div className="eyebrow mb-2">{dir === 'positive' ? `Pushes towards ${cls}` : `Pushes away from ${cls}`}</div>
              <ol className="space-y-1">{feats.data!.features[cls]?.[dir].map((f, i) => (
                <li key={i} className="flex items-center justify-between gap-3 rounded-md bg-white/[0.02] px-3 py-1.5 text-xs">
                  <span className="truncate font-mono text-fog"><span className="mr-2 text-mist">{f.block}</span>“{f.feature}”</span>
                  <span className="font-mono tabular-nums" style={{ color: f.weight >= 0 ? '#34d399' : '#fb7185' }}>{f.weight.toFixed(3)}</span>
                </li>
              ))}</ol>
            </div>
          ))}
        </div>
      )}
      <p className="mt-4 text-[11px] text-mist">Blocks: word / char n-grams, lang (LID features), cue (negation and contrast counts), after (words after the last contrast marker). Weights are not causal claims.</p>
    </Panel>
  )
}

export function V2Panel({ tab }: { tab: string }) {
  if (tab === 'compare') return <V2Compare />
  if (tab === 'batch') return <V2Batch />
  if (tab === 'evaluation') return <V2Evaluation />
  if (tab === 'features') return <V2GlobalFeatures />
  return <V2Analyse />
}
