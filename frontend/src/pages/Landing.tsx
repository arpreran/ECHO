import { About } from '../landing/About'
import { Architecture } from '../landing/Architecture'
import { Capabilities } from '../landing/Capabilities'
import { FinalCta, LandingFooter } from '../landing/FinalCta'
import { Hero } from '../landing/Hero'
import { LandingNav } from '../landing/LandingNav'
import { Methodology } from '../landing/Methodology'
import '../landing/landing.css'

/** Public landing page at `/`. The research dashboard lives at `/lab` and is unchanged. */
export function Landing() {
  return (
    <div className="landing min-h-screen">
      <a href="#main" className="sr-only z-[60] rounded-md bg-ink-800 px-3 py-2 text-snow focus:not-sr-only focus:fixed focus:left-4 focus:top-4">Skip to content</a>
      <LandingNav />
      <main id="main">
        <Hero />
        <About />
        <Capabilities />
        <Methodology />
        <Architecture />
        <FinalCta />
      </main>
      <LandingFooter />
    </div>
  )
}
