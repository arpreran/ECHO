import type { ReactNode } from 'react'
import { Reveal } from './Reveal'

export function SectionHeading({ id, eyebrow, title, lead, center }: { id: string; eyebrow: string; title: ReactNode; lead?: ReactNode; center?: boolean }) {
  return (
    <Reveal className={center ? 'mx-auto max-w-3xl text-center' : 'max-w-3xl'}>
      <div className={`flex items-center gap-3 ${center ? 'justify-center' : ''}`}>
        <span className="h-px w-8 bg-gradient-to-r from-transparent to-violet-soft" aria-hidden="true" />
        <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-violet-soft">{eyebrow}</span>
      </div>
      <h2 id={id} className="mt-5 text-[clamp(1.9rem,4.2vw,3.25rem)] font-semibold leading-[1.05] tracking-[-0.03em] text-snow">{title}</h2>
      {lead && <p className="mt-5 text-[15.5px] leading-relaxed text-fog">{lead}</p>}
    </Reveal>
  )
}
