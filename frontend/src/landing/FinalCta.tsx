import { ArrowRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Mark } from '../components/brand'
import { Reveal } from './Reveal'
import { NeuralField } from './NeuralField'

export function FinalCta() {
  return (
    <section aria-labelledby="cta-title" className="relative isolate overflow-hidden border-t border-line">
      <div className="absolute inset-0 opacity-40" aria-hidden="true"><NeuralField className="block size-full" interactive={false} label={false} /></div>
      <div className="cta-orb" aria-hidden="true" />
      <div className="absolute inset-0 bg-[radial-gradient(70%_80%_at_50%_50%,transparent,var(--color-ink-950)_85%)]" aria-hidden="true" />
      <Reveal className="relative mx-auto flex max-w-3xl flex-col items-center px-5 py-32 text-center sm:px-8 lg:py-44">
        <span className="grid size-14 place-items-center rounded-2xl border border-line-strong bg-ink-900/80 shadow-[0_0_60px_-10px_rgb(124_108_246/0.6)]"><Mark className="size-8" /></span>
        <h2 id="cta-title" className="mt-8 text-[clamp(2rem,5vw,3.75rem)] font-semibold leading-[1.02] tracking-[-0.035em] text-snow">
          Step inside the <span className="text-aurora">laboratory.</span>
        </h2>
        <p className="mt-5 max-w-xl text-[15.5px] leading-relaxed text-fog">
          Type a sentence the way you would send it to a friend and watch every tool take it apart, with the evidence behind each answer.
        </p>
        <div className="mt-10 flex flex-wrap items-center justify-center gap-3">
          <Link to="/lab" className="cta-primary inline-flex h-12 items-center gap-2.5 rounded-xl px-7 text-[13.5px] font-semibold tracking-[0.08em] text-white">
            ENTER ECHO NLP LAB<ArrowRight className="size-4" aria-hidden="true" />
          </Link>
          <Link to="/lab/language" className="cta-ghost inline-flex h-12 items-center rounded-xl border border-line-strong bg-ink-900/50 px-5 text-[13.5px] font-medium text-fog">
            Try the language detector
          </Link>
        </div>
      </Reveal>
    </section>
  )
}

export function LandingFooter() {
  return (
    <footer className="border-t border-line">
      <div className="mx-auto flex max-w-7xl flex-col gap-4 px-5 py-8 text-[12px] text-mist sm:px-8 xl:flex-row xl:items-center xl:justify-between">
        <span className="flex items-center gap-2"><Mark className="size-4" />ECHO NLP Lab 2.0 · Multilingual Intelligence Research Lab · classical ML, no external AI APIs</span>
        <span>Data: Dakshina (CC BY-SA 4.0) · Aksharantar (CC BY / CC0) · DravidianCodeMix (CC BY 4.0) · Tatoeba (CC BY 2.0 FR)</span>
      </div>
    </footer>
  )
}
