import { Layers } from 'lucide-react'
import { Fragment, useState } from 'react'
import { Badge, cx, Empty, ErrorState, Panel, Segmented, Stat, Tabs } from '../components/ui'
import { api2, type CodeMixV2Result, type TokenTagger, type V2Token } from '../lib/api'
import { PageHeader, Workspace } from './LabLayout'
import { TextInput, useDeepLink } from './shared'
import { AnnotatedText, LangChip, Limitations, ModelCard, Note, OffsetTable, STATUS_LABEL, STATUS_TONE, TokenInspector, V2_COLOR, V2_LABEL, V2Legend } from './v2'

const SAMPLES = [
  { text: 'nan office ge hogbeku today, traffic thumba jaasti ide', note: 'Kannada–English' },
  { text: 'Trailer semma mass, waiting for the movie da', note: 'Tamil–English' },
  { text: 'Padam kollam, pakshe climax mosham aayi', note: 'Malayalam, one English word' },
  { text: 'ಇವತ್ತು class ತುಂಬಾ boring ide, but lab was fun', note: 'Mixed script' },
  { text: 'Bro nim videos delete agalla bedi, dont worry do videos bro', note: 'English-matrix Kannada' },
  { text: 'meeting ki late ayyindi, sorry ra', note: 'Telugu–English' },
]

/** One lane per language, one column per language token; vertical rules mark switch points. */
function Timeline({ tokens, selected, onSelect }: { tokens: V2Token[]; selected: number | null; onSelect: (i: number) => void }) {
  const idx = tokens.map((t, i) => [t, i] as const).filter(([t]) => t.label && !['univ', 'other'].includes(t.label))
  const langs = [...new Set(idx.map(([t]) => t.label!))]
  if (!idx.length) return <p className="text-[12.5px] text-mist">No language tokens.</p>
  return (
    <div className="scroll-thin overflow-x-auto pb-1">
      <div className="grid min-w-fit gap-y-1" style={{ gridTemplateColumns: `92px repeat(${idx.length}, minmax(44px, auto))` }}>
        {langs.map((l) => (
          <Fragment key={l}>
            <div className="flex items-center gap-1.5 pr-2 text-[11.5px] text-fog"><span className="size-2 rounded-sm" style={{ background: V2_COLOR[l] }} />{V2_LABEL[l]}</div>
            {idx.map(([t, i], k) => {
              const on = t.label === l
              const sw = k > 0 && idx[k - 1][0].label !== t.label
              return (
                <div key={i} className={cx('relative px-0.5', sw && 'border-l border-violet-glow/70')}>
                  {on ? (
                    <button onClick={() => onSelect(i)} title={`${t.token} · ${t.probability != null ? t.probability.toFixed(2) : 'rule'}`}
                      className={cx('focus-ring h-7 w-full truncate rounded-[4px] px-1.5 text-left text-[12px] text-snow', t.uncertain && 'border border-dashed border-white/40', selected === i && 'ring-1 ring-snow')}
                      style={{ background: `${V2_COLOR[l]}${t.uncertain ? '33' : '55'}` }}>{t.token}</button>
                  ) : <div className="h-7 rounded-[4px] bg-white/[0.02]" />}
                </div>
              )
            })}
          </Fragment>
        ))}
        <div />
        {idx.map(([t, i], k) => <div key={i} className="num px-0.5 text-center text-[9.5px] text-mist">{k > 0 && idx[k - 1][0].label !== t.label ? <span className="text-violet-soft">switch</span> : t.start}</div>)}
      </div>
    </div>
  )
}

export function CodeMixing() {
  const [text, setText] = useState(SAMPLES[0].text)
  const [tagger, setTagger] = useState<TokenTagger>('v1.1')
  const [res, setRes] = useState<CodeMixV2Result | null>(null)
  const [ran, setRan] = useState('')
  const [sel, setSel] = useState<number | null>(null)
  const [tab, setTab] = useState<'timeline' | 'table' | 'defs'>('timeline')
  const [err, setErr] = useState<unknown>(null)
  const [loading, setLoading] = useState(false)
  const run = async (input: string = text) => {
    setLoading(true); setErr(null)
    try { const r = await api2.codeMixing(input, tagger); setRes(r); setRan(input); setSel(r.tokens.findIndex((t) => t.label && !['univ', 'other'].includes(t.label))) }
    catch (e) { setErr(e) } finally { setLoading(false) }
  }
  useDeepLink(setText, (t) => { void run(t) })
  const m = res?.metrics
  const f = (v: number | null | undefined, d = 2) => (v == null ? 'n/a' : v.toFixed(d))

  const main = (
    <>
      <TextInput value={text} onChange={setText} onSubmit={() => void run()} loading={loading} submitLabel="Analyse mixing" samples={SAMPLES}>
        <Segmented size="sm" value={tagger} onChange={setTagger} options={[{ value: 'v1.1', label: 'Tagger v1.1' }, { value: 'v2.0', label: 'Tagger v2.0' }]} />
      </TextInput>
      {err != null && <ErrorState error={err} onRetry={() => void run()} />}
      {!res && !err && <Empty icon={<Layers className="size-5" />} title="Analyse a code-mixed sentence" hint="Each token gets a language, character offsets and a confidence; switches and mixing indices are computed from the language tokens." />}
      {res && m && (
        <>
          <div className="grid grid-cols-2 gap-3 xl:grid-cols-5">
            <Stat label="CMI" value={f(m.cmi)} hint="0 = monolingual" />
            <Stat label="M-index" value={f(m.m_index, 3)} hint="1 = even mix" />
            <Stat label="I-index" value={f(m.i_index, 3)} hint={`${m.switch_points ?? 'n/a'} switch points`} />
            <Stat label="Language tokens" value={m.language_tokens} hint={`${m.language_independent_tokens} independent · ${m.uncertain_language_tokens} uncertain`} />
            <Stat label="Dominant" value={<span style={{ color: V2_COLOR[m.dominant_language ?? 'unknown'] }}>{V2_LABEL[m.dominant_language ?? 'unknown'] ?? '—'}</span>} hint={m.is_code_mixed == null ? 'too few tokens' : m.is_code_mixed ? `code-mixed · ${m.k} languages` : 'monolingual'} />
          </div>
          {m.status === 'insufficient_tokens' && <Note>Fewer than two language tokens: no mixing index is computed.</Note>}

          <Panel title="Annotated sentence" eyebrow="original text · click a token" actions={<Badge tone={STATUS_TONE[res.sentence.status]} dot>sentence: {V2_LABEL[res.sentence.label] ?? res.sentence.label} · {STATUS_LABEL[res.sentence.status]}</Badge>}>
            <AnnotatedText text={ran} tokens={res.tokens} selected={sel} onSelect={setSel} />
            <div className="mt-4 flex h-2 overflow-hidden rounded-full bg-white/[0.04]">{Object.entries(m.language_distribution).map(([l, v]) => <div key={l} style={{ width: `${v * 100}%`, background: V2_COLOR[l] }} title={`${V2_LABEL[l]} ${(v * 100).toFixed(0)}%`} />)}</div>
            <div className="mt-2 flex flex-wrap gap-3">{Object.entries(m.language_counts).map(([l, c]) => <span key={l} className="inline-flex items-center gap-1"><LangChip label={l} /><span className="num text-[11px] text-mist">{c} · {((m.language_distribution[l] ?? 0) * 100).toFixed(0)}%</span></span>)}</div>
          </Panel>

          <section className="panel rounded-lg">
            <div className="px-2 pt-1"><Tabs value={tab} onChange={setTab} tabs={[{ value: 'timeline', label: 'Token timeline' }, { value: 'table', label: 'Tokens & offsets', count: res.tokens.length }, { value: 'defs', label: 'Metric definitions' }]} /></div>
            <div className="p-4">
              {tab === 'timeline' && (
                <>
                  <Timeline tokens={res.tokens} selected={sel} onSelect={setSel} />
                  <div className="mt-4 flex flex-wrap gap-1">{m.spans.map((s, i) => <span key={i} className="num rounded px-1.5 py-0.5 text-[11px] text-snow" style={{ background: `${V2_COLOR[s.lang]}2a`, border: `1px solid ${V2_COLOR[s.lang]}55` }}>{V2_LABEL[s.lang]} ×{s.length}</span>)}</div>
                  {m.transitions && m.transitions.length > 0 && <p className="mt-3 text-[12px] text-mist">Transitions: {m.transitions.map((t) => `${V2_LABEL[t.from]} → ${V2_LABEL[t.to]} (after language token ${t.after_language_token})`).join(' · ')}</p>}
                  <div className="mt-3"><V2Legend /></div>
                </>
              )}
              {tab === 'table' && <OffsetTable tokens={res.tokens} selected={sel} onSelect={setSel} />}
              {tab === 'defs' && (
                <dl className="space-y-3 text-[12.5px] leading-relaxed">
                  {Object.entries(res.definitions).map(([k, v]) => <div key={k}><dt className="eyebrow mb-0.5 text-violet-soft">{k.replace('_', ' ')}</dt><dd className="text-fog">{v}</dd></div>)}
                </dl>
              )}
            </div>
          </section>
        </>
      )}
    </>
  )

  const aside = (
    <>
      <Panel title="Token inspector">{res ? <TokenInspector token={sel != null && sel >= 0 ? res.tokens[sel] : null} index={sel} /> : <p className="text-[12.5px] text-mist">Results appear here.</p>}</Panel>
      <ModelCard registryId="lid-v2.0" rows={[['Sentence', 'LID v2.0'], ['Tokens', res?.token_tagger.id === 'v2.0' ? 'v2.0 tagger' : 'v1.1 decoder (default)'], ['Indices', 'CMI · M-index · I-index']]}>
        {res && <Note>{res.token_tagger.note}</Note>}
      </ModelCard>
      <Limitations items={res?.limitations ?? ['Token accuracy has been measured only on synthetic code-mixed sentences; the human-annotated gold set is not complete.']} />
    </>
  )

  return (
    <div>
      <PageHeader eyebrow="Language Intelligence" title="Code-Mixing Analyzer" status="experimental">
        Token-level languages with character offsets, language transitions, and the Code-Mixing Index, M-index and I-index, computed over language tokens only.
      </PageHeader>
      <Workspace main={main} aside={aside} />
    </div>
  )
}
