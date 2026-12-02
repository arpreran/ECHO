import { ArrowRight } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Mark } from '../components/brand'
import { SECTIONS } from './content'
import { scrollToId } from './motion'

/** In-page link that scrolls smoothly (instantly under reduced motion) and still works as a plain anchor. */
export function SectionLink({ id, className, children }: { id: string; className?: string; children: ReactNode }) {
  return <a href={`#${id}`} className={className} onClick={(e) => { e.preventDefault(); scrollToId(id) }}>{children}</a>
}

export function LandingNav() {
  const [scrolled, setScrolled] = useState(false)
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 24)
    on()
    window.addEventListener('scroll', on, { passive: true })
    return () => window.removeEventListener('scroll', on)
  }, [])
  return (
    <header className={`fixed inset-x-0 top-0 z-50 transition-[background-color,border-color] duration-300 ${scrolled ? 'border-b border-line bg-ink-950/75 backdrop-blur-xl' : 'border-b border-transparent'}`}>
      <nav aria-label="Primary" className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-5 sm:px-8">
        <Link to="/" className="flex items-center gap-2.5 rounded-md" aria-label="ECHO NLP Lab 2.0 home">
          <span className="grid size-8 place-items-center rounded-lg border border-line-strong bg-ink-900/80"><Mark className="size-5" /></span>
          <span className="leading-none">
            <span className="block text-[13px] font-semibold tracking-[0.22em] text-snow">ECHO</span>
            <span className="mt-1 block font-mono text-[9.5px] tracking-[0.16em] text-mist">NLP LAB 2.0</span>
          </span>
        </Link>
        <ul className="hidden items-center gap-1 md:flex">
          {SECTIONS.map((s) => (
            <li key={s.id}><SectionLink id={s.id} className="rounded-md px-3 py-2 text-[13px] text-fog transition-colors hover:text-snow">{s.label}</SectionLink></li>
          ))}
        </ul>
        <Link to="/lab" className="cta-ghost inline-flex h-9 items-center gap-1.5 rounded-lg border border-line-strong bg-ink-900/60 px-3.5 text-[13px] font-medium text-snow">
          Enter the lab<ArrowRight className="size-3.5" aria-hidden="true" />
        </Link>
      </nav>
    </header>
  )
}
