import { Check } from 'lucide-react'
import { Fragment } from 'react'
import { PRINCIPLES, STACK } from './content'
import { Reveal } from './Reveal'
import { SectionHeading } from './SectionHeading'

const LAYER_TINT = ['#a89bff', '#22d3ee', '#4ade80', '#f5b14c']

export function Architecture() {
  return (
    <section id="architecture" tabIndex={-1} aria-labelledby="architecture-title" className="relative border-t border-line bg-ink-900/40 outline-none">
      <div className="relative mx-auto grid max-w-7xl gap-16 px-5 py-28 sm:px-8 lg:grid-cols-[1fr_1.1fr] lg:gap-20 lg:py-36">
        <div>
          <SectionHeading id="architecture-title" eyebrow="Technologies & architecture" title={<>A transparent stack, <span className="text-mist">end to end.</span></>}
            lead="A request travels from the browser to a typed API, into engines that load their trained models once at start-up, and back. Nothing leaves the machine." />
          <Reveal as="ul" delay={150} className="mt-10 space-y-4">
            {PRINCIPLES.map((p) => (
              <li key={p} className="flex gap-3 text-[14px] leading-relaxed text-fog">
                <span className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full border border-pos/30 bg-pos/10"><Check className="size-3 text-pos" aria-hidden="true" /></span>{p}
              </li>
            ))}
          </Reveal>
        </div>
        <Reveal delay={100} className="relative">
          <div role="list" aria-label="System layers, from the browser to the model files">
            {STACK.map((l, i) => (
              <Fragment key={l.layer}>
                <div role="listitem" className="spot rounded-2xl border border-line bg-ink-900/90 p-5">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <h3 className="flex items-center gap-2.5 text-[15px] font-semibold text-snow">
                      <span className="size-2 rounded-full" style={{ background: LAYER_TINT[i], boxShadow: `0 0 12px ${LAYER_TINT[i]}` }} aria-hidden="true" />{l.layer}
                    </h3>
                    <span className="font-mono text-[10.5px] text-mist">{l.note}</span>
                  </div>
                  <ul className="mt-4 flex flex-wrap gap-1.5">
                    {l.items.map((t) => <li key={t} className="rounded-md border border-line-strong bg-ink-800/80 px-2.5 py-1 text-[12px] text-fog">{t}</li>)}
                  </ul>
                </div>
                {i < STACK.length - 1 && <div className="flow" aria-hidden="true" />}
              </Fragment>
            ))}
          </div>
        </Reveal>
      </div>
    </section>
  )
}
