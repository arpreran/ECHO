import { ArrowUpRight, TriangleAlert } from 'lucide-react'
import { Link } from 'react-router-dom'
import { pct, useAsync } from '../components/ui'
import { api2 } from '../lib/api'
import { METHOD_STEPS } from './content'
import { Reveal } from './Reveal'
import { SectionHeading } from './SectionHeading'

export function Methodology() {
  return (
    <section id="methodology" tabIndex={-1} aria-labelledby="methodology-title" className="relative mx-auto max-w-7xl px-5 py-28 outline-none sm:px-8 lg:py-36">
      <div className="grid gap-16 lg:grid-cols-[0.9fr_1.1fr] lg:gap-20">
        <div className="lg:sticky lg:top-28 lg:self-start">
          <SectionHeading id="methodology-title" eyebrow="Research methodology" title={<>Measured, <span className="text-aurora">not claimed.</span></>}
            lead="Every result in ECHO can be traced from the raw corpus to the number on the screen. The same six steps apply to every model in the registry." />
          <Reveal delay={150}><LiveMeasurements /></Reveal>
        </div>
        <Reveal as="ol" className="relative space-y-2">
          <span className="timeline-rail" aria-hidden="true" />
          {METHOD_STEPS.map((s) => (
            <li key={s.k} className="group relative flex gap-6 rounded-2xl p-4 pl-0 transition-colors hover:bg-white/[0.02]">
              <span className="relative z-10 grid size-10 shrink-0 place-items-center rounded-full border border-line-strong bg-ink-950 font-mono text-[11px] text-violet-soft transition-[border-color,box-shadow] duration-300 group-hover:border-violet-soft/60 group-hover:shadow-[0_0_24px_-4px_rgb(124_108_246/0.7)]">{s.k}</span>
              <div className="pt-1.5">
                <h3 className="text-[16px] font-semibold tracking-tight text-snow">{s.title}</h3>
                <p className="mt-1.5 text-[13.5px] leading-relaxed text-mist">{s.body}</p>
              </div>
            </li>
          ))}
        </Reveal>
      </div>
    </section>
  )
}

/** Real figures from the benchmark output file; hidden entirely if the backend is unreachable. */
function LiveMeasurements() {
  const b = useAsync(() => api2.lidBenchmarks())
  const s = b.data?.sentence_slices
  const v = (slice: string) => s?.[slice]?.['v2.0']
  const items = s ? [
    ['Test sentences', v('all')?.n?.toLocaleString() ?? '—'],
    ['Romanized macro-F1', v('romanized_clean')?.macro_f1?.toFixed(3) ?? '—'],
    ['Calibration error (ECE)', v('romanized_clean')?.ece?.toFixed(4) ?? '—'],
    ['1–3 words, accepted', pct(v('romanized_short_1to3_clean')?.accuracy_unflagged ?? null)],
  ] : null
  if (b.error) return null
  return (
    <div className="mt-10">
      <div className="grid grid-cols-2 gap-px overflow-hidden rounded-2xl border border-line bg-line">
        {(items ?? Array.from({ length: 4 }, () => ['', ''])).map(([k, val], i) => (
          <div key={i} className="bg-ink-900/90 px-5 py-4">
            {items ? <>
              <div className="font-mono text-[10px] uppercase tracking-[0.14em] text-mist">{k}</div>
              <div className="num mt-2 text-[24px] text-snow">{val}</div>
            </> : <><div className="skeleton h-3 w-24" /><div className="skeleton mt-3 h-6 w-16" /></>}
          </div>
        ))}
      </div>
      <p className="mt-3 text-[11.5px] leading-snug text-mist">
        LID v2.0 on the cleaned, leakage-checked test split, read live from <code className="text-fog">/api/nlp/benchmarks/lid</code>.{' '}
        <Link to="/lab/benchmarks" className="inline-flex items-center gap-0.5 text-violet-soft hover:text-snow">All benchmarks<ArrowUpRight className="size-3" aria-hidden="true" /></Link>
      </p>
      <div className="mt-6 flex gap-3 rounded-xl border border-warn/20 bg-warn/[0.04] p-4">
        <TriangleAlert className="mt-0.5 size-4 shrink-0 text-warn" aria-hidden="true" />
        <p className="text-[12.5px] leading-relaxed text-fog">
          <span className="font-medium text-snow">Known limits are published too.</span> There is no conversational Telugu data, very short inputs remain the
          hardest case, and test data comes from the same corpora as training. The lab reports these alongside every result.
        </p>
      </div>
    </div>
  )
}
