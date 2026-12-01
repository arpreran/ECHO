import { useState } from 'react'
import { Badge, ErrorState, Panel, Segmented } from '../components/ui'
import { api2, type KeywordResult, type SimilarityResult, type SummaryResult, type TopicResult } from '../lib/api'
import { PageHeader } from './LabLayout'
import { Limitations, Note } from './v2'

function Area({ value, onChange, rows = 6, placeholder }: { value: string; onChange: (v: string) => void; rows?: number; placeholder?: string }) {
  return <textarea value={value} onChange={(e) => onChange(e.target.value)} rows={rows} placeholder={placeholder}
    className="focus-ring w-full resize-y rounded-md border border-line bg-ink-900 px-3.5 py-3 text-[14px] leading-relaxed text-snow placeholder:text-mist/60 hover:border-line-strong" />
}

function RunButton({ onClick, loading, disabled, label }: { onClick: () => void; loading: boolean; disabled?: boolean; label: string }) {
  return <button onClick={onClick} disabled={disabled || loading} className="focus-ring rounded-md bg-violet-glow px-3 h-8 text-[13px] font-medium text-white hover:bg-[#8b7cff] disabled:opacity-50">{loading ? 'Working…' : label}</button>
}

function useRun<T>() {
  const [res, setRes] = useState<T | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [loading, setLoading] = useState(false)
  const run = async (fn: () => Promise<T>) => {
    setLoading(true); setErr(null)
    try { setRes(await fn()) } catch (e) { setErr(e); setRes(null) } finally { setLoading(false) }
  }
  return { res, err, loading, run }
}

const ARTICLE = `Bengaluru is the capital of Karnataka and one of the largest cities in India. The city is known as the Silicon Valley of India because of its information technology industry. Many technology companies and start-ups have offices in Bengaluru. The city has a pleasant climate for most of the year. However, rapid growth has caused serious traffic congestion. Public transport such as the metro is being expanded to reduce traffic. Bengaluru is also known for its parks and lakes.`

// ------------------------------------------------------------------ keywords
export function Keywords() {
  const [text, setText] = useState(ARTICLE)
  const [method, setMethod] = useState<'yake' | 'tfidf' | 'textrank'>('yake')
  const r = useRun<KeywordResult>()
  const go = () => r.run(() => api2.keywords(text, method, 12))
  return (
    <div>
      <PageHeader eyebrow="Text Analysis" title="Keyword Extraction" status="experimental">
        Three unsupervised extractors over ECHO’s tokenizer and stopword lists (English + frequency-derived Kannada, Tamil, Malayalam, Telugu lists, native and romanized).
        Candidate phrases never cross sentence boundaries and must start and end with a content word.
      </PageHeader>
      <div className="panel rounded-lg p-3">
        <Area value={text} onChange={setText} />
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
          <Segmented value={method} onChange={setMethod} options={[{ value: 'yake', label: 'YAKE' }, { value: 'tfidf', label: 'TF-IDF' }, { value: 'textrank', label: 'TextRank' }]} />
          <RunButton onClick={go} loading={r.loading} disabled={!text.trim()} label="Extract" />
        </div>
      </div>
      {r.err != null && <div className="mt-6"><ErrorState error={r.err} onRetry={go} /></div>}
      {r.res && (
        <Panel className="mt-6" title="Ranked keyphrases" eyebrow={r.res.method}>
          <ol className="space-y-1.5">
            {r.res.keywords.map((k, i) => (
              <li key={k.keyphrase} className="grid grid-cols-[24px_1fr_90px_50px] items-center gap-3 text-sm">
                <span className="text-mist tabular-nums">{i + 1}</span><span className="text-snow">{k.keyphrase}</span>
                <span className="text-right font-mono text-xs text-fog">{k.score.toFixed(4)}</span><span className="text-right text-xs text-mist">×{k.frequency}</span>
              </li>
            ))}
          </ol>
          <Note>{r.res.description} Score: {r.res.score_meaning}.</Note>
          <Limitations items={r.res.limitations} />
        </Panel>
      )}
    </div>
  )
}

// -------------------------------------------------------------------- topics
const DOCS = `Team India won the cricket match by six wickets
The batting order was strong and the bowlers took early wickets
The new phone has a great camera and a bright display
Battery life of this phone is poor but charging is fast
The match ended in a draw after rain stopped play
Camera quality in low light is better than the old model
Fans celebrated the series win in the stadium
The phone gets hot while gaming and the battery drains`

export function Topics() {
  const [docs, setDocs] = useState(DOCS)
  const [k, setK] = useState(2)
  const [method, setMethod] = useState<'nmf' | 'lda'>('nmf')
  const r = useRun<TopicResult>()
  const lines = docs.split('\n').map((d) => d.trim()).filter(Boolean)
  const go = () => r.run(() => api2.topics(lines, k, method))
  return (
    <div>
      <PageHeader eyebrow="Text Analysis" title="Topic Modeling" status="experimental">
        One document per line. NMF factorises a TF-IDF matrix; LDA fits a probabilistic topic model to word counts. Topic quality is reported with UMass and NPMI coherence.
      </PageHeader>
      <div className="panel rounded-lg p-3">
        <Area value={docs} onChange={setDocs} rows={8} />
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-3">
            <Segmented value={method} onChange={setMethod} options={[{ value: 'nmf', label: 'NMF' }, { value: 'lda', label: 'LDA' }]} />
            <label className="flex items-center gap-2 text-xs text-mist">Topics
              <input type="number" min={2} max={10} value={k} onChange={(e) => setK(Number(e.target.value))} className="focus-ring w-16 rounded-lg border border-line bg-ink-900 px-2 py-1 text-snow" /></label>
            <span className="text-xs text-mist">{lines.length} documents</span>
          </div>
          <RunButton onClick={go} loading={r.loading} disabled={lines.length < 4} label="Find topics" />
        </div>
      </div>
      {r.err != null && <div className="mt-6"><ErrorState error={r.err} onRetry={go} /></div>}
      {r.res && (
        <>
          <div className="mt-6 grid gap-4 md:grid-cols-2">
            {r.res.topics.map((t) => (
              <Panel key={t.topic} title={`Topic ${t.topic + 1}`} eyebrow={`${t.documents} documents`} actions={<Badge>UMass {t.coherence_umass ?? '—'} · NPMI {t.coherence_npmi ?? '—'}</Badge>}>
                <div className="space-y-1">
                  {t.words.map((w) => (
                    <div key={w.word} className="grid grid-cols-[110px_1fr] items-center gap-2 text-xs">
                      <span className="truncate text-fog">{w.word}</span>
                      <div className="h-1.5 rounded-full bg-white/5"><div className="h-full rounded-full bg-cyan-glow" style={{ width: `${100 * w.weight / Math.max(...t.words.map((x) => x.weight))}%` }} /></div>
                    </div>
                  ))}
                </div>
              </Panel>
            ))}
          </div>
          <Panel className="mt-6" title="Document grouping">
            <table className="w-full text-left text-xs">
              <thead className="text-mist"><tr><th className="px-2 py-1">#</th><th className="px-2 py-1">Document</th><th className="px-2 py-1">Topic</th><th className="px-2 py-1">Distribution</th></tr></thead>
              <tbody>{r.res.document_topics.map((d) => (
                <tr key={d.document} className="border-t border-line/60"><td className="px-2 py-1 text-mist">{d.document}</td><td className="px-2 py-1 text-fog">{d.text}</td>
                  <td className="px-2 py-1 text-snow">{d.topic + 1}</td><td className="px-2 py-1 font-mono text-mist">{d.distribution.map((v) => v.toFixed(2)).join(' / ')}</td></tr>
              ))}</tbody>
            </table>
            <Note>{r.res.description}. {r.res.coherence_note}</Note>
          </Panel>
        </>
      )}
    </div>
  )
}

// ---------------------------------------------------------------- similarity
export function Similarity() {
  const [texts, setTexts] = useState('naanu ninna preethisuttene\nnanu ninna pretisutene\nI love you\nnaanu naale barthini')
  const r = useRun<SimilarityResult>()
  const lines = texts.split('\n').map((d) => d.trim()).filter(Boolean)
  const go = () => r.run(() => api2.similarity(lines))
  return (
    <div>
      <PageHeader eyebrow="Text Analysis" title="Text Similarity" status="experimental">
        One text per line. Pairwise character 2–4-gram TF-IDF cosine (robust to small spelling differences), word TF-IDF cosine, word Jaccard, and a cosine after
        romanized spelling folding. These measure shared surface form, not shared meaning.
      </PageHeader>
      <div className="panel rounded-lg p-3">
        <Area value={texts} onChange={setTexts} rows={5} />
        <div className="mt-3 flex justify-end"><RunButton onClick={go} loading={r.loading} disabled={lines.length < 2} label="Compare" /></div>
      </div>
      {r.err != null && <div className="mt-6"><ErrorState error={r.err} onRetry={go} /></div>}
      {r.res && (
        <Panel className="mt-6" title="Pairs, most similar first">
          <table className="w-full text-left text-xs">
            <thead className="text-mist"><tr>{['A', 'B', 'char cos', 'folded char cos', 'word cos', 'Jaccard', 'Verdict'].map((h) => <th key={h} className="px-2 py-1.5">{h}</th>)}</tr></thead>
            <tbody>{r.res.pairs.map((p) => (
              <tr key={`${p.a}-${p.b}`} className="border-t border-line/60">
                <td className="px-2 py-1.5 text-fog">{r.res!.texts[p.a]}</td><td className="px-2 py-1.5 text-fog">{r.res!.texts[p.b]}</td>
                <td className="px-2 py-1.5 tabular-nums text-snow">{p.char_tfidf_cosine.toFixed(3)}</td><td className="px-2 py-1.5 tabular-nums text-cyan-soft">{p.folded_char_cosine.toFixed(3)}</td>
                <td className="px-2 py-1.5 tabular-nums text-fog">{p.word_tfidf_cosine.toFixed(3)}</td><td className="px-2 py-1.5 tabular-nums text-fog">{p.word_jaccard.toFixed(3)}</td>
                <td className="px-2 py-1.5"><Badge tone={p.verdict === 'different' ? 'neutral' : 'warn'}>{p.verdict}</Badge></td>
              </tr>
            ))}</tbody>
          </table>
          <Note>Duplicate ≥ {r.res.thresholds.duplicate}, near duplicate ≥ {r.res.thresholds.near_duplicate} (character cosine). {r.res.folding}</Note>
          <Limitations items={r.res.limitations} />
        </Panel>
      )}
    </div>
  )
}

// ------------------------------------------------------------- summarization
export function Summarization() {
  const [text, setText] = useState(ARTICLE)
  const [n, setN] = useState(2)
  const r = useRun<SummaryResult>()
  const go = () => r.run(() => api2.summarize(text, n))
  return (
    <div>
      <PageHeader eyebrow="Text Analysis" title="Text Summarization" status="experimental">
        Selects whole sentences from the input with TextRank and a redundancy filter, and returns them in their original order and unchanged. Nothing is generated.
      </PageHeader>
      <div className="panel rounded-lg p-3">
        <Area value={text} onChange={setText} rows={7} />
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
          <label className="flex items-center gap-2 text-xs text-mist">Sentences in summary
            <input type="number" min={1} max={20} value={n} onChange={(e) => setN(Number(e.target.value))} className="focus-ring w-16 rounded-lg border border-line bg-ink-900 px-2 py-1 text-snow" /></label>
          <RunButton onClick={go} loading={r.loading} disabled={!text.trim()} label="Summarize" />
        </div>
      </div>
      {r.err != null && <div className="mt-6"><ErrorState error={r.err} onRetry={go} /></div>}
      {r.res && (
        <>
          <Panel className="mt-6" title="Summary" eyebrow={`${r.res.n_selected} of ${r.res.n_input_sentences} sentences`}><p className="text-[15px] leading-relaxed text-snow">{r.res.summary}</p></Panel>
          <Panel className="mt-6" title="Sentence scores">
            <ol className="space-y-1.5">{r.res.sentences.map((s) => (
              <li key={s.index} className={`grid grid-cols-[1fr_80px] gap-3 text-xs ${s.selected ? 'text-snow' : 'text-mist'}`}>
                <span>{s.selected ? '● ' : '○ '}{s.text}</span><span className="text-right font-mono">{s.textrank_score.toFixed(4)}</span></li>
            ))}</ol>
            <Note>{r.res.method}</Note>
            <Limitations items={r.res.limitations} />
          </Panel>
        </>
      )}
    </div>
  )
}
