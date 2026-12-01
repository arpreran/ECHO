import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { ErrorState, Loading, Panel, pct, Segmented, useAsync } from '../components/ui'
import { api2 } from '../lib/api'
import { chartAxis, chartGrid, chartTooltip, SERIES } from './charts'
import { PageHeader } from './LabLayout'
import { ConfusionMatrix, Limitations, Note } from './v2'

const SYS_COLOR: Record<string, string> = { 'v1.0': SERIES[3], 'v1.1': SERIES[1], langid: '#64748b', 'v2.0': SERIES[0] }
const SLICE_NAME: Record<string, string> = {
  all: 'All test sentences', native_script: 'Native script', mixed_script: 'Mixed script', romanized_all: 'Romanized (all)',
  romanized_clean: 'Romanized (clean labels)', romanized_formal_dakshina: 'Romanized formal (Dakshina)', romanized_informal_dcm: 'Romanized informal (DravidianCodeMix)',
  romanized_english_tatoeba: 'English (Tatoeba)', romanized_short_1to3_clean: 'Short: 1–3 words (clean)', romanized_single_word_clean: 'Single word (clean)',
  romanized_long_8plus: 'Long: 8+ words', romanized_primary_only_clean: 'Primary 5 languages only (clean)',
}

export function Benchmarks() {
  const b = useAsync(() => api2.lidBenchmarks())
  const r = useAsync(() => api2.research())
  const [metric, setMetric] = useState<'accuracy' | 'macro_f1'>('macro_f1')
  const [cmSys, setCmSys] = useState('v2.0')
  const [cmSlice, setCmSlice] = useState('romanized_clean')
  if (b.loading) return <Loading />
  if (b.error) return <ErrorState error={b.error} onRetry={b.reload} />
  const d = b.data!
  const systems = ['v1.0', 'v1.1', 'langid', 'v2.0'].filter((s) => d.sentence_slices.all?.[s])
  const chart = Object.entries(d.sentence_slices).map(([sl, v]) => ({ slice: SLICE_NAME[sl] ?? sl, ...Object.fromEntries(systems.map((s) => [s, v[s]?.[metric] ?? null])) }))
  const grid = Object.values(d.model_selection.benchmark_grid_validation).sort((a, b2) => b2.selection_score - a.selection_score)
  const cal = d.calibration_reliability
  const reliability = (cal['v2.0']?.reliability ?? []).map((x, i) => ({ bin: x.bin, 'v2.0': x.accuracy, 'v2.0 conf': x.mean_conf, 'v1.1': cal['v1.1']?.reliability[i]?.accuracy ?? null, ideal: x.mean_conf }))
  const sw = d.short_windows_augmented as unknown as Record<string, { accuracy: number; macro_f1: number; calibration?: { ece: number } }> & { by_window_length: Record<string, Record<string, number>>; note: string }
  const ab = d.model_selection.short_text_ablation?.variants
  const lam = d.model_selection.context_lambda
  const tok = (s: string) => d.other_tests[s]?.tokens_synthetic_codemix as { accuracy: number; macro_f1: number; cmi_mean_abs_error: number; n: number } | undefined
  const sv = (s: string) => d.other_tests[s]?.spelling_variants as { accuracy: number; macro_f1: number; accuracy_when_parent_correct: number } | undefined
  const cm = d.confusion_matrices[cmSys]?.[cmSlice]
  return (
    <div>
      <PageHeader eyebrow="Module 13 · LID benchmarking" title="Model Benchmarking">
        All systems scored by the same code on the same cleaned, leakage-checked test split ({d.test_set_sizes.sentences.toLocaleString()} sentences) in the six-class
        label space. Every number on this page is read from <code>experiments/results/lid_v2/comparison_report.json</code>, which is generated from prediction files.
      </PageHeader>

      <Panel title="Sentence-level results by slice" actions={<Segmented value={metric} onChange={setMetric} options={[{ value: 'macro_f1', label: 'Macro-F1' }, { value: 'accuracy', label: 'Accuracy' }]} />}>
        <div className="h-[420px]">
          <ResponsiveContainer>
            <BarChart data={chart} layout="vertical" margin={{ left: 10, right: 20 }}>
              <CartesianGrid {...chartGrid} horizontal={false} vertical />
              <XAxis type="number" domain={[0, 1]} {...chartAxis} tickFormatter={(v) => `${Math.round(v * 100)}%`} />
              <YAxis type="category" dataKey="slice" width={220} {...chartAxis} />
              <Tooltip {...chartTooltip} formatter={(v: number) => pct(v, 2)} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              {systems.map((s) => <Bar key={s} dataKey={s} fill={SYS_COLOR[s]} radius={[0, 3, 3, 0]} barSize={6} />)}
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="scroll-thin mt-4 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-mist"><tr><th className="px-2 py-1">Slice</th><th className="px-2 py-1">n</th>{systems.map((s) => <th key={s} className="px-2 py-1" colSpan={1}>{s} acc / mF1 / ECE</th>)}<th className="px-2 py-1">v2.0 abstains · acc. accepted</th></tr></thead>
            <tbody>{Object.entries(d.sentence_slices).map(([sl, v]) => (
              <tr key={sl} className="border-t border-line/60"><td className="px-2 py-1 text-fog">{SLICE_NAME[sl] ?? sl}</td><td className="px-2 py-1 tabular-nums text-mist">{v['v2.0']?.n?.toLocaleString() ?? v['v1.1']?.n?.toLocaleString()}</td>
                {systems.map((s) => <td key={s} className="px-2 py-1 tabular-nums text-white" title={v[s]?.accuracy_ci95 ? `95% CI acc ${v[s].accuracy_ci95!.map((x) => pct(x, 1)).join('–')}` : ''}>{v[s] ? `${pct(v[s].accuracy)} / ${v[s].macro_f1.toFixed(3)}${v[s].ece != null ? ` / ${v[s].ece!.toFixed(3)}` : ''}` : '—'}</td>)}
                <td className="px-2 py-1 tabular-nums text-cyan-300">{v['v2.0']?.flagged_share != null ? `${pct(v['v2.0'].flagged_share)} · ${pct(v['v2.0'].accuracy_unflagged ?? null)}` : '—'}</td></tr>
            ))}</tbody>
          </table>
        </div>
        <Note>Hover a cell for the 95% bootstrap CI of accuracy (main slices). v2.0 accuracy counts its best guess even when it abstains; the last column shows how often it abstains and its accuracy on the inputs it accepts. v1’s “uncertain” is its own fixed 0.6 rule.</Note>
      </Panel>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Panel title="Short inputs (augmented windows)" eyebrow="1–3-word windows cut from test sentences">
          <div className="grid grid-cols-2 gap-3 text-sm">
            {(['v1.1', 'v2.0'] as const).map((s) => sw[s] && <div key={s} className="rounded-xl border border-line p-3"><div className="eyebrow">{s}</div><div className="mt-1 text-white">acc {pct(sw[s].accuracy)} · mF1 {sw[s].macro_f1.toFixed(3)}</div><div className="text-xs text-mist">ECE {sw[s].calibration?.ece?.toFixed(3) ?? '—'}</div></div>)}
          </div>
          <table className="mt-3 w-full text-left text-xs"><thead className="text-mist"><tr><th className="px-2 py-1">Words</th><th>n</th><th>v1.1 acc</th><th>v2.0 acc</th><th>v2.0 coverage</th><th>v2.0 acc accepted</th></tr></thead>
            <tbody>{Object.entries(sw.by_window_length).map(([k, v]) => <tr key={k} className="border-t border-line/60 tabular-nums"><td className="px-2 py-1 text-fog">{k}</td><td className="text-mist">{v.n.toLocaleString()}</td><td className="text-white">{pct(v['v1.1_accuracy'])}</td><td className="text-white">{pct(v['v2.0_accuracy'])}</td><td className="text-cyan-300">{pct(v['v2.0_coverage'])}</td><td className="text-cyan-300">{pct(v['v2.0_accuracy_accepted'])}</td></tr>)}</tbody></table>
          <Note>{sw.note}</Note>
        </Panel>
        <Panel title="Calibration (romanized clean test)" eyebrow={`ECE v2.0 ${cal['v2.0']?.ece?.toFixed(4) ?? '—'} · v1.1 ${cal['v1.1']?.ece?.toFixed(4) ?? '—'}`}>
          <div className="h-[240px]">
            <ResponsiveContainer>
              <LineChart data={reliability}>
                <CartesianGrid {...chartGrid} /><XAxis dataKey="bin" {...chartAxis} /><YAxis domain={[0, 1]} {...chartAxis} />
                <Tooltip {...chartTooltip} formatter={(v: number) => pct(v, 1)} /><Legend wrapperStyle={{ fontSize: 11 }} />
                <Line dataKey="ideal" stroke="#64748b" strokeDasharray="4 4" dot={false} name="perfect calibration (mean conf.)" />
                <Line dataKey="v2.0" stroke={SYS_COLOR['v2.0']} name="v2.0 accuracy" /><Line dataKey="v1.1" stroke={SYS_COLOR['v1.1']} name="v1.1 accuracy" />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <Note>Reliability: accuracy of predictions grouped by confidence bin (bins with no predictions are omitted for that system). v2.0 probabilities are temperature-scaled on validation data; v1.1 shows raw softmax.</Note>
        </Panel>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Panel title="Token level (synthetic code-mixed test)" eyebrow={`${tok('v2.0')?.n?.toLocaleString() ?? ''} tokens`}>
          <table className="w-full text-left text-xs"><thead className="text-mist"><tr><th className="px-2 py-1">System</th><th>Accuracy</th><th>Macro-F1</th><th>CMI abs. error</th></tr></thead>
            <tbody>{systems.filter((s) => tok(s)).map((s) => <tr key={s} className="border-t border-line/60 tabular-nums"><td className="px-2 py-1 text-fog">{s}</td><td className="text-white">{pct(tok(s)!.accuracy)}</td><td className="text-white">{tok(s)!.macro_f1.toFixed(3)}</td><td className="text-white">{tok(s)!.cmi_mean_abs_error}</td></tr>)}</tbody></table>
          <Note>SYNTHETIC: Dakshina test sentences with ~30% of words replaced by held-out English words. v1.1’s decoder thresholds were tuned on sentences built the same way from the same test sentences, which favours v1.1; v2.0’s context weight was chosen on a separate validation set.</Note>
        </Panel>
        <Panel title="Unseen spelling variants (augmented)">
          <table className="w-full text-left text-xs"><thead className="text-mist"><tr><th className="px-2 py-1">System</th><th>Accuracy</th><th>Macro-F1</th><th>Acc. when parent correct</th></tr></thead>
            <tbody>{systems.filter((s) => sv(s)).map((s) => <tr key={s} className="border-t border-line/60 tabular-nums"><td className="px-2 py-1 text-fog">{s}</td><td className="text-white">{pct(sv(s)!.accuracy)}</td><td className="text-white">{sv(s)!.macro_f1.toFixed(3)}</td><td className="text-white">{pct(sv(s)!.accuracy_when_parent_correct)}</td></tr>)}</tbody></table>
          <Note>2,000 rule-perturbed variants of test sentences (vowel length, doubling, letter swaps), 400 per primary language.</Note>
        </Panel>
      </div>

      <Panel className="mt-6" title="Confusion matrix" actions={<div className="flex flex-wrap gap-2"><Segmented value={cmSys} onChange={setCmSys} options={systems.map((s) => ({ value: s, label: s }))} /><Segmented value={cmSlice} onChange={setCmSlice} options={[{ value: 'romanized_clean', label: 'Romanized' }, { value: 'romanized_short_1to3_clean', label: 'Short' }, { value: 'native_script', label: 'Native' }]} /></div>}>
        {cm ? <ConfusionMatrix rows={cm.rows_gold} cols={cm.cols_pred} matrix={cm.matrix} /> : <Note>No matrix for this system and slice.</Note>}
      </Panel>

      <Panel className="mt-6" title="Model selection (validation data only)" eyebrow={d.model_selection.selection_rule}>
        <div className="scroll-thin overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-mist"><tr>{['Features', 'Classifier', '# features', 'val mF1 sentences', 'val mF1 short windows', 'Selection score', 'Fit (s)', 'ms / 1k texts'].map((h) => <th key={h} className="px-2 py-1">{h}</th>)}</tr></thead>
            <tbody>{grid.map((g, i) => (
              <tr key={`${g.feature}${g.classifier}`} className={`border-t border-line/60 tabular-nums ${i === 0 ? 'text-cyan-300' : 'text-fog'}`}>
                <td className="px-2 py-1">{g.feature}</td><td className="px-2 py-1">{g.classifier}</td><td className="px-2 py-1">{g.n_features.toLocaleString()}</td>
                <td className="px-2 py-1">{g.val_real_macro_f1.toFixed(4)}</td><td className="px-2 py-1">{g.val_windows_macro_f1.toFixed(4)}</td><td className="px-2 py-1">{g.selection_score.toFixed(4)}</td>
                <td className="px-2 py-1">{g.fit_seconds}</td><td className="px-2 py-1">{g.predict_ms_per_1k}</td></tr>
            ))}</tbody>
          </table>
        </div>
        <Note>char25 / char26 = word-bounded character 2–5 / 2–6-grams; word12 = word uni+bigrams; “+” = feature fusion (concatenated TF-IDF blocks). The highlighted row was selected; its hyperparameter was then swept on the same validation data.</Note>
        {ab && (
          <><div className="eyebrow mb-1 mt-5">Short-text strategy ablation (selected configuration)</div>
            <table className="w-full text-left text-xs"><thead className="text-mist"><tr><th className="px-2 py-1">Training data</th><th>rows</th><th>val sentences mF1</th><th>val real 1–3 words mF1</th><th>val windows mF1</th></tr></thead>
              <tbody>{Object.entries(ab).map(([k, v]) => {
                const g = (x: string) => (v[x] as { macro_f1: number } | undefined)?.macro_f1?.toFixed(4) ?? '—'
                return <tr key={k} className="border-t border-line/60 tabular-nums text-fog"><td className="px-2 py-1">{k}</td><td>{(v.train_rows as number).toLocaleString()}</td><td>{g('val_real')}</td><td>{g('val_real_short_1to3')}</td><td>{g('val_windows')}</td></tr>
              })}</tbody></table></>
        )}
        {lam && <Note>Token context weight λ grid on validation synthetic code-mix (token macro-F1): {Object.entries(lam.grid).map(([k, v]) => `${k}: ${v.token_macro_f1.toFixed(3)}`).join(' · ')}; selected λ = {lam.selected_lambda}.</Note>}
      </Panel>

      {r.data && (
        <div className="mt-6 grid gap-6 lg:grid-cols-2">
          <Panel title="Transliteration (held-out test words)">
            <table className="w-full text-left text-xs"><thead className="text-mist"><tr><th className="px-2 py-1">Language</th><th>n</th><th>Top-1</th><th>Top-5</th><th>CER</th><th>Aksharantar top-1</th></tr></thead>
              <tbody>{Object.entries(r.data.transliteration).map(([l, t]) => <tr key={l} className="border-t border-line/60 tabular-nums"><td className="px-2 py-1 text-fog">{l}</td><td className="text-mist">{t.dakshina_test.n_inputs.toLocaleString()}</td><td className="text-white">{pct(t.dakshina_test.top1_accuracy)}</td><td className="text-white">{pct(t.dakshina_test.top5_accuracy)}</td><td className="text-white">{t.dakshina_test.cer_top1.toFixed(3)}</td><td className="text-fog">{t.aksharantar_test_sample ? pct(t.aksharantar_test_sample.top1_accuracy) : '—'}</td></tr>)}</tbody></table>
            <Note>Dakshina test lexicons: native words unseen in training. Aksharantar: 2,000-word sample of its test split, excluding native words in the Dakshina training lexicon.</Note>
          </Panel>
          {r.data.sentiment_routing && (
            <Panel title="Sentiment: LID v1 vs v2 routing" eyebrow={`${r.data.sentiment_routing.n_test.toLocaleString()} DravidianCodeMix test comments`}>
              <p className="text-xs text-fog">Routing accuracy: v1.1 {pct(r.data.sentiment_routing.routing_accuracy_v1)} · v2.0 {pct(r.data.sentiment_routing.routing_accuracy_v2)}</p>
              <table className="mt-2 w-full text-left text-xs"><thead className="text-mist"><tr><th className="px-2 py-1">Model</th><th>Oracle mF1</th><th>LID v1 mF1</th><th>LID v2 mF1</th></tr></thead>
                <tbody>{Object.entries(r.data.sentiment_routing.models).map(([k, v]) => <tr key={k} className="border-t border-line/60 tabular-nums"><td className="px-2 py-1 text-fog">{k}</td><td className="text-white">{v.oracle.pooled.macro_f1.toFixed(4)}</td><td className="text-white">{v.lid_v1.pooled.macro_f1.toFixed(4)}</td><td className="text-white">{v.lid_v2.pooled.macro_f1.toFixed(4)}</td></tr>)}</tbody></table>
              <Note>{r.data.sentiment_routing.notes.join(' ')}</Note>
            </Panel>
          )}
        </div>
      )}
      <Limitations title="Reading these results" items={d.notes} />
    </div>
  )
}
