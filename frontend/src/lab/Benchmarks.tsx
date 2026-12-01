import { Fragment, useMemo, useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Badge, cx, ErrorState, Loading, Panel, pct, Segmented, Select, Tabs, useAsync } from '../components/ui'
import { api2, type LidBenchmarks } from '../lib/api'
import { Analytics } from './Analytics'
import { chartAxis, chartGrid, chartTooltip } from './charts'
import { PageHeader } from './LabLayout'
import { ModelComparison } from './ModelComparison'
import { ConfusionMatrix, KV, Limitations, Note, V2_COLOR, V2_LABEL } from './v2'

const SYS = ['v1.0', 'v1.1', 'langid', 'v2.0'] as const
const SYS_COLOR: Record<string, string> = { 'v1.0': '#f5b14c', 'v1.1': '#c4c4cc', langid: '#52525b', 'v2.0': '#a89bff' }
const SLICE: Record<string, string> = {
  all: 'All test sentences', native_script: 'Native script', mixed_script: 'Mixed script', romanized_all: 'Romanized (all)',
  romanized_clean: 'Romanized, clean labels', romanized_formal_dakshina: 'Romanized formal (Dakshina)', romanized_informal_dcm: 'Romanized informal (DravidianCodeMix)',
  romanized_english_tatoeba: 'English (Tatoeba)', romanized_short_1to3_clean: '1–3 words, clean', romanized_single_word_clean: 'Single word, clean',
  romanized_long_8plus: '8+ words', romanized_primary_only_clean: 'Primary five languages, clean',
}
type Metric = 'accuracy' | 'macro_f1' | 'weighted_f1'
type TabId = 'lid' | 'tokens' | 'selection' | 'sentiment' | 'translit' | 'v1'

export function Benchmarks() {
  const [params, setParams] = useSearchParams()
  const tab = (params.get('tab') ?? 'lid') as TabId
  const b = useAsync(() => api2.lidBenchmarks())
  return (
    <div className="space-y-5">
      <PageHeader eyebrow="Research" title="Model Benchmarking">
        Old and new systems scored by the same code on the same cleaned, leakage-checked test data. Every chart and table is read from experiment output files
        (<code className="text-fog">experiments/results/</code>); nothing is typed in.
      </PageHeader>
      <Tabs value={tab} onChange={(t) => setParams(t === 'lid' ? {} : { tab: t })} tabs={[
        { value: 'lid', label: 'Language ID' }, { value: 'tokens', label: 'Tokens & words' }, { value: 'selection', label: 'Model selection' },
        { value: 'sentiment', label: 'Sentiment' }, { value: 'translit', label: 'Transliteration' }, { value: 'v1', label: 'v1 historical' }]} />
      {['lid', 'tokens', 'selection'].includes(tab) && (b.loading ? <Panel><Loading rows={8} /></Panel> : b.error ? <ErrorState error={b.error} onRetry={b.reload} /> : (
        tab === 'lid' ? <LidTab d={b.data!} /> : tab === 'tokens' ? <TokensTab d={b.data!} /> : <SelectionTab d={b.data!} />
      ))}
      {tab === 'sentiment' && <SentimentTab />}
      {tab === 'translit' && <TranslitTab />}
      {tab === 'v1' && <Analytics embedded />}
    </div>
  )
}

function LidTab({ d }: { d: LidBenchmarks }) {
  const available = SYS.filter((s) => d.sentence_slices.all?.[s])
  const [systems, setSystems] = useState<string[]>(available.filter((s) => s !== 'v1.0'))
  const [metric, setMetric] = useState<Metric>('macro_f1')
  const [slice, setSlice] = useState('romanized_clean')
  const [cmSys, setCmSys] = useState('v2.0')
  const chart = Object.entries(d.sentence_slices).map(([sl, v]) => ({ slice: SLICE[sl] ?? sl, ...Object.fromEntries(systems.map((s) => [s, v[s]?.[metric] ?? null])) }))
  const pcAll = (d as unknown as { per_class?: Record<string, Record<string, Record<string, { precision: number; recall: number; f1: number; support: number }>>> }).per_class
  const pcSlices = pcAll ? Object.keys(pcAll['v2.0'] ?? {}) : []
  const pcSlice = pcSlices.includes(slice) ? slice : 'romanized_clean'
  const cmSlices = Object.keys(d.confusion_matrices[cmSys] ?? {})
  const cm = d.confusion_matrices[cmSys]?.[cmSlices.includes(slice) ? slice : 'romanized_clean']
  const cal = d.calibration_reliability
  const reliability = (cal['v2.0']?.reliability ?? []).map((x, i) => ({ bin: x.bin, ideal: x.mean_conf, 'v2.0': x.accuracy, 'v1.1': cal['v1.1']?.reliability[i]?.accuracy ?? null }))
  const lat = d['latency_v2.0']
  const sel = d.sentence_slices[slice] ?? {}
  return (
    <div className="space-y-5">
      <section className="panel flex flex-wrap items-end gap-4 rounded-lg px-4 py-3">
        <div className="flex flex-col gap-1"><span className="eyebrow">Systems</span>
          <div className="flex flex-wrap gap-1.5">{available.map((s) => {
            const on = systems.includes(s)
            return <button key={s} aria-pressed={on} onClick={() => setSystems(on ? systems.filter((x) => x !== s) : [...systems, s])}
              className={cx('focus-ring inline-flex h-7 items-center gap-1.5 rounded-md border px-2 text-[12px]', on ? 'border-line-strong bg-ink-800 text-snow' : 'border-line text-mist hover:text-fog')}>
              <span className="size-2 rounded-sm" style={{ background: on ? SYS_COLOR[s] : '#3f3f46' }} />{s}</button>
          })}</div></div>
        <Select label="Test slice" value={slice} onChange={setSlice} options={Object.keys(d.sentence_slices).map((k) => ({ value: k, label: `${SLICE[k] ?? k} (${(d.sentence_slices[k]['v2.0'] ?? d.sentence_slices[k]['v1.1'])?.n.toLocaleString()})` }))} />
        <div className="flex flex-col gap-1"><span className="eyebrow">Metric</span><Segmented size="sm" value={metric} onChange={setMetric} options={[{ value: 'macro_f1', label: 'Macro-F1' }, { value: 'accuracy', label: 'Accuracy' }, { value: 'weighted_f1', label: 'Weighted-F1' }]} /></div>
        <div className="ml-auto text-[11.5px] text-mist">Test split: {d.test_set_sizes.sentences.toLocaleString()} sentences · label space {d.label_space.join(', ')}</div>
      </section>

      <div className="flex flex-wrap overflow-hidden rounded-lg border border-line bg-ink-850">
        {systems.filter((s) => sel[s]).map((s) => {
          const m = sel[s]
          return (
            <div key={s} className="min-w-[230px] flex-1 border-b border-r border-line px-4 py-3 last:border-r-0">
              <div className="flex items-center justify-between"><span className="eyebrow flex items-center gap-1.5"><span className="size-2 rounded-sm" style={{ background: SYS_COLOR[s] }} />{s}</span><span className="text-[11px] text-mist">{SLICE[slice]}</span></div>
              <div className="num mt-1.5 text-[22px] text-snow">{m[metric]?.toFixed(metric === 'accuracy' ? 4 : 3)}</div>
              <div className="mt-1 text-[11px] text-mist">acc {pct(m.accuracy, 2)}{m.accuracy_ci95 ? ` [${pct(m.accuracy_ci95[0])}–${pct(m.accuracy_ci95[1])}]` : ''}{m.ece != null ? ` · ECE ${m.ece.toFixed(4)}` : ''}</div>
              {s === 'v2.0' && m.flagged_share != null && <div className="mt-0.5 text-[11px] text-violet-soft">abstains {pct(m.flagged_share)} · accepted {pct(m.accuracy_unflagged ?? null)}</div>}
            </div>
          )
        })}
      </div>

      <Panel title="Results across slices" eyebrow={metric.replace('_', '-')}>
        <div className="h-[400px]">
          <ResponsiveContainer>
            <BarChart data={chart} layout="vertical" margin={{ left: 4, right: 16 }} barGap={1}>
              <CartesianGrid {...chartGrid} horizontal={false} vertical />
              <XAxis type="number" domain={[0, 1]} {...chartAxis} tickFormatter={(v) => `${Math.round(v * 100)}`} />
              <YAxis type="category" dataKey="slice" width={210} {...chartAxis} />
              <Tooltip {...chartTooltip} formatter={(v: number) => (v == null ? '—' : v.toFixed(4))} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              {systems.map((s) => <Bar isAnimationActive={false} key={s} dataKey={s} fill={SYS_COLOR[s]} radius={[0, 2, 2, 0]} barSize={5} />)}
            </BarChart>
          </ResponsiveContainer>
        </div>
        <Note>v2.0 counts its best guess even when it abstains (forced accuracy). langid.py cannot output romanized Indic languages, so it scores near zero on romanized slices.</Note>
      </Panel>

      <div className="grid gap-5 2xl:grid-cols-2">
        <Panel title="Per-class precision, recall, F1" eyebrow={SLICE[pcSlice]} padded={false}>
          {pcAll ? (
            <div className="scroll-thin overflow-x-auto">
              <table className="table-pro">
                <thead><tr><th>Class</th>{systems.filter((s) => pcAll[s]?.[pcSlice]).map((s) => <th key={s} colSpan={3} className="text-center">{s} · P / R / F1</th>)}<th>Support</th></tr></thead>
                <tbody>{d.label_space.map((c) => {
                  const any = systems.map((s) => pcAll[s]?.[pcSlice]?.[c]).find(Boolean)
                  if (!any) return null
                  return (
                    <tr key={c}><td><span style={{ color: V2_COLOR[c] }}>{V2_LABEL[c]}</span></td>
                      {systems.filter((s) => pcAll[s]?.[pcSlice]).map((s) => { const r = pcAll[s][pcSlice][c]; return r ? <Fragment key={s}><td className="num text-fog">{r.precision.toFixed(3)}</td><td className="num text-fog">{r.recall.toFixed(3)}</td><td className="num text-snow">{r.f1.toFixed(3)}</td></Fragment> : <td key={s} colSpan={3} /> })}
                      <td className="num text-mist">{any.support.toLocaleString()}</td></tr>
                  )
                })}</tbody>
              </table>
            </div>
          ) : <div className="p-4"><Note>No per-class data in the report.</Note></div>}
          {!pcSlices.includes(slice) && <div className="px-4 pb-3"><Note>Per-class tables exist for: {pcSlices.map((s) => SLICE[s]).join(', ')}.</Note></div>}
        </Panel>
        <Panel title="Confusion matrix" actions={<Segmented size="sm" value={cmSys} onChange={setCmSys} options={available.filter((s) => d.confusion_matrices[s]).map((s) => ({ value: s, label: s }))} />}>
          {cm ? <ConfusionMatrix rows={cm.rows_gold} cols={cm.cols_pred} matrix={cm.matrix} /> : <Note>No matrix for this system.</Note>}
          <Note>Matrices exist for: {cmSlices.map((s) => SLICE[s]).join(', ')}. Shown: {SLICE[cmSlices.includes(slice) ? slice : 'romanized_clean']}. Hover a cell for its share of the gold class.</Note>
        </Panel>
      </div>

      <div className="grid gap-5 xl:grid-cols-[1.4fr_1fr]">
        <Panel title="Calibration" eyebrow={`ECE · v2.0 ${cal['v2.0']?.ece?.toFixed(4) ?? '—'} · v1.1 ${cal['v1.1']?.ece?.toFixed(4) ?? '—'}`}>
          <div className="h-[240px]">
            <ResponsiveContainer>
              <LineChart data={reliability} margin={{ right: 12 }}>
                <CartesianGrid {...chartGrid} /><XAxis dataKey="bin" {...chartAxis} /><YAxis domain={[0, 1]} {...chartAxis} />
                <Tooltip {...chartTooltip} formatter={(v: number) => (v == null ? '—' : pct(v, 1))} /><Legend wrapperStyle={{ fontSize: 11 }} />
                <Line isAnimationActive={false} dataKey="ideal" stroke="#52525b" strokeDasharray="4 4" dot={false} name="perfect calibration" />
                <Line isAnimationActive={false} dataKey="v2.0" stroke={SYS_COLOR['v2.0']} strokeWidth={2} dot={{ r: 2 }} name="v2.0 accuracy" />
                <Line isAnimationActive={false} dataKey="v1.1" stroke={SYS_COLOR['v1.1']} dot={{ r: 2 }} name="v1.1 accuracy" />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <Note>Romanized clean slice. Accuracy per confidence bin; v2.0 is temperature-scaled on validation data, v1.1 is raw softmax.</Note>
        </Panel>
        <Panel title="Inference latency" eyebrow="LID v2.0 · CPU">
          {lat ? (
            <div className="space-y-3">
              <div className="grid grid-cols-3 gap-3">
                <div><div className="eyebrow">p50</div><div className="num mt-1 text-[20px] text-snow">{lat.single_request_ms_p50} ms</div></div>
                <div><div className="eyebrow">p95</div><div className="num mt-1 text-[20px] text-snow">{lat.single_request_ms_p95} ms</div></div>
                <div><div className="eyebrow">batch</div><div className="num mt-1 text-[20px] text-snow">{lat.batch_ms_per_text} ms</div></div>
              </div>
              <KV rows={[['Measured', `${lat.single_n} single requests · batch of ${lat.batch_size}`], ['Scope', String(lat.note)]]} />
              <Note>Measured before a later optimisation that removed a duplicate sentence-model call per request, so single-request latency is overstated.</Note>
            </div>
          ) : <Note>No latency file.</Note>}
        </Panel>
      </div>
      <Limitations title="Reading these results" items={d.notes} />
    </div>
  )
}

function TokensTab({ d }: { d: LidBenchmarks }) {
  const systems = SYS.filter((s) => d.other_tests[s])
  const sw = d.short_windows_augmented as unknown as Record<string, { accuracy: number; macro_f1: number; calibration?: { ece: number } }> & { by_window_length: Record<string, Record<string, number>>; note: string }
  const tok = (s: string) => d.other_tests[s]?.tokens_synthetic_codemix as { accuracy: number; macro_f1: number; cmi_mean_abs_error: number; n: number } | undefined
  const sv = (s: string) => d.other_tests[s]?.spelling_variants as { accuracy: number; macro_f1: number; accuracy_when_parent_correct: number } | undefined
  const w = (s: string) => (d.other_tests[s]?.words as Record<string, { n: number; accuracy: number; macro_f1: number }> | undefined)?.single_label_human_attested
  return (
    <div className="space-y-5">
      <div className="grid gap-5 xl:grid-cols-2">
        <Panel title="Synthetic code-mixed tokens" eyebrow="token level · gold by construction" padded={false}>
          <div className="scroll-thin overflow-x-auto"><table className="table-pro"><thead><tr><th>System</th><th>Tokens</th><th>Accuracy</th><th>Macro-F1</th><th>CMI abs. error</th></tr></thead>
            <tbody>{systems.filter((s) => tok(s)).map((s) => <tr key={s}><td><span className="inline-flex items-center gap-1.5"><span className="size-2 rounded-sm" style={{ background: SYS_COLOR[s] }} />{s}</span></td><td className="num text-mist">{tok(s)!.n.toLocaleString()}</td><td className="num text-snow">{pct(tok(s)!.accuracy)}</td><td className="num text-snow">{tok(s)!.macro_f1.toFixed(3)}</td><td className="num text-fog">{tok(s)!.cmi_mean_abs_error}</td></tr>)}</tbody></table></div>
          <div className="px-4 pb-3"><Note>v1.1’s decoder was tuned on sentences built the same way from the same test sentences, which favours it. Because v2.0’s tagger is still clearly below v1.1, the application’s default token tagger is v1.1 (chosen after seeing these results).</Note></div>
        </Panel>
        <Panel title="Isolated words & spelling variants" padded={false}>
          <div className="scroll-thin overflow-x-auto"><table className="table-pro"><thead><tr><th>System</th><th>Words acc.</th><th>Words macro-F1</th><th>Variants acc.</th><th>Variants, parent correct</th></tr></thead>
            <tbody>{systems.map((s) => <tr key={s}><td><span className="inline-flex items-center gap-1.5"><span className="size-2 rounded-sm" style={{ background: SYS_COLOR[s] }} />{s}</span></td><td className="num text-snow">{pct(w(s)?.accuracy)}</td><td className="num text-fog">{w(s)?.macro_f1?.toFixed(3) ?? '—'}</td><td className="num text-snow">{pct(sv(s)?.accuracy)}</td><td className="num text-fog">{pct(sv(s)?.accuracy_when_parent_correct)}</td></tr>)}</tbody></table></div>
          <div className="px-4 pb-3"><Note>Words: human-attested, single-label held-out strings. Variants: 2,000 rule-perturbed test sentences (augmented).</Note></div>
        </Panel>
      </div>
      <Panel title="Short inputs: augmented 1–3-word windows" padded={false}>
        <div className="scroll-thin overflow-x-auto"><table className="table-pro"><thead><tr><th>Words</th><th>n</th><th>v1.1 acc.</th><th>v2.0 acc.</th><th>v2.0 coverage</th><th>v2.0 acc. on accepted</th></tr></thead>
          <tbody>{Object.entries(sw.by_window_length).map(([k, v]) => <tr key={k}><td className="num text-fog">{k}</td><td className="num text-mist">{v.n.toLocaleString()}</td><td className="num text-snow">{pct(v['v1.1_accuracy'])}</td><td className="num text-snow">{pct(v['v2.0_accuracy'])}</td><td className="num text-violet-soft">{pct(v['v2.0_coverage'])}</td><td className="num text-violet-soft">{pct(v['v2.0_accuracy_accepted'])}</td></tr>)}</tbody></table></div>
        <div className="px-4 pb-3"><Note>{sw.note} v2.0 was trained on windows cut the same way from training sentences, which favours it on this set.</Note></div>
      </Panel>
    </div>
  )
}

function SelectionTab({ d }: { d: LidBenchmarks }) {
  const grid = Object.values(d.model_selection.benchmark_grid_validation).sort((a, b) => b.selection_score - a.selection_score)
  const ab = d.model_selection.short_text_ablation?.variants
  const lam = d.model_selection.context_lambda
  const chart = grid.map((g) => ({ name: `${g.feature} · ${g.classifier.replace('complement_nb', 'CNB').replace('linear_svm', 'SVM').replace('logreg', 'LR')}`, sentences: g.val_real_macro_f1, short: g.val_windows_macro_f1 }))
  return (
    <div className="space-y-5">
      <Panel title="Feature × classifier benchmark" eyebrow={d.model_selection.selection_rule}>
        <div className="h-[360px]">
          <ResponsiveContainer>
            <BarChart data={chart} layout="vertical" margin={{ left: 4, right: 16 }}>
              <CartesianGrid {...chartGrid} horizontal={false} vertical /><XAxis type="number" domain={[0.6, 1]} {...chartAxis} /><YAxis type="category" dataKey="name" width={190} {...chartAxis} />
              <Tooltip {...chartTooltip} formatter={(v: number) => v.toFixed(4)} /><Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar isAnimationActive={false} dataKey="sentences" name="val macro-F1 · sentences" fill="#93a4ff" barSize={5} radius={[0, 2, 2, 0]} />
              <Bar isAnimationActive={false} dataKey="short" name="val macro-F1 · short windows" fill="#a89bff" barSize={5} radius={[0, 2, 2, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Panel>
      <Panel padded={false} title="Grid (validation only)">
        <div className="scroll-thin overflow-x-auto"><table className="table-pro">
          <thead><tr>{['Features', 'Classifier', '# features', 'val mF1 sentences', 'val mF1 short', 'Selection score', 'Fit (s)', 'ms / 1k'].map((h) => <th key={h}>{h}</th>)}</tr></thead>
          <tbody>{grid.map((g, i) => <tr key={g.feature + g.classifier}><td className={i === 0 ? 'text-violet-soft' : 'text-fog'}>{g.feature}{i === 0 && <Badge tone="violet" className="ml-2">selected</Badge>}</td><td className="text-fog">{g.classifier}</td><td className="num text-mist">{g.n_features.toLocaleString()}</td><td className="num text-snow">{g.val_real_macro_f1.toFixed(4)}</td><td className="num text-snow">{g.val_windows_macro_f1.toFixed(4)}</td><td className="num text-snow">{g.selection_score.toFixed(4)}</td><td className="num text-mist">{g.fit_seconds}</td><td className="num text-mist">{g.predict_ms_per_1k}</td></tr>)}</tbody>
        </table></div>
        <div className="px-4 pb-3"><Note>char25 / char26 = word-bounded character 2–5 / 2–6-grams; word12 = word 1–2-grams; “+” = concatenated TF-IDF blocks (feature fusion).</Note></div>
      </Panel>
      <div className="grid gap-5 xl:grid-cols-2">
        {ab && <Panel title="Short-text strategy ablation" eyebrow="selected configuration · validation macro-F1" padded={false}>
          <div className="scroll-thin overflow-x-auto"><table className="table-pro"><thead><tr><th>Training data</th><th>Rows</th><th>Sentences</th><th>Real 1–3 words</th><th>Short windows</th></tr></thead>
            <tbody>{Object.entries(ab).map(([k, v]) => { const g = (x: string) => (v[x] as { macro_f1: number } | undefined)?.macro_f1?.toFixed(4) ?? '—'; return <tr key={k}><td className="text-fog">{k}</td><td className="num text-mist">{(v.train_rows as number).toLocaleString()}</td><td className="num text-snow">{g('val_real')}</td><td className="num text-snow">{g('val_real_short_1to3')}</td><td className="num text-snow">{g('val_windows')}</td></tr> })}</tbody></table></div>
        </Panel>}
        {lam && <Panel title="Token context weights" eyebrow={`selected λ = ${lam.selected_lambda} · β = ${(lam as unknown as { selected_beta?: number }).selected_beta ?? '—'}`}>
          <div className="scroll-thin grid max-h-[260px] grid-cols-2 gap-x-6 gap-y-0.5 overflow-y-auto sm:grid-cols-3">
            {Object.entries(lam.grid).map(([k, v]) => <div key={k} className="flex justify-between text-[11.5px]"><span className="num text-mist">{k.replace('lambda=', 'λ ').replace(',beta=', ' β ')}</span><span className="num text-fog">{v.token_macro_f1.toFixed(3)}</span></div>)}
          </div>
          <Note>Token macro-F1 on a synthetic validation code-mix set.</Note>
        </Panel>}
      </div>
    </div>
  )
}

function SentimentTab() {
  const r = useAsync(() => api2.research())
  const routing = r.data?.sentiment_routing
  const rows = useMemo(() => routing ? Object.entries(routing.models).map(([k, v]) => ({ model: k, oracle: v.oracle.pooled.macro_f1, 'LID v1.1': v.lid_v1.pooled.macro_f1, 'LID v2.0': v.lid_v2.pooled.macro_f1 })) : [], [routing])
  return (
    <div className="space-y-5">
      {routing && (
        <Panel title="End-to-end sentiment by language router" eyebrow={`${routing.n_test.toLocaleString()} DravidianCodeMix test comments · macro-F1`}>
          <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
            <div className="h-[220px]"><ResponsiveContainer><BarChart data={rows} margin={{ right: 12 }}><CartesianGrid {...chartGrid} /><XAxis dataKey="model" {...chartAxis} /><YAxis domain={[0.6, 0.7]} {...chartAxis} /><Tooltip {...chartTooltip} formatter={(v: number) => v.toFixed(4)} /><Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar isAnimationActive={false} dataKey="oracle" fill="#52525b" barSize={14} /><Bar isAnimationActive={false} dataKey="LID v1.1" fill="#c4c4cc" barSize={14} /><Bar isAnimationActive={false} dataKey="LID v2.0" fill="#a89bff" barSize={14} /></BarChart></ResponsiveContainer></div>
            <div className="space-y-2 text-[12.5px]">
              <KV rows={[['Routing accuracy', <span className="num text-snow">v1.1 {pct(routing.routing_accuracy_v1)} · v2.0 {pct(routing.routing_accuracy_v2)}</span>],
                ...(['kn', 'ta', 'ml'] as const).map((l) => [V2_LABEL[l], <span className="num">v1.1 {pct(routing.routing_accuracy_v1_by_language[l])} · v2.0 {pct(routing.routing_accuracy_v2_by_language[l])}</span>] as [string, ReactNode])]} />
              <Note>{routing.notes.join(' ')} The default router therefore stays LID v1.1.</Note>
            </div>
          </div>
        </Panel>
      )}
      <ModelComparison embedded />
    </div>
  )
}

function TranslitTab() {
  const r = useAsync(() => api2.research())
  if (r.loading) return <Panel><Loading /></Panel>
  if (r.error) return <ErrorState error={r.error} onRetry={r.reload} />
  const t = Object.entries(r.data!.transliteration)
  const chart = t.map(([l, v]) => ({ lang: V2_LABEL[l], 'top-1': v.dakshina_test.top1_accuracy, 'top-5': v.dakshina_test.top5_accuracy, 'Aksharantar top-1': v.aksharantar_test_sample?.top1_accuracy ?? null }))
  return (
    <div className="grid gap-5 xl:grid-cols-[1fr_1fr]">
      <Panel title="Accuracy on unseen native words">
        <div className="h-[260px]"><ResponsiveContainer><BarChart data={chart} margin={{ right: 12 }}><CartesianGrid {...chartGrid} /><XAxis dataKey="lang" {...chartAxis} /><YAxis domain={[0, 1]} {...chartAxis} tickFormatter={(v) => `${Math.round(v * 100)}%`} /><Tooltip {...chartTooltip} formatter={(v: number) => pct(v, 1)} /><Legend wrapperStyle={{ fontSize: 11 }} />
          <Bar isAnimationActive={false} dataKey="top-1" fill="#a89bff" barSize={16} /><Bar isAnimationActive={false} dataKey="top-5" fill="#93a4ff" barSize={16} /><Bar isAnimationActive={false} dataKey="Aksharantar top-1" fill="#52525b" barSize={16} /></BarChart></ResponsiveContainer></div>
      </Panel>
      <Panel title="Per language" padded={false}>
        <div className="scroll-thin overflow-x-auto"><table className="table-pro"><thead><tr><th>Language</th><th>Test words</th><th>Top-1</th><th>Top-5</th><th>CER</th><th>LM weight</th><th>ms / word</th></tr></thead>
          <tbody>{t.map(([l, v]) => <tr key={l}><td className="text-fog">{V2_LABEL[l]}</td><td className="num text-mist">{v.dakshina_test.n_inputs.toLocaleString()}</td><td className="num text-snow">{pct(v.dakshina_test.top1_accuracy)}</td><td className="num text-snow">{pct(v.dakshina_test.top5_accuracy)}</td><td className="num text-fog">{v.dakshina_test.cer_top1.toFixed(3)}</td><td className="num text-mist">{v.selected_lm_weight}</td><td className="num text-mist">{v.dakshina_test.ms_per_word}</td></tr>)}</tbody></table></div>
        <div className="px-4 pb-3"><Note>Dakshina test lexicons (native words disjoint from training). Aksharantar: 2,000-word sample of its test split, excluding words in the Dakshina training lexicon. LM weight chosen on the dev lexicon.</Note></div>
      </Panel>
    </div>
  )
}
