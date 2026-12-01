import { ArrowRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { ErrorState, Loading, Panel, pct, Stat, useAsync } from '../components/ui'
import { api2 } from '../lib/api'
import { PageHeader } from './LabLayout'
import { ModuleBadge, Note } from './v2'

export function Overview() {
  const mods = useAsync(() => api2.modules())
  const bench = useAsync(() => api2.lidBenchmarks())
  const s = bench.data?.sentence_slices
  const cell = (slice: string, sys: string) => s?.[slice]?.[sys]
  return (
    <div>
      <PageHeader eyebrow="ECHO NLP Lab 2.0" title="Multilingual Intelligence & Computational Linguistics Platform">
        A research lab for Kannada, Tamil, Malayalam, Telugu and English, in native script, in Latin letters and mixed together. The central contribution is
        language identification and code-mixing analysis for romanized Dravidian text. Every model is classical and trained in this project; no generative
        AI or external API is used by the lab, and every number on these pages is read from an experiment output file.
      </PageHeader>

      {bench.loading ? <Loading /> : bench.error ? <ErrorState error={bench.error} onRetry={bench.reload} /> : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Romanized LID macro-F1 (v2.0)" value={cell('romanized_clean', 'v2.0')?.macro_f1.toFixed(3) ?? '—'} hint={`v1.1: ${cell('romanized_clean', 'v1.1')?.macro_f1.toFixed(3) ?? '—'} · ${cell('romanized_clean', 'v2.0')?.n.toLocaleString() ?? ''} test sentences`} />
            <Stat label="1–3-word inputs accuracy (v2.0)" value={pct(cell('romanized_short_1to3_clean', 'v2.0')?.accuracy)} hint={`v1.1: ${pct(cell('romanized_short_1to3_clean', 'v1.1')?.accuracy)}; v2 abstains on ${pct(cell('romanized_short_1to3_clean', 'v2.0')?.flagged_share)}`} />
            <Stat label="Informal comments (DravidianCodeMix)" value={pct(cell('romanized_informal_dcm', 'v2.0')?.accuracy)} hint={`v1.1: ${pct(cell('romanized_informal_dcm', 'v1.1')?.accuracy)}`} />
            <Stat label="Calibration error (ECE)" value={cell('romanized_clean', 'v2.0')?.ece?.toFixed(4) ?? '—'} hint={`v1.1: ${cell('romanized_clean', 'v1.1')?.ece?.toFixed(4) ?? '—'} (lower is better)`} />
          </div>
          <Note>Six-class label space (en, kn, ta, ml, te, other Indic) on the cleaned, leakage-checked test split. Full slices, confidence intervals and confusion matrices: <Link to="/lab/benchmarks" className="text-cyan-300 underline">Model Benchmarking</Link>.</Note>
        </>
      )}

      <Panel className="mt-8" title="Module status" eyebrow="from /api/nlp/modules">
        {mods.loading ? <Loading /> : mods.error ? <ErrorState error={mods.error} onRetry={mods.reload} /> : (
          <div className="scroll-thin overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-mist"><tr><th className="px-2 py-1.5">Module</th><th className="px-2 py-1.5">Status</th><th className="px-2 py-1.5">Evidence</th><th className="px-2 py-1.5"></th></tr></thead>
              <tbody>{mods.data?.map((m) => (
                <tr key={m.id} className="border-t border-line/60 align-top">
                  <td className="px-2 py-2 text-white">{m.name}</td>
                  <td className="px-2 py-2"><ModuleBadge status={m.status} /></td>
                  <td className="px-2 py-2 text-fog">{m.evidence}{m.limitations.length > 0 && <div className="mt-1 text-mist">{m.limitations.join(' ')}</div>}</td>
                  <td className="px-2 py-2">{m.page && <Link to={m.page} className="focus-ring inline-flex items-center gap-1 text-cyan-300 hover:text-white">Open<ArrowRight className="size-3" /></Link>}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
        <Note>COMPLETE = implemented, integrated, tested and evaluated on held-out labelled data. EXPERIMENTAL = implemented but not adequately validated. PLANNED = not implemented (no page is shown).</Note>
      </Panel>
    </div>
  )
}
