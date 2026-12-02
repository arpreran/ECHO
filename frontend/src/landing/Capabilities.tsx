import { ArrowUpRight } from 'lucide-react'
import type { PointerEvent } from 'react'
import { Link } from 'react-router-dom'
import { useAsync } from '../components/ui'
import { api2, type ModuleStatus } from '../lib/api'
import { CAPABILITIES, type Capability } from './content'
import { Reveal } from './Reveal'
import { SectionHeading } from './SectionHeading'

const STATUS_STYLE: Record<string, string> = {
  COMPLETE: 'border-pos/30 bg-pos/10 text-pos',
  EXPERIMENTAL: 'border-warn/30 bg-warn/10 text-warn',
  PARTIAL: 'border-violet-soft/30 bg-violet-glow/10 text-violet-soft',
  PLANNED: 'border-line-strong bg-white/5 text-mist',
}

/** Moves the card's light to the pointer by writing CSS variables (no re-render). */
function follow(e: PointerEvent<HTMLElement>) {
  const r = e.currentTarget.getBoundingClientRect()
  e.currentTarget.style.setProperty('--mx', `${e.clientX - r.left}px`)
  e.currentTarget.style.setProperty('--my', `${e.clientY - r.top}px`)
}

export function Capabilities() {
  const mods = useAsync(() => api2.modules())
  const byId = Object.fromEntries((mods.data ?? []).map((m) => [m.id, m])) as Record<string, ModuleStatus>
  return (
    <section id="capabilities" tabIndex={-1} aria-labelledby="capabilities-title" className="relative border-y border-line bg-ink-900/40 outline-none">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(50%_40%_at_50%_0%,rgb(124_108_246/0.08),transparent_70%)]" aria-hidden="true" />
      <div className="relative mx-auto max-w-7xl px-5 py-28 sm:px-8 lg:py-36">
        <SectionHeading id="capabilities-title" eyebrow="Research capabilities" title={<>Nine instruments.<br /><span className="text-mist">One laboratory.</span></>}
          lead="Each capability is a page in the lab and an endpoint in the API. The status on every card is read live from the module registry, so it changes only when the evidence does." />
        <div className="mt-14 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {CAPABILITIES.map((c, i) => <Reveal key={c.id} delay={(i % 3) * 90}><Card c={c} n={i + 1} mod={byId[c.id]} loading={mods.loading} /></Reveal>)}
        </div>
        <Reveal className="mt-8 flex flex-wrap gap-x-8 gap-y-2 text-[12px] text-mist">
          <span><b className="font-medium text-pos">COMPLETE</b> evaluated on held-out labelled data, with automated tests</span>
          <span><b className="font-medium text-warn">EXPERIMENTAL</b> working, but no labelled data exists yet to measure its quality</span>
          <span>Emotion, NER and POS tagging are planned and not shown.</span>
        </Reveal>
      </div>
    </section>
  )
}

function Card({ c, n, mod, loading }: { c: Capability; n: number; mod?: ModuleStatus; loading: boolean }) {
  const Icon = c.icon
  return (
    <Link to={c.to} onPointerMove={follow} aria-label={`${c.title}${mod ? `, status ${mod.status.toLowerCase()}` : ''}: open in the lab`}
      className="spot group flex h-full flex-col rounded-2xl border border-line bg-ink-900/80 p-6">
      <div className="flex items-start justify-between">
        <span className="spot-icon grid size-11 place-items-center rounded-xl border border-line-strong bg-ink-800 text-violet-soft">
          <Icon className="size-5" strokeWidth={1.6} aria-hidden="true" />
        </span>
        <span className="font-mono text-[11px] text-mist">{String(n).padStart(2, '0')}</span>
      </div>
      <h3 className="mt-6 flex items-center gap-1.5 text-[16px] font-semibold tracking-tight text-snow">
        {c.title}<ArrowUpRight className="spot-arrow size-4 text-violet-soft" aria-hidden="true" />
      </h3>
      <p className="mt-2 flex-1 text-[13.5px] leading-relaxed text-mist">{c.body}</p>
      <div className="mt-6 flex items-center justify-between gap-3 border-t border-line pt-4">
        <code className="truncate font-mono text-[10.5px] text-mist/80">{c.endpoint}</code>
        {mod ? <span className={`shrink-0 rounded-full border px-2 py-0.5 font-mono text-[9.5px] tracking-[0.1em] ${STATUS_STYLE[mod.status] ?? STATUS_STYLE.PLANNED}`}>{mod.status}</span>
          : loading ? <span className="skeleton h-4 w-20 shrink-0" /> : null}
      </div>
    </Link>
  )
}
