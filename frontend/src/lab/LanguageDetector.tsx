import { Languages } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Badge, Empty, ErrorState, Panel, Segmented, Tabs, Toggle, useAsync } from '../components/ui'
import { api, api2, type LIDResult, type LIDv2Result, type NativeRefinement, type TokenTagger } from '../lib/api'
import { PageHeader, Workspace } from './LabLayout'
import { LANG_LABEL, TextInput, useDeepLink } from './shared'
import { AnnotatedText, DecisionBadge, KV, LangChip, Limitations, ModelCard, Note, OffsetTable, TokenInspector, V2_COLOR, V2_LABEL, V2Legend, V2ProbBars } from './v2'

export const SCRIPT_COLOR: Record<string, string> = { Latin: '#93a4ff', Kannada: '#2dd4bf', Tamil: '#f5b14c', Malayalam: '#4ade80', Devanagari: '#f472b6', Telugu: '#fb923c', Gujarati: '#a3e635', Gurmukhi: '#f87171', Bengali: '#38bdf8', Arabic: '#e879f9', Sinhala: '#60a5fa' }

export function ScriptProfile({ profile }: { profile: LIDv2Result['script_profile'] }) {
  const entries = Object.entries(profile.distribution)
  return (
    <div>
      <div className="flex h-2 overflow-hidden rounded-full bg-white/[0.05]">{entries.map(([s, v]) => <div key={s} style={{ width: `${v * 100}%`, background: SCRIPT_COLOR[s] ?? '#71717a' }} title={`${s} ${(v * 100).toFixed(1)}%`} />)}</div>
      <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-[11.5px] text-fog">
        {entries.length ? entries.map(([s, v]) => <span key={s} className="inline-flex items-center gap-1.5"><span className="size-2 rounded-sm" style={{ background: SCRIPT_COLOR[s] ?? '#71717a' }} />{s} <span className="num text-mist">{(v * 100).toFixed(0)}%</span></span>) : <span className="text-mist">No letters</span>}
      </div>
      <div className="mt-2 text-[11.5px] text-mist">{profile.letter_count} letters · {profile.text_type.replace('_', ' ')}{profile.emoji_count ? ` · ${profile.emoji_count} emoji` : ''}</div>
    </div>
  )
}

export function LanguageDetector() {
  const [text, setText] = useState('nan office ge hogbeku today, traffic thumba jaasti ide')
  const [tagger, setTagger] = useState<TokenTagger>('v1.1')
  const [compare, setCompare] = useState(false)
  const [refine, setRefine] = useState(false)
  const [nref, setNref] = useState<NativeRefinement | null>(null)
  const [res, setRes] = useState<LIDv2Result | null>(null)
  const [ran, setRan] = useState('')
  const [v1, setV1] = useState<LIDResult | null>(null)
  const [sel, setSel] = useState<number | null>(null)
  const [tab, setTab] = useState<'probs' | 'explain' | 'tokens' | 'v1'>('probs')
  const [err, setErr] = useState<unknown>(null)
  const [loading, setLoading] = useState(false)
  const info = useAsync(() => api2.lidInfo())
  const run = async (input: string = text) => {
    setLoading(true); setErr(null)
    try {
      const [a, b] = await Promise.all([api2.lid(input, tagger, refine), compare ? api.nlp.lid(input) : Promise.resolve(null)])
      setRes(a); setV1(b); setRan(input); setNref(a.native_script_refinement ?? null)
      const firstLang = a.tokens.findIndex((t) => t.label && !['univ', 'other'].includes(t.label))
      setSel(firstLang >= 0 ? firstLang : null)
      if (!b && tab === 'v1') setTab('probs')
    } catch (e) { setErr(e) } finally { setLoading(false) }
  }
  useDeepLink(setText, (t) => { void run(t) })
  const sm = (info.data?.sentence_model ?? {}) as Record<string, unknown>
  const shown = res ? (res.label === 'uncertain' ? res.forced_label : res.label) : null
  const langTokens = res?.tokens.filter((t) => t.label && !['univ', 'other'].includes(t.label)) ?? []
  const uncertainTokens = langTokens.filter((t) => t.uncertain)

  const main = (
    <>
      <TextInput value={text} onChange={setText} onSubmit={() => void run()} loading={loading} submitLabel="Detect language">
        <Segmented size="sm" value={tagger} onChange={setTagger} options={[{ value: 'v1.1', label: 'Tokens v1.1' }, { value: 'v2.0', label: 'Tokens v2.0' }]} />
        <Toggle checked={compare} onChange={setCompare} label="Compare v1.1" />
        <Toggle checked={refine} onChange={setRefine} label="Hindi/Marathi · Urdu/Sindhi (research)" />
      </TextInput>
      {err != null && <ErrorState error={err} onRetry={() => void run()} />}
      {!res && !err && <Empty icon={<Languages className="size-5" />} title="Run the detector on any text" hint="Native script, Latin letters or both. Try a sample from the toolbar, then click a highlighted word to inspect it." />}
      {res && (
        <>
          <section className="panel overflow-hidden rounded-lg">
            <div className="grid gap-px bg-line md:grid-cols-[1.2fr_1fr_1fr_1fr]">
              <div className="bg-ink-850 px-4 py-3.5">
                <div className="eyebrow">Dominant language</div>
                <div className="mt-1.5 flex items-baseline gap-2">
                  <span className="text-[24px] font-semibold tracking-tight" style={{ color: V2_COLOR[res.label] ?? '#ededf0' }}>{res.label_name}</span>
                  {res.probability != null && <span className="num text-[13px] text-fog">{(res.probability * 100).toFixed(1)}%</span>}
                </div>
                {res.label === 'uncertain' && res.forced_label && <div className="mt-1 text-[12px] text-fog">Best guess <LangChip label={res.forced_label} className="ml-1" /></div>}
              </div>
              <div className="bg-ink-850 px-4 py-3.5"><div className="eyebrow">Decision</div><div className="mt-2"><DecisionBadge status={res.status} probability={res.probability} /></div><div className="mt-1.5 text-[11.5px] text-mist">{res.decision_source}</div></div>
              <div className="bg-ink-850 px-4 py-3.5"><div className="eyebrow">Script</div><div className="mt-2 text-[13px] capitalize text-snow">{res.text_type.replace('_', ' ')}</div><div className="mt-1 text-[11.5px] text-mist">{res.script_profile.dominant_script ?? 'no letters'}</div></div>
              <div className="bg-ink-850 px-4 py-3.5"><div className="eyebrow">Words</div><div className="num mt-1.5 text-[20px] text-snow">{res.n_word_tokens}</div><div className="mt-0.5 text-[11.5px] text-mist">{res.short_input ? 'short input · stricter threshold' : 'sentence'} · {uncertainTokens.length} uncertain</div></div>
            </div>
          </section>

          <Panel title="Annotated text" eyebrow="click a token to inspect" actions={<div className="flex flex-wrap gap-1.5">{Object.entries(res.token_language_counts).map(([l, n]) => <span key={l} className="inline-flex items-center gap-1"><LangChip label={l} /><span className="num text-[11px] text-mist">{n}</span></span>)}</div>}>
            <AnnotatedText text={ran} tokens={res.tokens} selected={sel} onSelect={setSel} />
            <div className="mt-3 border-t border-line pt-3"><V2Legend /></div>
          </Panel>

          <section className="panel rounded-lg">
            <div className="px-2 pt-1"><Tabs value={tab} onChange={setTab} tabs={[
              { value: 'probs', label: 'Probabilities' }, { value: 'explain', label: 'Explanation' },
              { value: 'tokens', label: 'Token table', count: res.tokens.length }, ...(v1 ? [{ value: 'v1' as const, label: 'v1.1 comparison' }] : [])]} /></div>
            <div className="p-4">
              {tab === 'probs' && (res.probabilities ? (
                <div className="grid gap-6 md:grid-cols-[1fr_220px]">
                  <div><div className="eyebrow mb-2">Calibrated probabilities · Latin-script words</div><V2ProbBars probs={res.probabilities} highlight={shown} /></div>
                  <div className="space-y-3">
                    <KV rows={[['Threshold', res.threshold != null ? <span className="num text-snow">{res.threshold.toFixed(3)}</span> : '—'], ['Confidence type', res.probability_type]]} />
                    <div><div className="eyebrow mb-1.5">Alternatives</div>{res.alternatives.map((a) => <div key={a.label} className="flex items-center justify-between py-0.5 text-[12px]"><LangChip label={a.label} /><span className="num text-mist">{(a.probability * 100).toFixed(1)}%</span></div>)}</div>
                  </div>
                </div>
              ) : <p className="text-[13px] text-mist">No probability: {res.decision_source.startsWith('unicode') ? 'the Unicode script decided the language by rule, so no model probability is shown.' : 'there were no letters a model could use.'}</p>)}
              {tab === 'explain' && (res.explanation ? (
                <div>
                  <div className="grid gap-x-8 gap-y-1 sm:grid-cols-2">
                    {res.explanation.features.map((f) => {
                      const m = Math.max(...res.explanation!.features.map((x) => Math.abs(x.contribution)), 1e-9)
                      return (
                        <div key={f.feature} className="grid grid-cols-[1fr_90px_60px] items-center gap-2 py-0.5 text-[12px]">
                          <code className="truncate text-fog">{f.feature.replace(/ /g, '␣')}</code>
                          <div className="h-1.5 rounded-full bg-white/[0.05]"><div className="h-full rounded-full" style={{ width: `${100 * Math.abs(f.contribution) / m}%`, background: f.contribution >= 0 ? '#3ecf8e' : '#f87171' }} /></div>
                          <span className={`num text-right ${f.contribution >= 0 ? 'text-pos' : 'text-neg'}`}>{f.contribution >= 0 ? '+' : ''}{f.contribution.toFixed(3)}</span>
                        </div>
                      )
                    })}
                  </div>
                  <Note>{res.explanation.method} Target class: {V2_LABEL[res.explanation.target_class]}.</Note>
                </div>
              ) : <p className="text-[13px] text-mist">No model explanation: this decision did not use the Latin-script model.</p>)}
              {tab === 'tokens' && <OffsetTable tokens={res.tokens} selected={sel} onSelect={setSel} />}
              {tab === 'v1' && v1 && (
                <div className="space-y-2 text-[13px]">
                  <div className="flex flex-wrap items-center gap-2"><span className="text-snow">{v1.primary_language_name}</span>{v1.confidence != null && <span className="num text-fog">{(v1.confidence * 100).toFixed(1)}%</span>}{v1.uncertain && <Badge tone="warn">uncertain</Badge>}</div>
                  <p className="text-[12px] text-mist">{v1.tokens.map((t) => `${t.token}/${LANG_LABEL[t.lang] ?? t.lang}`).join('  ')}</p>
                  <Note>v1.1 has 13 fine classes, uncalibrated softmax probabilities and a fixed 0.6 uncertainty rule (no validation-tuned abstention).</Note>
                </div>
              )}
            </div>
          </section>
        </>
      )}
    </>
  )

  const aside = (
    <>
      <Panel title="Token inspector">{res ? <TokenInspector token={sel != null ? res.tokens[sel] : null} index={sel} /> : <p className="text-[12.5px] text-mist">Results appear here.</p>}</Panel>
      {res && <Panel title="Script profile"><ScriptProfile profile={res.script_profile} /></Panel>}
      {res && nref && <NativeRefinementPanel r={nref} />}
      <ModelCard registryId="lid-v2.0" rows={[
        ['Version', 'lid-v2.0'],
        ['Sentence model', sm.feature ? `${sm.feature} · ${sm.classifier}` : '…'],
        ['Calibration', sm.temperature ? `temperature T = ${sm.temperature}` : '…'],
        ['Abstain below', sm.thresholds ? `${(sm.thresholds as Record<string, number>).long} (long) · ${(sm.thresholds as Record<string, number>).short} (≤ 3 words)` : '…'],
        ['Token tagger', tagger === 'v1.1' ? 'v1.1 decoder (default)' : 'v2.0 tagger'],
      ]}>{res?.token_tagger && <Note>{res.token_tagger.note}</Note>}</ModelCard>
      <Limitations items={[
        'Telugu was trained and tested on formal romanizations only; informal Telugu chat is not in the data.',
        'Short inputs are the hardest case: the detector abstains more often there by design.',
        'Arabic script is reported as Other Indic (Urdu/Sindhi) and flagged uncertain.',
        'Token confidences are heuristic scores, not calibrated probabilities.',
      ]} />
    </>
  )

  return (
    <div>
      <PageHeader eyebrow="Language Intelligence" title="Language Detector">
        Sentence- and word-level identification of English, Kannada, Tamil, Malayalam, Telugu and other Indic languages in any script. Native scripts are decided by rule;
        Latin text by a calibrated classifier that answers <em>uncertain</em> rather than forcing a guess.
      </PageHeader>
      <Workspace main={main} aside={aside} />
    </div>
  )
}

function NativeRefinementPanel({ r }: { r: NativeRefinement }) {
  return (
    <Panel title="Native-script refinement" eyebrow="research · opt-in">
      {!r.applies ? <p className="native-refine text-[12.5px] text-mist">{r.reason}</p> : (
        <div className="native-refine space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="native-refine-label text-[18px] font-semibold text-snow">{r.status === 'predicted' ? r.label_name : 'Uncertain'}</span>
            {r.status === 'uncertain' && <span className="text-[12px] text-fog">best guess {r.label_name}</span>}
            <Badge tone={r.status === 'predicted' ? 'pos' : 'warn'}>{r.status}</Badge>
          </div>
          <KV rows={Object.entries(r.probabilities ?? {}).map(([k, v]) => [LANG_LABEL[k] ?? k, <span key={k} className="num text-snow">{(v * 100).toFixed(1)}%</span>] as [string, ReactNode])
            .concat([['Threshold', <span key="t" className="num">{r.threshold?.toFixed(3)}{r.short_input ? ' (≤ 3 words)' : ''}</span>]])} />
          {r.evaluation?.test_sentences && <Note>Held-out test sentences: {(r.evaluation.test_sentences.accuracy * 100).toFixed(1)}% correct (n = {r.evaluation.test_sentences.n.toLocaleString()}); short inputs are harder. {r.note} {r.licence_note}.</Note>}
        </div>
      )}
    </Panel>
  )
}
