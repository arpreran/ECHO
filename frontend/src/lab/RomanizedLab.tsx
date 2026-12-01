import { ArrowLeftRight, CaseSensitive } from 'lucide-react'
import { useState } from 'react'
import { Badge, Button, cx, Empty, ErrorState, Panel, Tabs } from '../components/ui'
import { api2, type RomanizedResult, type SimilarityResult } from '../lib/api'
import { PageHeader, Workspace } from './LabLayout'
import { TextInput, useDeepLink } from './shared'
import { KV, LangChip, Limitations, ModelCard, Note, STATUS_LABEL, STATUS_TONE, V2_COLOR, V2ProbBars } from './v2'

const SAMPLES = [
  { text: 'yenu maadthaa iddiyaaa', note: 'Kannada, elongated vowels' },
  { text: 'naanu ninna preethisuttene', note: 'Kannada, long vowels' },
  { text: 'enna aachu da', note: 'Tamil, short' },
  { text: 'njan sukhamayi irikkunnu', note: 'Malayalam' },
  { text: 'meeru ela unnaru', note: 'Telugu' },
  { text: 'Padam semma mass, waiting for the movie', note: 'Tamil–English' },
]
const PAIRS: [string, string][] = [['naanu ninna preethisuttene', 'nanu ninna pretisutene'], ['enna aachu da', 'ena achu daa'], ['meeru ela unnaru', 'miru elaa unaaru'], ['yenu maadthaa iddiya', 'enu madtha idya']]

// Orthographic patterns of romanized Dravidian text (descriptive string patterns, not linguistic claims).
const PATTERNS: [RegExp, string, string][] = [
  [/(aa|ee|ii|oo|uu)/, 'long vowel', 'Doubled vowel letter, often marking a long vowel (aa = ā).'],
  [/([aeiou])\1{2,}/, 'elongation', 'Three or more repeated vowels: expressive lengthening.'],
  [/(kk|tt|pp|ll|nn|mm|cc|ss|dd|gg|rr|vv|yy)/, 'gemination', 'Doubled consonant, typically a geminate.'],
  [/(th|dh|kh|gh|ph|bh|ch|jh)/, 'aspirate / dental digraph', 'Two-letter spelling of a single consonant (th, dh, kh …).'],
  [/zh/, 'zh (ḻ)', 'Tamil/Malayalam retroflex approximant.'],
  [/sh/, 'sh', 'Sibilant spelled with two letters.'],
]

function patternsOf(w: string) { return PATTERNS.filter(([re]) => re.test(w.toLowerCase())) }

function WordTable({ res }: { res: RomanizedResult }) {
  return (
    <div className="scroll-thin overflow-x-auto">
      <table className="table-pro">
        <thead><tr><th>Word</th><th>Offsets</th><th>Language</th><th>Conf.</th><th>Basic form</th><th>Variant key</th><th>Patterns</th></tr></thead>
        <tbody>{res.tokens.filter((t) => t.label !== 'univ').map((t, i) => (
          <tr key={i}>
            <td className="text-[14px] text-snow">{t.token}</td>
            <td className="num text-mist">{t.start}–{t.end}</td>
            <td><LangChip label={t.label} />{t.uncertain && <span className="ml-1 text-warn">?</span>}</td>
            <td className="num text-fog">{t.probability?.toFixed(2) ?? '—'}</td>
            <td className="num text-fog">{t.basic}</td>
            <td className={cx('num', t.folded ? 'text-cyan-soft' : 'text-mist')}>{t.variant_key}</td>
            <td><div className="flex flex-wrap gap-1">{t.script === 'Latin' ? patternsOf(t.token).map(([, name, d]) => <span key={name} title={d}><Badge>{name}</Badge></span>) : <span className="text-[11px] text-mist">native script</span>}</div></td>
          </tr>
        ))}</tbody>
      </table>
    </div>
  )
}

function Decision({ s }: { s: RomanizedResult['sentence'] }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <LangChip label={s.label} className="h-6 text-[12.5px]" />
      {s.probability != null && <span className="num text-[13px] text-fog">{(s.probability * 100).toFixed(1)}%</span>}
      {s.status && <Badge tone={STATUS_TONE[s.status]} dot>{STATUS_LABEL[s.status]}</Badge>}
      {s.short_input && <Badge tone="warn">short input</Badge>}
      {s.label === 'uncertain' && s.forced_label && <span className="text-[12px] text-mist">best guess <LangChip label={s.forced_label} /></span>}
    </div>
  )
}

export function RomanizedLab() {
  const [mode, setMode] = useState<'analyse' | 'compare'>('analyse')
  const [text, setText] = useState(SAMPLES[0].text)
  const [res, setRes] = useState<RomanizedResult | null>(null)
  const [pair, setPair] = useState<[string, string]>(PAIRS[0])
  const [cmp, setCmp] = useState<{ a: RomanizedResult; b: RomanizedResult; sim: SimilarityResult } | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [loading, setLoading] = useState(false)
  const run = async (input: string = text) => {
    setLoading(true); setErr(null)
    try { setRes(await api2.romanized(input)) } catch (e) { setErr(e) } finally { setLoading(false) }
  }
  const compare = async (p = pair) => {
    setLoading(true); setErr(null)
    try {
      const [a, b, sim] = await Promise.all([api2.romanized(p[0]), api2.romanized(p[1]), api2.similarity([p[0], p[1]])])
      setCmp({ a, b, sim })
    } catch (e) { setErr(e) } finally { setLoading(false) }
  }
  useDeepLink(setText, (t) => { void run(t) })
  const words = (r: RomanizedResult) => r.tokens.filter((t) => t.label !== 'univ')

  const main = (
    <>
      <Tabs value={mode} onChange={setMode} tabs={[{ value: 'analyse', label: 'Analyse text' }, { value: 'compare', label: 'Compare spellings' }]} />
      {mode === 'analyse' ? (
        <>
          <TextInput value={text} onChange={setText} onSubmit={() => void run()} loading={loading} submitLabel="Analyse" samples={SAMPLES} rows={3} />
          {err != null && <ErrorState error={err} onRetry={() => void run()} />}
          {!res && !err && <Empty icon={<CaseSensitive className="size-5" />} title="Analyse a romanized message" hint="See which language ECHO decides, how confident it is, and how each word is normalised into a spelling-variant key." />}
          {res && (
            <>
              <Panel title="Language decision" eyebrow="LID v2.0">
                <Decision s={res.sentence} />
                {res.sentence.probabilities && <div className="mt-4 grid gap-6 md:grid-cols-[1fr_240px]"><div><div className="eyebrow mb-2">Candidate languages</div><V2ProbBars probs={res.sentence.probabilities} highlight={res.sentence.forced_label} /></div>
                  {res.sentence.explanation && <div><div className="eyebrow mb-2">Strongest n-grams</div><div className="flex flex-wrap gap-1">{res.sentence.explanation.features.slice(0, 12).map((f) => <code key={f.feature} className={cx('rounded px-1.5 py-0.5 text-[11px]', f.contribution >= 0 ? 'bg-pos/10 text-pos' : 'bg-neg/10 text-neg')}>{f.feature.replace(/ /g, '␣')}</code>)}</div></div>}
                </div>}
              </Panel>
              <Panel title="Words, normalisation and spelling-variant keys" padded={false}><WordTable res={res} /><div className="px-4 pb-3"><Note>{res.note}</Note></div></Panel>
            </>
          )}
        </>
      ) : (
        <>
          <section className="panel rounded-lg p-4">
            <div className="grid items-center gap-3 md:grid-cols-[1fr_auto_1fr]">
              <input value={pair[0]} onChange={(e) => setPair([e.target.value, pair[1]])} aria-label="Spelling A" className="focus-ring h-10 rounded-md border border-line bg-ink-900 px-3 text-[15px] text-snow" />
              <ArrowLeftRight className="mx-auto size-4 text-mist" />
              <input value={pair[1]} onChange={(e) => setPair([pair[0], e.target.value])} aria-label="Spelling B" className="focus-ring h-10 rounded-md border border-line bg-ink-900 px-3 text-[15px] text-snow" />
            </div>
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap gap-1">{PAIRS.map((p) => <button key={p[0]} onClick={() => { setPair(p); compare(p) }} className="focus-ring rounded border border-line px-2 py-0.5 text-[11.5px] text-mist hover:border-line-strong hover:text-fog">{p[0]} ↔ {p[1]}</button>)}</div>
              <Button variant="primary" loading={loading} disabled={!pair[0].trim() || !pair[1].trim()} onClick={() => compare()}>Compare</Button>
            </div>
          </section>
          {err != null && <ErrorState error={err} onRetry={() => compare()} />}
          {!cmp && !err && <Empty icon={<ArrowLeftRight className="size-5" />} title="Compare two spellings of the same message" hint="Does ECHO detect the same language, and do the words collapse to the same variant keys?" />}
          {cmp && (() => {
            const wa = words(cmp.a), wb = words(cmp.b)
            const n = Math.max(wa.length, wb.length)
            const same = Array.from({ length: n }, (_, i) => wa[i] && wb[i] && wa[i].variant_key === wb[i].variant_key)
            const p = cmp.sim.pairs[0]
            return (
              <>
                <div className="grid gap-4 md:grid-cols-2">
                  {[cmp.a, cmp.b].map((r, k) => <Panel key={k} title={k ? 'Spelling B' : 'Spelling A'}><p className="mb-3 text-[16px] text-snow">{pair[k]}</p><Decision s={r.sentence} /></Panel>)}
                </div>
                <Panel title="Word alignment" eyebrow={`${same.filter(Boolean).length} of ${n} positions share a variant key`} padded={false}>
                  <div className="scroll-thin overflow-x-auto"><table className="table-pro">
                    <thead><tr><th>#</th><th>A</th><th>key A</th><th>B</th><th>key B</th><th>Same key</th></tr></thead>
                    <tbody>{Array.from({ length: n }, (_, i) => (
                      <tr key={i}>
                        <td className="num text-mist">{i}</td>
                        <td className="text-snow">{wa[i]?.token ?? '—'}</td><td className="num" style={{ color: wa[i] ? V2_COLOR[wa[i].label ?? 'unknown'] : undefined }}>{wa[i]?.variant_key ?? ''}</td>
                        <td className="text-snow">{wb[i]?.token ?? '—'}</td><td className="num" style={{ color: wb[i] ? V2_COLOR[wb[i].label ?? 'unknown'] : undefined }}>{wb[i]?.variant_key ?? ''}</td>
                        <td>{same[i] ? <Badge tone="pos">same</Badge> : <Badge>different</Badge>}</td>
                      </tr>
                    ))}</tbody>
                  </table></div>
                  <div className="grid gap-3 border-t border-line p-4 sm:grid-cols-3">
                    <KV rows={[['Character cosine', <span className="num text-snow">{p.char_tfidf_cosine.toFixed(3)}</span>]]} />
                    <KV rows={[['Folded cosine', <span className="num text-cyan-soft">{p.folded_char_cosine.toFixed(3)}</span>]]} />
                    <KV rows={[['Word Jaccard', <span className="num text-snow">{p.word_jaccard.toFixed(3)}</span>]]} />
                  </div>
                  <div className="px-4 pb-3"><Note>Words are aligned by position, so insertions shift the alignment. Cosines are computed over the two texts only.</Note></div>
                </Panel>
              </>
            )
          })()}
        </>
      )}
    </>
  )

  const rules = res?.fold_rules ?? cmp?.a.fold_rules
  const aside = (
    <>
      <Panel title="Spelling-variant fold">
        {rules ? <ol className="list-decimal space-y-1 pl-4 text-[12px] text-fog marker:text-mist">{rules.map((r) => <li key={r}>{r}</li>)}</ol> : <p className="text-[12.5px] text-mist">The fold rules appear after the first analysis.</p>}
        <Note>Applied only to Latin words tagged as Indic. Different words that differ only in doubling (e.g. Tamil <em>pal</em> / <em>pall</em>) can collapse to the same key.</Note>
      </Panel>
      <Panel title="Orthographic patterns">
        <ul className="space-y-1.5 text-[12px]">{PATTERNS.map(([, name, d]) => <li key={name}><span className="text-snow">{name}</span><span className="block text-mist">{d}</span></li>)}</ul>
        <Note>Detected by string patterns only; they describe the spelling, not a phonological analysis.</Note>
      </Panel>
      <ModelCard registryId="lid-v2.0" rows={[['Decision', 'LID v2.0 sentence model'], ['Tokens', 'v1.1 decoder (default)'], ['Normaliser', 'normalize.romanized_fold']]} />
      <Limitations items={[
        'Robustness to spelling variation was measured on rule-generated variants of test sentences, not on natural variation.',
        'No informal romanized Telugu is in the data.',
      ]} />
    </>
  )

  return (
    <div>
      <PageHeader eyebrow="Language Intelligence" title="Romanized Language Lab" status="experimental">
        Romanized Dravidian text has no standard spelling: vowels are lengthened or dropped, consonants doubled, the same word written many ways.
        Inspect how ECHO decides the language of a romanized message, and how spelling variants are normalised.
      </PageHeader>
      <Workspace main={main} aside={aside} />
    </div>
  )
}
