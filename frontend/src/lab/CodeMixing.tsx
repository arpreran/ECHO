import { useState } from 'react'
import { Badge, ErrorState, Panel, Segmented, Stat } from '../components/ui'
import { api2, type CodeMixV2Result, type TokenTagger } from '../lib/api'
import { PageHeader } from './LabLayout'
import { TextInput } from './shared'
import { Limitations, Note, OffsetTable, STATUS_TONE, V2_COLOR, V2_LABEL, V2Legend, V2TokenStrip } from './v2'

export function CodeMixing() {
  const [text, setText] = useState('nan office ge hogbeku today, traffic thumba jaasti ide')
  const [res, setRes] = useState<CodeMixV2Result | null>(null)
  const [tagger, setTagger] = useState<TokenTagger>('v1.1')
  const [err, setErr] = useState<unknown>(null)
  const [loading, setLoading] = useState(false)
  const run = async () => {
    setLoading(true); setErr(null)
    try { setRes(await api2.codeMixing(text, tagger)) } catch (e) { setErr(e) } finally { setLoading(false) }
  }
  const m = res?.metrics
  const f = (v: number | null | undefined, d = 2) => (v == null ? 'n/a' : v.toFixed(d))
  return (
    <div>
      <PageHeader eyebrow="Module 3 · LID v2.0 tokens" title="Code-Mixing Analyzer">
        Every token gets a language (script decides native-script words; Latin words combine the word model with the sentence context), character offsets
        and a confidence. Mixing indices are computed over language tokens only, and not at all when fewer than two language tokens exist.
      </PageHeader>
      <TextInput value={text} onChange={setText} onSubmit={run} loading={loading} submitLabel="Analyse"><Segmented value={tagger} onChange={setTagger} options={[{ value: 'v1.1', label: 'Tagger v1.1 (default)' }, { value: 'v2.0', label: 'Tagger v2.0' }]} /></TextInput>
      {err != null && <div className="mt-6"><ErrorState error={err} onRetry={run} /></div>}
      {res && m && (
        <>
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="CMI" value={f(m.cmi)} hint="0 = monolingual" />
            <Stat label="M-index" value={f(m.m_index, 3)} hint="1 = even mix" />
            <Stat label="I-index" value={f(m.i_index, 3)} hint={`${m.switch_points ?? 'n/a'} switch points`} />
            <Stat label="Dominant language" value={<span style={{ color: V2_COLOR[m.dominant_language ?? 'unknown'] }}>{V2_LABEL[m.dominant_language ?? 'unknown']}</span>} hint={`${m.language_tokens} language tokens · ${m.uncertain_language_tokens} uncertain`} />
          </div>
          {m.status === 'insufficient_tokens' && <Note>Fewer than two language tokens: no mixing index is computed.</Note>}
          <div className="mt-6 grid gap-6 lg:grid-cols-[1.3fr_1fr]">
            <Panel title="Tokens" actions={<div className="flex gap-2"><Badge tone={STATUS_TONE[res.sentence.status]}>sentence: {V2_LABEL[res.sentence.label] ?? res.sentence.label}</Badge>{m.is_code_mixed != null && <Badge tone={m.is_code_mixed ? 'violet' : 'neutral'}>{m.is_code_mixed ? 'code-mixed' : 'monolingual'}</Badge>}</div>}>
              <V2TokenStrip tokens={res.tokens} />
              <div className="mt-3"><V2Legend /></div>
              <Note>{res.token_tagger.note}</Note>
            </Panel>
            <Panel title="Language distribution and switches">
              <div className="flex h-4 overflow-hidden rounded-full bg-white/5">
                {Object.entries(m.language_distribution).map(([l, v]) => <div key={l} style={{ width: `${v * 100}%`, background: V2_COLOR[l] }} title={`${V2_LABEL[l]} ${(v * 100).toFixed(0)}%`} />)}
              </div>
              <div className="mt-2 flex flex-wrap gap-3 text-xs text-fog">{Object.entries(m.language_counts).map(([l, c]) => <span key={l}><span style={{ color: V2_COLOR[l] }}>{V2_LABEL[l]}</span> {c}</span>)}</div>
              <div className="eyebrow mb-2 mt-5">Spans (consecutive language tokens)</div>
              <div className="flex flex-wrap gap-1">{m.spans.map((s, i) => <span key={i} className="rounded-md px-2 py-0.5 text-[11px] text-white" style={{ background: `${V2_COLOR[s.lang]}33`, border: `1px solid ${V2_COLOR[s.lang]}66` }}>{V2_LABEL[s.lang]} ×{s.length}</span>)}</div>
              {m.transitions && m.transitions.length > 0 && (
                <><div className="eyebrow mb-2 mt-5">Transitions</div>
                  <ul className="space-y-0.5 text-xs text-fog">{m.transitions.map((t, i) => <li key={i}>after language token {t.after_language_token}: {V2_LABEL[t.from]} → {V2_LABEL[t.to]}</li>)}</ul></>
              )}
            </Panel>
          </div>
          <Panel className="mt-6" title="Token table" eyebrow="offsets index the original text"><OffsetTable tokens={res.tokens} /></Panel>
          <Panel className="mt-6" title="Metric definitions used">
            <dl className="space-y-2 text-xs leading-relaxed">
              {Object.entries(res.definitions).map(([k, v]) => <div key={k}><dt className="font-semibold uppercase tracking-wider text-violet-300">{k.replace('_', ' ')}</dt><dd className="text-fog">{v}</dd></div>)}
            </dl>
          </Panel>
          <Limitations items={res.limitations} />
        </>
      )}
    </div>
  )
}
