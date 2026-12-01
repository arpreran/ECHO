import { useState } from 'react'
import { Badge, ErrorState, Panel } from '../components/ui'
import { api2, type RomanizedResult } from '../lib/api'
import { PageHeader } from './LabLayout'
import { TextInput } from './shared'
import { Limitations, Note, STATUS_TONE, V2_COLOR, V2_LABEL, V2ProbBars } from './v2'

const PAIRS = ['naanu ninna preethisuttene', 'nanu ninna pretisutene', 'enna aachu da', 'ena achu daa', 'meeru ela unnaru', 'miru elaa unaaru']

export function RomanizedLab() {
  const [text, setText] = useState('yenu maadthaa iddiyaaa')
  const [res, setRes] = useState<RomanizedResult | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [loading, setLoading] = useState(false)
  const run = async (t = text) => {
    setLoading(true); setErr(null)
    try { setRes(await api2.romanized(t)) } catch (e) { setErr(e) } finally { setLoading(false) }
  }
  const s = res?.sentence
  return (
    <div>
      <PageHeader eyebrow="Module 2" title="Romanized Language Lab">
        Romanized Dravidian text has no standard spelling: vowels are lengthened or dropped, letters doubled, and the same word is written many ways.
        This lab shows how ECHO treats a romanized message: the language decision (with abstention), each word’s language, and the spelling-variant key
        that language-aware normalisation uses. The key is applied only to words tagged as Indic, so English words keep their spelling.
      </PageHeader>
      <TextInput value={text} onChange={setText} onSubmit={() => run()} loading={loading} submitLabel="Analyse">
        <div className="flex flex-wrap gap-1">{PAIRS.map((p) => <button key={p} onClick={() => { setText(p); run(p) }} className="focus-ring rounded-full border border-line px-2 py-0.5 text-[11px] text-mist hover:text-white">{p}</button>)}</div>
      </TextInput>
      {err != null && <div className="mt-6"><ErrorState error={err} onRetry={() => run()} /></div>}
      {res && s && (
        <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_1.4fr]">
          <Panel title="Language decision" eyebrow="LID v2.0">
            <div className="flex flex-wrap items-baseline gap-3">
              <span className="h-display text-2xl font-semibold" style={{ color: V2_COLOR[s.label ?? 'unknown'] }}>{V2_LABEL[s.label ?? 'unknown']}</span>
              {s.probability != null && <span className="font-mono text-sm text-fog">{(s.probability * 100).toFixed(1)}%</span>}
              {s.status && <Badge tone={STATUS_TONE[s.status]}>{s.status.replace('_', ' ')}</Badge>}
              {s.short_input && <Badge tone="warn">short input</Badge>}
            </div>
            {s.label === 'uncertain' && s.forced_label && <p className="mt-1 text-sm text-fog">Best guess {V2_LABEL[s.forced_label]}, below the threshold {s.threshold?.toFixed(2)}.</p>}
            {s.probabilities && <div className="mt-4"><V2ProbBars probs={s.probabilities} highlight={s.forced_label} /></div>}
            {s.explanation && (
              <><div className="eyebrow mb-1 mt-5">Strongest character / word n-grams</div>
                <div className="flex flex-wrap gap-1">{s.explanation.features.slice(0, 10).map((f) => <code key={f.feature} className={`rounded px-1.5 py-0.5 text-[11px] ${f.contribution >= 0 ? 'bg-pos/10 text-pos' : 'bg-neg/10 text-neg'}`}>{f.feature.replace(/ /g, '␣')}</code>)}</div></>
            )}
          </Panel>
          <Panel title="Words, normalisation and variant keys">
            <table className="w-full text-left text-xs">
              <thead className="text-mist"><tr>{['Word', 'Offsets', 'Language', 'Conf.', 'Basic form', 'Variant key'].map((h) => <th key={h} className="px-2 py-1.5 font-medium">{h}</th>)}</tr></thead>
              <tbody>
                {res.tokens.map((t, i) => (
                  <tr key={i} className="border-t border-line/60">
                    <td className="px-2 py-1.5 text-white">{t.token}</td>
                    <td className="px-2 py-1.5 tabular-nums text-mist">{t.start}–{t.end}</td>
                    <td className="px-2 py-1.5" style={{ color: V2_COLOR[t.label ?? 'unknown'] }}>{V2_LABEL[t.label ?? 'unknown']}{t.uncertain && t.label !== 'univ' ? '?' : ''}</td>
                    <td className="px-2 py-1.5 tabular-nums text-fog">{t.probability?.toFixed(2) ?? '—'}</td>
                    <td className="px-2 py-1.5 font-mono text-fog">{t.basic}</td>
                    <td className={`px-2 py-1.5 font-mono ${t.folded ? 'text-cyan-300' : 'text-mist'}`}>{t.variant_key}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Note>{res.note}</Note>
            <div className="eyebrow mb-1 mt-4">Fold rules (in order)</div>
            <ol className="list-decimal space-y-0.5 pl-5 text-xs text-fog">{res.fold_rules.map((r) => <li key={r}>{r}</li>)}</ol>
          </Panel>
        </div>
      )}
      <Limitations items={[
        'Robustness to spelling variation was measured on 2,000 AUGMENTED variants of test sentences (rule-generated vowel, doubling and letter changes); natural variant data with human labels does not exist in ECHO yet.',
        'The fold rules are deliberately small; they can merge different words that differ only in letter doubling (e.g. Tamil "pal"/"pall").',
        'Informal Telugu is not represented in the training data.',
      ]} />
    </div>
  )
}
