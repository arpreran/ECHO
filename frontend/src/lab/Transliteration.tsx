import { ArrowRight, Eraser, Type } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { Badge, Button, cx, CopyButton, Empty, ErrorState, Panel, pct, Segmented, Skeleton, useAsync } from '../components/ui'
import { api, api2, type TranslitResult } from '../lib/api'
import { PageHeader } from './LabLayout'
import { useDeepLink } from './shared'
import { composeTransliteration } from './translit'
import { LangChip, Limitations, Note, V2_LABEL } from './v2'

type L = 'kn' | 'ta' | 'ml' | 'te'
const EX: Record<L, string> = { kn: 'naanu naale bengaluru ge hogthini', ta: 'vanakkam eppadi irukkeenga', ml: 'njan sukhamayi irikkunnu', te: 'meeru ela unnaru' }

export function Transliteration() {
  const health = useAsync(() => api.health())
  const evals = useAsync(() => api2.research())
  const avail = (health.data?.nlp_lab.transliteration_languages ?? []) as L[]
  const [lang, setLang] = useState<L>('kn')
  const [text, setText] = useState(EX.kn)
  const [res, setRes] = useState<TranslitResult | null>(null)
  const [pick, setPick] = useState<Record<number, number>>({})
  const [focus, setFocus] = useState<number | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [loading, setLoading] = useState(false)
  useEffect(() => { if (avail.length && !avail.includes(lang)) setLang(avail[0]) }, [avail, lang])
  const run = async (l = lang, t = text) => {
    if (!t.trim()) return
    setLoading(true); setErr(null)
    try { setRes(await api2.transliterate(t, l, 5)); setPick({}); setFocus(null) } catch (e) { setErr(e) } finally { setLoading(false) }
  }
  useDeepLink(setText, (t) => {
    const l = new URLSearchParams(window.location.search).get('lang') as L | null
    if (l && ['kn', 'ta', 'ml', 'te'].includes(l)) setLang(l)
    void run(l && ['kn', 'ta', 'ml', 'te'].includes(l) ? l : lang, t)
  })
  const output = res ? composeTransliteration(res, pick) : ''
  const ev = evals.data?.transliteration[lang]?.dakshina_test
  const ambiguous = res?.words.filter((w) => w.ambiguous).length ?? 0
  return (
    <div className="space-y-5">
      <PageHeader eyebrow="Language Intelligence" title="Transliteration Studio"
        actions={health.loading ? <Skeleton className="h-8 w-72" /> : avail.length ? (
          <Segmented value={lang} onChange={(v) => { setLang(v); setText(EX[v]); setRes(null) }} options={avail.map((l) => ({ value: l, label: V2_LABEL[l] }))} />
        ) : null}>
        Romanized text to native script, word by word. Attested spellings from the training lexicon come first; any other word is decoded by a learned character
        channel model ranked by a native-script language model. Ambiguous words get ranked alternatives.
      </PageHeader>
      {health.error != null && <ErrorState error={health.error} onRetry={health.reload} />}
      {health.data && avail.length === 0 && <Empty title="No transliteration model is loaded" hint="Run experiments/transliteration/train_translit.py." />}

      {avail.length > 0 && (
        <section className="panel grid overflow-hidden rounded-lg lg:grid-cols-2">
          <div className="flex flex-col border-b border-line lg:border-b-0 lg:border-r">
            <div className="flex h-10 items-center justify-between border-b border-line px-3"><span className="eyebrow">Romanized input</span><Button size="sm" variant="ghost" onClick={() => setText('')} disabled={!text} icon={<Eraser className="size-3.5" />}>Clear</Button></div>
            <textarea value={text} onChange={(e) => setText(e.target.value)} rows={6} maxLength={2000} spellCheck={false} aria-label="Romanized input"
              onKeyDown={(e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); run() } }}
              className="min-h-[180px] flex-1 resize-y bg-transparent px-4 py-3 text-[17px] leading-relaxed text-snow outline-none" />
            <div className="flex items-center justify-between border-t border-line px-3 py-2"><span className="num text-[11px] text-mist"><span className="kbd">Ctrl</span> <span className="kbd">↵</span> to convert</span><Button variant="primary" loading={loading} disabled={!text.trim()} onClick={() => run()} icon={<ArrowRight className="size-3.5" />}>Transliterate</Button></div>
          </div>
          <div className="flex flex-col bg-ink-900/40">
            <div className="flex h-10 items-center justify-between border-b border-line px-3"><span className="eyebrow">{V2_LABEL[lang]} script</span>{res && <CopyButton text={output} />}</div>
            <div className="min-h-[180px] flex-1 px-4 py-3">
              {loading ? <div className="space-y-2"><Skeleton className="h-6 w-3/4" /><Skeleton className="h-6 w-1/2" /></div>
                : res ? <p className="whitespace-pre-wrap text-[22px] leading-relaxed text-snow">{res.words.length ? (() => {
                  const out: ReactNode[] = []; let pos = 0
                  res.words.forEach((w, i) => {
                    out.push(<span key={`g${i}`}>{res.input.slice(pos, w.start)}</span>)
                    out.push(<button key={i} onClick={() => setFocus(i)} className={cx('focus-ring rounded px-0.5', w.ambiguous && 'underline decoration-warn/60 decoration-dotted underline-offset-[6px]', focus === i && 'bg-violet-glow/20')}>{w.candidates[pick[i] ?? 0]?.text ?? w.input}</button>)
                    pos = w.end
                  })
                  out.push(<span key="tail">{res.input.slice(pos)}</span>)
                  return out
                })() : output}</p>
                : <p className="text-[13px] text-mist">The native-script output appears here.</p>}
            </div>
            <div className="flex flex-wrap items-center gap-2 border-t border-line px-3 py-2 text-[11.5px] text-mist">
              {res ? <><Badge tone={ambiguous ? 'warn' : 'pos'}>{ambiguous} ambiguous word{ambiguous === 1 ? '' : 's'}</Badge><span>click an underlined word to choose an alternative</span></> : <span>Original text is always preserved.</span>}
            </div>
          </div>
        </section>
      )}
      {err != null && <ErrorState error={err} onRetry={() => run()} />}

      {res && (
        <Panel title="Candidates per word" eyebrow={`${res.words.length} words · ${res.model.id}`} padded={false}>
          {res.words.length === 0 ? <div className="p-4"><Empty icon={<Type className="size-5" />} title="No Latin words to transliterate" /></div> : (
            <div className="grid md:grid-cols-2 xl:grid-cols-3 [&>*]:border-b [&>*]:border-line md:[&>*]:border-r">
              {res.words.map((w, i) => (
                <div key={i} className={cx('-mb-px p-3', focus === i && 'bg-ink-800')} onMouseEnter={() => setFocus(i)}>
                  <div className="mb-2 flex items-center justify-between gap-2">
                    <span className="text-[13.5px] text-snow">{w.input}</span>
                    <div className="flex gap-1">{w.ambiguous && <Badge tone="warn">ambiguous</Badge>}{w.lid_label && <LangChip label={w.lid_label} />}</div>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {w.candidates.map((c, j) => (
                      <button key={j} onClick={() => setPick({ ...pick, [i]: j })} aria-pressed={(pick[i] ?? 0) === j}
                        className={cx('focus-ring rounded-md border px-2.5 py-1.5 text-left transition-colors', (pick[i] ?? 0) === j ? 'border-violet-glow/60 bg-violet-glow/10' : 'border-line hover:border-line-strong')}>
                        <div className="text-[17px] leading-tight text-snow">{c.text}</div>
                        <div className="num mt-0.5 text-[10px] text-mist">{c.source === 'lexicon' ? `attested ×${c.attestations}` : `model ${c.relative_score?.toFixed(2)}`}</div>
                      </button>
                    ))}
                  </div>
                  {w.lid_note && <Note>{w.lid_note}</Note>}
                </div>
              ))}
            </div>
          )}
        </Panel>
      )}

      <div className="grid gap-5 lg:grid-cols-[1fr_1fr]">
        <Panel title={`${V2_LABEL[lang]} model evaluation`} eyebrow="held-out Dakshina test words (unseen native words)">
          {evals.loading ? <Skeleton className="h-16" /> : ev ? (
            <div className="grid grid-cols-3 gap-3">
              <div><div className="eyebrow">Top-1</div><div className="num mt-1 text-[20px] text-snow">{pct(ev.top1_accuracy)}</div></div>
              <div><div className="eyebrow">Top-5</div><div className="num mt-1 text-[20px] text-snow">{pct(ev.top5_accuracy)}</div></div>
              <div><div className="eyebrow">CER</div><div className="num mt-1 text-[20px] text-snow">{ev.cer_top1.toFixed(3)}</div></div>
              <p className="col-span-3 text-[11.5px] text-mist">{ev.n_inputs.toLocaleString()} test inputs · {ev.ms_per_word} ms per word. Correct = matches any attested native form.</p>
            </div>
          ) : <p className="text-[12.5px] text-mist">No evaluation file.</p>}
        </Panel>
        <Limitations items={[
          'Scores are relative beam scores over the shown candidates, not calibrated probabilities.',
          'Context-free and word by word: it cannot use the sentence to choose between homographs.',
          'English words and names are transliterated too; the language chip shows what LID thinks each word is.',
        ]} />
      </div>
    </div>
  )
}
