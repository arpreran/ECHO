import { useState } from 'react'
import { Badge, ErrorState, Panel, Segmented } from '../components/ui'
import { api2, type TranslitResult } from '../lib/api'
import { PageHeader } from './LabLayout'
import { composeTransliteration } from './translit'
import { Limitations, Note, V2_COLOR, V2_LABEL } from './v2'

type L = 'kn' | 'ta' | 'ml' | 'te'
const EX: Record<L, string> = { kn: 'naanu bengaluru alli iddini', ta: 'vanakkam eppadi irukkeenga', ml: 'njan sukhamayi irikkunnu', te: 'meeru ela unnaru' }

export function Transliteration() {
  const [lang, setLang] = useState<L>('kn')
  const [text, setText] = useState(EX.kn)
  const [res, setRes] = useState<TranslitResult | null>(null)
  const [pick, setPick] = useState<Record<number, number>>({})
  const [err, setErr] = useState<unknown>(null)
  const [loading, setLoading] = useState(false)
  const run = async () => {
    setLoading(true); setErr(null)
    try { setRes(await api2.transliterate(text, lang)); setPick({}) } catch (e) { setErr(e) } finally { setLoading(false) }
  }
  const output = res ? composeTransliteration(res, pick) : ''
  return (
    <div>
      <PageHeader eyebrow="Module 4" title="Transliteration Studio">
        Romanized Kannada, Tamil, Malayalam or Telugu to native script, word by word. Words attested in the Dakshina training lexicon are looked up first;
        any other word is decoded by a character channel model learned from aligned romanization pairs, ranked by a native-script character language
        model. Several candidates are shown because many romanized words are genuinely ambiguous (l/ḷ, n/ṇ, t/ṭ, long/short vowels).
      </PageHeader>
      <div className="panel rounded-2xl p-4">
        <div className="mb-3"><Segmented value={lang} onChange={(v) => { setLang(v); setText(EX[v]) }} options={[{ value: 'kn', label: 'Kannada' }, { value: 'ta', label: 'Tamil' }, { value: 'ml', label: 'Malayalam' }, { value: 'te', label: 'Telugu' }]} /></div>
        <textarea value={text} onChange={(e) => setText(e.target.value)} rows={2} maxLength={2000} className="focus-ring w-full rounded-xl border border-line bg-ink-900 px-4 py-3 text-[15px] text-white" />
        <div className="mt-3 flex justify-end"><button onClick={run} disabled={!text.trim() || loading} className="focus-ring rounded-xl bg-violet-glow px-4 py-2 text-sm font-medium text-white disabled:opacity-50">{loading ? 'Transliterating…' : 'Transliterate'}</button></div>
      </div>
      {err != null && <div className="mt-6"><ErrorState error={err} onRetry={run} /></div>}
      {res && (
        <>
          <Panel className="mt-6" title={`${res.language_name} output`} eyebrow={res.model.id}>
            <p className="text-2xl leading-relaxed text-white">{output}</p>
            <p className="mt-2 text-xs text-mist">Original (preserved): {res.input}</p>
            {res.model.test_top1 != null && <Note>Held-out test words (unseen native words): top-1 {(res.model.test_top1 * 100).toFixed(1)}%, top-5 {((res.model.test_top5 ?? 0) * 100).toFixed(1)}%, character error rate {res.model.test_cer?.toFixed(3)}. Click an alternative below to use it.</Note>}
          </Panel>
          <div className="mt-6 grid gap-4 md:grid-cols-2">
            {res.words.map((w, i) => (
              <Panel key={i} title={w.input} actions={<div className="flex gap-1.5">{w.ambiguous && <Badge tone="warn">ambiguous</Badge>}{w.lid_label && <Badge><span style={{ color: V2_COLOR[w.lid_label] }}>LID: {V2_LABEL[w.lid_label] ?? w.lid_label}</span></Badge>}</div>}>
                <div className="flex flex-wrap gap-2">
                  {w.candidates.map((c, j) => (
                    <button key={j} onClick={() => setPick({ ...pick, [i]: j })} className={`focus-ring rounded-xl border px-3 py-2 text-left ${(pick[i] ?? 0) === j ? 'border-violet-glow/60 bg-violet-glow/10' : 'border-line hover:border-violet-glow/30'}`}>
                      <div className="text-lg text-white">{c.text}</div>
                      <div className="text-[10px] text-mist">{c.source === 'lexicon' ? `attested ×${c.attestations}` : `model · rel. score ${c.relative_score?.toFixed(2)}`}</div>
                    </button>
                  ))}
                </div>
                {w.lid_note && <Note>{w.lid_note}</Note>}
              </Panel>
            ))}
          </div>
          <Limitations items={[
            'Relative scores are normalised beam scores over the shown candidates, not calibrated probabilities.',
            'The model is context-free: it cannot use the sentence to choose between homographs.',
            'English words, names and words of other languages are transliterated anyway; check the LID badge.',
            ...res.notes,
          ]} />
        </>
      )}
    </div>
  )
}
