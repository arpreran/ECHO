import { ArrowUpRight, RotateCw } from 'lucide-react'
import { useCallback, useEffect, useState, type CSSProperties } from 'react'
import { Link } from 'react-router-dom'
import { api2, type CodeMixV2Result } from '../lib/api'
import { LANG_BY_ID, LIVE_SAMPLES } from './content'
import { Reveal } from './Reveal'
import { SectionHeading } from './SectionHeading'

const FACTS = [
  ['5 + 1', 'language classes', 'Kannada, Tamil, Malayalam, Telugu, English, and Other Indic'],
  ['3', 'ways of writing', 'native script, Latin letters, and both in one sentence'],
  ['0', 'external AI APIs', 'every prediction is made by models in this repository'],
]

export function About() {
  return (
    <section id="about" tabIndex={-1} aria-labelledby="about-title" className="relative mx-auto max-w-7xl px-5 py-28 outline-none sm:px-8 lg:py-36">
      <div className="grid items-start gap-14 lg:grid-cols-[1.05fr_1fr] lg:gap-20">
        <div>
          <SectionHeading id="about-title" eyebrow="About ECHO" title={<>Language, as it is <span className="text-aurora">actually typed.</span></>} />
          <Reveal delay={100}>
            <p className="mt-6 text-[15.5px] leading-relaxed text-fog">
              Across South India a single message often moves between languages and scripts: Kannada written in Latin letters,
              an English noun in the middle of a Tamil sentence, a Malayalam verb ending attached to an English word.
              Most language tools assume one language and one script per text. ECHO is built for the mixture.
            </p>
            <p className="mt-4 text-[15.5px] leading-relaxed text-fog">
              It is a research laboratory, not a chatbot. Each tool shows its evidence (probabilities, token offsets, feature weights)
              and answers <em className="not-italic text-snow">uncertain</em> instead of guessing when the evidence is weak.
            </p>
          </Reveal>
          <Reveal delay={200} className="mt-10 grid gap-px overflow-hidden rounded-2xl border border-line bg-line sm:grid-cols-3">
            {FACTS.map(([n, k, d]) => (
              <div key={k} className="bg-ink-900/90 p-5">
                <div className="text-[30px] font-semibold leading-none tracking-tight text-snow">{n}</div>
                <div className="mt-2 font-mono text-[10.5px] uppercase tracking-[0.14em] text-violet-soft">{k}</div>
                <p className="mt-2 text-[12.5px] leading-snug text-mist">{d}</p>
              </div>
            ))}
          </Reveal>
        </div>
        <Reveal delay={150}><LiveSample /></Reveal>
      </div>
    </section>
  )
}

/** Sends a sample sentence to the running backend (about 5 ms of CPU) and shows exactly what comes back. */
function LiveSample() {
  const [idx, setIdx] = useState(0)
  const [state, setState] = useState<{ data: CodeMixV2Result | null; error: boolean; loading: boolean }>({ data: null, error: false, loading: true })
  const text = LIVE_SAMPLES[idx].text

  const run = useCallback(() => {
    let alive = true
    setState((s) => ({ ...s, loading: true, error: false }))
    api2.codeMixing(text).then((d) => alive && setState({ data: d, error: false, loading: false }))
      .catch(() => alive && setState({ data: null, error: true, loading: false }))
    return () => { alive = false }
  }, [text])
  useEffect(run, [run])

  const d = state.data
  const m = d?.metrics
  const s = d?.sentence
  const sentenceLabel = s ? (s.status === 'predicted' ? LANG_BY_ID[s.label ?? '']?.name ?? s.label : `Uncertain (best guess ${LANG_BY_ID[s.forced_label ?? '']?.name ?? s.forced_label ?? '—'})`) : null

  return (
    <div className="relative overflow-hidden rounded-2xl border border-line-strong bg-ink-900/80 shadow-[0_30px_80px_-30px_rgb(124_108_246/0.35)]">
      <div className="pointer-events-none absolute -right-24 -top-24 size-64 rounded-full bg-violet-glow/15 blur-3xl" aria-hidden="true" />
      <div className="flex items-center justify-between border-b border-line px-5 py-3.5">
        <div className="flex items-center gap-2.5">
          <span className={`size-1.5 rounded-full ${state.error ? 'bg-warn' : 'live-dot bg-pos text-pos'}`} aria-hidden="true" />
          <span className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-fog">Live analysis</span>
        </div>
        <span className="font-mono text-[10.5px] text-mist">LID v2.0 · code-mixing</span>
      </div>

      <div className="flex flex-wrap gap-1.5 px-5 pt-4" role="group" aria-label="Sample sentence">
        {LIVE_SAMPLES.map((x, i) => (
          <button key={x.text} type="button" aria-pressed={i === idx} onClick={() => setIdx(i)}
            className={`rounded-full border px-3 py-1 text-[11.5px] transition-colors ${i === idx ? 'border-violet-soft/50 bg-violet-glow/15 text-snow' : 'border-line text-mist hover:border-line-strong hover:text-fog'}`}>
            {x.lang}
          </button>
        ))}
      </div>

      <div className="px-5 pb-5 pt-4" aria-live="polite" aria-busy={state.loading}>
        <p data-testid="live-sample-text" className="text-[17px] leading-snug text-snow">“{text}”</p>

        <div className="mt-5 flex min-h-[62px] flex-wrap gap-2">
          {state.loading && Array.from({ length: 7 }, (_, i) => <span key={i} className="skeleton h-[54px] w-16" />)}
          {!state.loading && d && d.tokens.map((t, i) => {
            const L = LANG_BY_ID[t.label ?? ''] ?? { name: t.label ?? 'unknown', color: '#71717a' }
            return (
              <span key={`${idx}-${i}`} className="token-in flex flex-col items-center rounded-lg border px-2.5 py-1.5" style={{ '--i': i, borderColor: `${L.color}40`, background: `${L.color}10` } as CSSProperties} title={`${t.token}: ${L.name}${t.uncertain ? ' (uncertain)' : ''}`}>
                <span className="text-[14px] text-snow">{t.token}</span>
                <span className="mt-0.5 font-mono text-[9.5px] uppercase tracking-wider" style={{ color: L.color }}>{t.label === 'univ' ? '·' : t.label}{t.uncertain ? '?' : ''}</span>
              </span>
            )
          })}
          {!state.loading && state.error && (
            <div className="flex w-full flex-wrap items-center justify-between gap-3 rounded-lg border border-warn/30 bg-warn/5 px-4 py-3 text-[12.5px] text-fog">
              The analysis engine is not reachable right now, so no output is shown. Start the backend to see live results.
              <button type="button" onClick={run} className="inline-flex items-center gap-1.5 rounded-md border border-line-strong px-2.5 py-1 text-[12px] text-snow hover:bg-white/5"><RotateCw className="size-3.5" aria-hidden="true" />Retry</button>
            </div>
          )}
        </div>

        {d && m && (
          <dl className="mt-5 grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-line bg-line sm:grid-cols-4">
            {[
              ['Sentence', sentenceLabel ?? '—', s?.probability != null && s.status === 'predicted' ? `p = ${s.probability.toFixed(2)}` : s?.status ?? ''],
              ['CMI', m.cmi != null ? m.cmi.toFixed(1) : '—', 'code-mixing index'],
              ['M-index', m.m_index != null ? m.m_index.toFixed(2) : '—', 'multilingual index'],
              ['Switches', m.switch_points != null ? String(m.switch_points) : '—', 'switch points'],
            ].map(([k, val, sub]) => (
              <div key={k} className="bg-ink-900 px-3.5 py-3">
                <dt className="font-mono text-[9.5px] uppercase tracking-[0.14em] text-mist">{k}</dt>
                <dd className="mt-1 truncate text-[14.5px] font-medium text-snow" title={String(val)}>{val}</dd>
                <dd className="mt-0.5 truncate text-[11px] text-mist">{sub}</dd>
              </div>
            ))}
          </dl>
        )}

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
          <p className="max-w-sm text-[11.5px] leading-snug text-mist">
            Computed just now by the ECHO backend (<code className="whitespace-nowrap text-fog">POST /api/nlp/code-mixing</code>). Nothing on this card is pre-written, so it shows the model's mistakes too.
          </p>
          <Link to={`/lab/code-mixing?text=${encodeURIComponent(text)}`} className="inline-flex items-center gap-1 text-[12.5px] font-medium text-violet-soft hover:text-snow">
            Open in the analyzer<ArrowUpRight className="size-3.5" aria-hidden="true" />
          </Link>
        </div>
      </div>
    </div>
  )
}
