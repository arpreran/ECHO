import { ArrowRight, Boxes, Database, Languages, Layers, ShieldCheck, Smile, Trophy, Type } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Logo } from '../components/brand'
import { pct, useAsync } from '../components/ui'
import { api2 } from '../lib/api'

const CAPS = [
  { icon: Languages, title: 'Language identification', body: 'Kannada, Tamil, Malayalam, Telugu and English in native script, Latin letters or both, with calibrated probabilities and abstention when the evidence is weak.', to: '/lab/language' },
  { icon: Layers, title: 'Code-mixing analysis', body: 'Token-level languages with character offsets, switch points, and CMI, M-index and I-index with documented definitions.', to: '/lab/code-mixing' },
  { icon: Type, title: 'Transliteration', body: 'Romanized to native script for four Dravidian languages, with ranked alternatives for ambiguous words.', to: '/lab/transliteration' },
  { icon: Smile, title: 'Explainable sentiment', body: 'Per-language classifiers whose every prediction decomposes exactly into feature contributions.', to: '/lab/sentiment' },
  { icon: Trophy, title: 'Benchmarking', body: 'Old and new models scored by the same code on the same leakage-checked test data, with confidence intervals and calibration.', to: '/lab/benchmarks' },
  { icon: Boxes, title: 'Model registry', body: 'Every artifact with its training data, hyperparameters, checksums and the source file of each metric.', to: '/lab/registry' },
]

export function Landing() {
  const b = useAsync(() => api2.lidBenchmarks())
  const s = b.data?.sentence_slices
  const stats = s ? [
    ['Test sentences', s.all?.['v2.0']?.n?.toLocaleString() ?? '—'],
    ['Romanized macro-F1', s.romanized_clean?.['v2.0']?.macro_f1?.toFixed(3) ?? '—'],
    ['Calibration error (ECE)', s.romanized_clean?.['v2.0']?.ece?.toFixed(4) ?? '—'],
    ['Accuracy, 1–3 words (accepted)', pct(s.romanized_short_1to3_clean?.['v2.0']?.accuracy_unflagged ?? null)],
  ] : null
  return (
    <div className="min-h-screen">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <Logo to="/" sub="Multilingual Intelligence Research Lab" />
        <nav className="flex items-center gap-1 text-[13px]">
          <Link to="/lab/methodology" className="focus-ring hidden rounded-md px-3 py-1.5 text-mist hover:text-snow sm:inline">Methodology</Link>
          <Link to="/lab/benchmarks" className="focus-ring hidden rounded-md px-3 py-1.5 text-mist hover:text-snow sm:inline">Benchmarks</Link>
          <Link to="/lab" className="focus-ring inline-flex h-8 items-center gap-1.5 rounded-md bg-violet-glow px-3 font-medium text-white hover:bg-[#8b7cff]">Open the lab<ArrowRight className="size-3.5" /></Link>
        </nav>
      </header>

      <section className="mx-auto max-w-6xl px-6 pb-16 pt-16 sm:pt-24">
        <div className="eyebrow mb-4 text-violet-soft">ECHO · NLP Lab 2.0</div>
        <h1 className="max-w-3xl text-[40px] font-semibold leading-[1.08] tracking-[-0.03em] text-snow sm:text-[54px]">
          Language intelligence for the way South India actually types.
        </h1>
        <p className="mt-5 max-w-2xl text-[15px] leading-relaxed text-fog">
          ECHO is a research lab for Romanized and code-mixed Dravidian text: language identification, code-mixing, transliteration and text analytics.
          Every engine is a classical, inspectable model trained in this project, and every number shown is read from an experiment output file.
        </p>
        <div className="mt-8 flex flex-wrap gap-3">
          <Link to="/lab/language" className="focus-ring inline-flex h-10 items-center gap-2 rounded-md bg-violet-glow px-4 text-sm font-medium text-white hover:bg-[#8b7cff]">Try the language detector<ArrowRight className="size-4" /></Link>
          <Link to="/lab" className="focus-ring inline-flex h-10 items-center gap-2 rounded-md border border-line-strong bg-ink-850 px-4 text-sm text-fog hover:text-snow">Research dashboard</Link>
        </div>

        <div className="mt-14 grid overflow-hidden rounded-lg border border-line sm:grid-cols-2 lg:grid-cols-4">
          {(stats ?? [['', ''], ['', ''], ['', ''], ['', '']]).map(([k, v], i) => (
            <div key={i} className="border-line bg-ink-850 px-5 py-4 [&:not(:last-child)]:border-b sm:[&:nth-child(odd)]:border-r lg:border-b-0 lg:[&:not(:last-child)]:border-r">
              {stats ? <><div className="eyebrow">{k}</div><div className="num mt-2 text-[24px] text-snow">{v}</div></> : <><div className="skeleton h-3 w-24" /><div className="skeleton mt-3 h-6 w-16" /></>}
            </div>
          ))}
        </div>
        <p className="mt-2 text-[11.5px] text-mist">LID v2.0 on the cleaned, leakage-checked test split. Live from <code className="text-fog">/api/nlp/benchmarks/lid</code>.</p>
      </section>

      <section className="border-y border-line bg-ink-900/60">
        <div className="mx-auto grid max-w-6xl gap-px bg-line sm:grid-cols-2 lg:grid-cols-3">
          {CAPS.map(({ icon: Icon, title, body, to }) => (
            <Link key={title} to={to} className="focus-ring group bg-ink-900 p-6 transition-colors hover:bg-ink-850">
              <Icon className="size-5 text-violet-soft" strokeWidth={1.75} />
              <h3 className="mt-4 flex items-center gap-1.5 text-[14px] font-semibold text-snow">{title}<ArrowRight className="size-3.5 opacity-0 transition group-hover:translate-x-0.5 group-hover:opacity-100" /></h3>
              <p className="mt-1.5 text-[13px] leading-relaxed text-mist">{body}</p>
            </Link>
          ))}
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-8 px-6 py-16 md:grid-cols-3">
        {[[ShieldCheck, 'Abstains instead of guessing', 'When calibrated confidence is below a threshold chosen on validation data, ECHO answers “uncertain” and shows its best guess separately.'],
          [Database, 'Licensed, traceable data', 'Dakshina, Aksharantar, DravidianCodeMix and Tatoeba, with checksums, provenance per row and leakage-free splits.'],
          [Trophy, 'Honest comparisons', 'Where the new model lost to the old one, the old component stays in production, and the result is reported.']].map(([Icon, t, d]) => {
          const I = Icon as typeof ShieldCheck
          return <div key={t as string}><I className="size-5 text-cyan-glow" strokeWidth={1.75} /><h3 className="mt-3 text-[14px] font-semibold text-snow">{t as string}</h3><p className="mt-1.5 text-[13px] leading-relaxed text-mist">{d as string}</p></div>
        })}
      </section>

      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-6 text-[12px] text-mist">
          <span>ECHO — Multilingual Intelligence Research Lab · classical ML, no external AI APIs</span>
          <span>Data: Dakshina (CC BY-SA 4.0) · Aksharantar (CC BY / CC0) · DravidianCodeMix (CC BY 4.0) · Tatoeba (CC BY 2.0 FR)</span>
        </div>
      </footer>
    </div>
  )
}
