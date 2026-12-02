import { ArrowRight, ChevronDown } from 'lucide-react'
import { useEffect, useRef, type CSSProperties } from 'react'
import { Link } from 'react-router-dom'
import { GREETINGS, LANGS } from './content'
import { SectionLink } from './LandingNav'
import { useReducedMotion } from './motion'
import { NeuralField } from './NeuralField'

const HEADLINE = ['UNDERSTANDING', 'HUMAN', 'LANGUAGE', 'THROUGH']
const v = (o: Record<string, string | number>) => o as CSSProperties

/** Writes the scroll offset into a CSS variable (no React re-render); landing.css turns it into parallax. */
function useHeroParallax(reduced: boolean) {
  const ref = useRef<HTMLElement>(null)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    if (reduced) { el.style.removeProperty('--sy'); return }
    let raf = 0
    const on = () => {
      if (raf) return
      raf = requestAnimationFrame(() => {
        raf = 0
        const y = window.scrollY
        if (y < window.innerHeight * 1.3) el.style.setProperty('--sy', String(Math.round(y)))
      })
    }
    on()
    window.addEventListener('scroll', on, { passive: true })
    return () => { window.removeEventListener('scroll', on); cancelAnimationFrame(raf) }
  }, [reduced])
  return ref
}

export function Hero() {
  const reduced = useReducedMotion()
  const ref = useHeroParallax(reduced)
  return (
    <section ref={ref} id="top" aria-labelledby="hero-title" className="relative isolate flex min-h-[min(100svh,960px)] flex-col overflow-hidden">
      <div className="hero-backdrop" aria-hidden="true" />
      <div className="hero-grid" aria-hidden="true" />
      <div className="parallax-field absolute inset-x-0 bottom-0 h-[70%] opacity-90 sm:h-full lg:inset-y-0 lg:left-auto lg:right-[-6%] lg:h-auto lg:w-[64%] lg:opacity-100" aria-hidden="true">
        <NeuralField className="block size-full" />
      </div>
      <div className="hero-scrim" aria-hidden="true" />

      <div className="parallax-content relative z-10 mx-auto flex w-full max-w-7xl flex-1 flex-col justify-center px-5 pb-20 pt-28 sm:px-8 lg:pb-16 lg:pt-20">
        <div className="hero-in inline-flex w-fit max-w-full items-center gap-2.5 rounded-full border border-line-strong bg-ink-900/70 py-1 pl-2.5 pr-3.5 backdrop-blur" style={v({ '--d': '0ms' })}>
          <span className="live-dot size-1.5 shrink-0 rounded-full bg-cyan-glow text-cyan-glow" aria-hidden="true" />
          <span className="truncate font-mono text-[10.5px] tracking-[0.16em] text-fog">ECHO NLP LAB 2.0<span className="hidden text-mist sm:inline"> · MULTILINGUAL INTELLIGENCE RESEARCH LAB</span></span>
        </div>

        <h1 id="hero-title" className="hero-title mt-7 max-w-[15ch] font-semibold text-snow">
          {HEADLINE.map((w, i) => <span key={w}><span className="hero-word" style={v({ '--i': i })}>{w}</span>{' '}</span>)}
          <span className="hero-word text-aurora" style={v({ '--i': HEADLINE.length })}>INTELLIGENCE.</span>
        </h1>

        <p className="hero-in mt-7 max-w-xl text-[15.5px] leading-relaxed text-fog sm:text-[16.5px]" style={v({ '--d': '650ms' })}>
          ECHO is a multilingual NLP research laboratory for Kannada, Tamil, Malayalam, Telugu and English as people actually write them:
          in native script, in Latin letters, and mixed inside a single sentence. Every engine is an inspectable model trained in this project,
          evaluated on held-out data and recorded in a model registry.
        </p>

        <div className="hero-in mt-9 flex flex-wrap items-center gap-3" style={v({ '--d': '800ms' })}>
          <Link to="/lab" className="cta-primary inline-flex h-12 items-center gap-2.5 rounded-xl px-6 text-[13.5px] font-semibold tracking-[0.08em] text-white">
            ENTER ECHO NLP LAB<ArrowRight className="size-4" aria-hidden="true" />
          </Link>
          <SectionLink id="capabilities" className="cta-ghost inline-flex h-12 items-center gap-2 rounded-xl border border-line-strong bg-ink-900/50 px-5 text-[13.5px] font-medium text-fog backdrop-blur">
            Explore research<ChevronDown className="size-4" aria-hidden="true" />
          </SectionLink>
        </div>

        <ul className="hero-in mt-12 flex flex-wrap gap-x-5 gap-y-2" style={v({ '--d': '950ms' })} aria-label="Languages covered">
          {LANGS.map((l) => (
            <li key={l.id} className="flex items-center gap-2 text-[12.5px] text-mist">
              <span className="size-1.5 rounded-full" style={{ background: l.color, boxShadow: `0 0 10px ${l.color}` }} aria-hidden="true" />{l.name}
            </li>
          ))}
        </ul>
      </div>

      <div className="marquee relative z-10 overflow-hidden border-y border-line bg-ink-950/40 py-3 backdrop-blur-sm" aria-hidden="true">
        <div className="marquee-track">
          {[0, 1].map((k) => (
            <div key={k} className="flex shrink-0 items-center">
              {[...GREETINGS, ...GREETINGS].map((g, i) => (
                <span key={i} className="flex items-center whitespace-nowrap pl-10 text-[15px] text-fog/70">
                  {g}<span className="ml-10 size-1 rounded-full bg-violet-soft/40" />
                </span>
              ))}
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}
