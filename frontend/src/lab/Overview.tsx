import { ArrowRight, ArrowUpRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useHealth } from '../components/brand'
import { Badge, ErrorState, Panel, pct, Skeleton, Stat, StatusDot, useAsync } from '../components/ui'
import { api2 } from '../lib/api'
import { NAV } from '../lib/nav'
import { PageHeader } from './LabLayout'
import { ModuleBadge, V2_COLOR, V2_LABEL } from './v2'

const SLICES: [string, string][] = [['romanized_clean', 'Romanized (clean)'], ['romanized_informal_dcm', 'Informal comments'], ['romanized_short_1to3_clean', '1–3 words'],
  ['romanized_single_word_clean', 'Single word'], ['native_script', 'Native script'], ['romanized_english_tatoeba', 'English']]
const LANGS = [['en', 'Latin'], ['kn', 'Kannada · Latin'], ['ta', 'Tamil · Latin'], ['ml', 'Malayalam · Latin'], ['te', 'Telugu · Latin'], ['other_indic', '8 more scripts / languages']]

export function Overview() {
  const mods = useAsync(() => api2.modules())
  const bench = useAsync(() => api2.lidBenchmarks())
  const reg = useAsync(() => api2.registry())
  const exp = useAsync(() => api2.experiments())
  const inv = useAsync(() => api2.inventory())
  const research = useAsync(() => api2.research())
  const activity = useAsync(() => api2.inferenceLog(12))
  const { health, online, latency } = useHealth()
  const s = bench.data?.sentence_slices
  const c = (sl: string, sys: string) => s?.[sl]?.[sys]
  const tl = research.data?.transliteration
  const tlBest = tl ? Object.entries(tl).sort((a, b) => b[1].dakshina_test.top1_accuracy - a[1].dakshina_test.top1_accuracy)[0] : null
  const tools = NAV.filter((n) => n.group === 'Language Intelligence' || n.group === 'Text Analysis')
  return (
    <div className="space-y-5">
      <PageHeader eyebrow="Overview" title="Research Dashboard"
        actions={<StatusDot ok={online === false ? false : health ? health.nlp_lab.lid_v2_ready : null} pulse label={online === false ? 'API offline' : health ? `API v${health.version} · ${latency ?? '—'} ms` : 'Connecting…'} />}>
        Live state of the ECHO engines, models, datasets and experiments. Every value is read from the backend and its experiment output files.
      </PageHeader>

      {bench.error ? <ErrorState error={bench.error} onRetry={bench.reload} /> : (
        <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
          {!s ? [0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-[92px]" />) : <>
            <Stat label="Romanized LID · macro-F1" value={c('romanized_clean', 'v2.0')?.macro_f1.toFixed(3)} hint={<>v1.1 {c('romanized_clean', 'v1.1')?.macro_f1.toFixed(3)} · n = {c('romanized_clean', 'v2.0')?.n.toLocaleString()}</>} />
            <Stat label="Short inputs · accuracy accepted" value={pct(c('romanized_short_1to3_clean', 'v2.0')?.accuracy_unflagged)} hint={<>abstains on {pct(c('romanized_short_1to3_clean', 'v2.0')?.flagged_share)} · forced {pct(c('romanized_short_1to3_clean', 'v2.0')?.accuracy)}</>} />
            <Stat label="Calibration error · ECE" value={c('romanized_clean', 'v2.0')?.ece?.toFixed(4)} tone="pos" hint={<>v1.1 {c('romanized_clean', 'v1.1')?.ece?.toFixed(4)} · lower is better</>} />
            <Stat label="Transliteration · best top-1" value={tlBest ? pct(tlBest[1].dakshina_test.top1_accuracy) : '—'} hint={tlBest ? <>{V2_LABEL[tlBest[0]]} · top-5 {pct(tlBest[1].dakshina_test.top5_accuracy)} · unseen words</> : 'loading'} />
          </>}
        </div>
      )}

      <Panel title="Tools" eyebrow="Quick access" padded={false}>
        <div className="grid gap-px bg-line sm:grid-cols-2 lg:grid-cols-3">
          {tools.map((t) => (
            <Link key={t.to} to={t.to} className="focus-ring group flex items-start gap-3 bg-ink-850 px-4 py-3.5 transition-colors hover:bg-ink-800">
              <span className="grid size-8 shrink-0 place-items-center rounded-md border border-line bg-ink-900 text-violet-soft"><t.icon className="size-4" strokeWidth={1.75} /></span>
              <span className="min-w-0">
                <span className="flex items-center gap-1.5 text-[13px] font-medium text-snow">{t.label}{t.status === 'experimental' && <span className="font-mono text-[9.5px] uppercase text-warn/80">exp</span>}</span>
                <span className="mt-0.5 block text-[11.5px] leading-snug text-mist">{t.description}</span>
              </span>
              <ArrowUpRight className="ml-auto size-3.5 shrink-0 text-mist opacity-0 transition group-hover:opacity-100" />
            </Link>
          ))}
        </div>
      </Panel>

      <div className="grid gap-5 xl:grid-cols-[1.4fr_1fr]">
        <Panel title="Latest evaluation: LID v2.0 vs v1.1" eyebrow="accuracy on the cleaned test split" actions={<Link to="/lab/benchmarks" className="text-[12px] text-violet-soft hover:text-snow">All results →</Link>}>
          {!s ? <div className="space-y-3">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-7" />)}</div> : (
            <div className="space-y-3">
              {SLICES.map(([k, name]) => {
                const a = c(k, 'v1.1'), b = c(k, 'v2.0')
                if (!a || !b) return null
                const d = b.accuracy - a.accuracy
                return (
                  <div key={k} className="grid grid-cols-[130px_1fr_92px] items-center gap-3">
                    <span className="truncate text-[12.5px] text-fog">{name}<span className="block num text-[10.5px] text-mist">n = {b.n.toLocaleString()}</span></span>
                    <div className="space-y-1">
                      <div className="flex items-center gap-2"><div className="h-[7px] flex-1 overflow-hidden rounded-full bg-white/[0.04]"><div className="h-full rounded-full bg-white/25" style={{ width: `${a.accuracy * 100}%` }} /></div><span className="num w-12 text-right text-[11px] text-mist">{pct(a.accuracy)}</span></div>
                      <div className="flex items-center gap-2"><div className="h-[7px] flex-1 overflow-hidden rounded-full bg-white/[0.04]"><div className="h-full rounded-full bg-violet-glow" style={{ width: `${b.accuracy * 100}%` }} /></div><span className="num w-12 text-right text-[11px] text-snow">{pct(b.accuracy)}</span></div>
                    </div>
                    <span className={`num text-right text-[12px] ${Math.abs(d) < 0.0005 ? 'text-mist' : d > 0 ? 'text-pos' : 'text-neg'}`}>{d >= 0 ? '+' : ''}{(100 * d).toFixed(1)} pp</span>
                  </div>
                )
              })}
              <div className="flex gap-4 pt-1 text-[11px] text-mist"><span className="inline-flex items-center gap-1.5"><span className="h-1.5 w-3 rounded-full bg-white/25" />v1.1 (previous)</span><span className="inline-flex items-center gap-1.5"><span className="h-1.5 w-3 rounded-full bg-violet-glow" />v2.0 (current)</span><span>forced accuracy, abstentions counted as guesses</span></div>
            </div>
          )}
        </Panel>
        <div className="space-y-5">
          <Panel title="Inference status" eyebrow="loaded engines">
            {!health ? <Skeleton className="h-24" /> : (
              <ul className="space-y-2 text-[12.5px]">
                <li className="flex justify-between"><StatusDot ok={health.nlp_lab.lid_v2_ready} label="LID v2.0 (sentence + word)" /><span className="num text-mist">6 classes</span></li>
                <li className="flex justify-between"><StatusDot ok={health.nlp_lab.lid_ready} label="LID v1.1 (token decoder, sentiment features)" /><span className="num text-mist">13 classes</span></li>
                <li className="flex justify-between"><StatusDot ok={health.nlp_lab.sentiment_models.length === 6} label="Sentiment (kn · ta · ml × LR, SVM)" /><span className="num text-mist">{health.nlp_lab.sentiment_models.length}</span></li>
                <li className="flex justify-between"><StatusDot ok={health.nlp_lab.transliteration_languages.length > 0} label="Transliteration" /><span className="num text-mist">{health.nlp_lab.transliteration_languages.join(' · ')}</span></li>
                {health.nlp_lab.errors.map((e) => <li key={e} className="text-warn">{e}</li>)}
              </ul>
            )}
          </Panel>
          <Panel title="Supported languages" eyebrow="LID v2 label space">
            <div className="grid grid-cols-2 gap-2">
              {LANGS.map(([k, scripts]) => (
                <div key={k} className="flex items-center gap-2 rounded-md border border-line bg-ink-900 px-2.5 py-1.5">
                  <span className="size-2 shrink-0 rounded-sm" style={{ background: V2_COLOR[k] }} />
                  <span className="min-w-0"><span className="block text-[12.5px] text-snow">{V2_LABEL[k]}</span><span className="block truncate text-[10.5px] text-mist">{scripts}</span></span>
                </div>
              ))}
            </div>
          </Panel>
        </div>
      </div>

      <div className="grid gap-5 xl:grid-cols-2">
        <Panel title="Modules" eyebrow="implementation status" padded={false}>
          {mods.loading ? <div className="p-4"><Skeleton className="h-40" /></div> : mods.error ? <div className="p-4"><ErrorState error={mods.error} onRetry={mods.reload} /></div> : (
            <div className="scroll-thin overflow-x-auto"><table className="table-pro">
              <thead><tr><th>Module</th><th>Status</th><th className="hidden sm:table-cell">Basis</th></tr></thead>
              <tbody>{mods.data!.map((m) => (
                <tr key={m.id}>
                  <td className="text-snow">{m.page ? <Link to={m.page} className="hover:text-violet-soft">{m.name}</Link> : m.name}</td>
                  <td><ModuleBadge status={m.status} /></td>
                  <td className="hidden max-w-[320px] text-[11.5px] text-mist sm:table-cell"><span className="line-clamp-2">{m.evidence}</span></td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </Panel>
        <Panel title="Models" eyebrow={reg.data ? `${reg.data.models.length} artifacts in the registry` : 'registry'} actions={<Link to="/lab/registry" className="text-[12px] text-violet-soft hover:text-snow">Registry →</Link>} padded={false}>
          {reg.loading ? <div className="p-4"><Skeleton className="h-40" /></div> : reg.error ? <div className="p-4"><ErrorState error={reg.error} onRetry={reg.reload} /></div> : (
            <div className="scroll-thin overflow-x-auto"><table className="table-pro">
              <thead><tr><th>Model</th><th>Version</th><th className="hidden md:table-cell">Task</th><th>Deployment</th></tr></thead>
              <tbody>{reg.data!.models.map((m) => (
                <tr key={m.id}>
                  <td><Link to={`/lab/registry/${encodeURIComponent(m.id)}`} className="num text-[12px] text-snow hover:text-violet-soft">{m.id}</Link></td>
                  <td className="num text-fog">{m.version}</td>
                  <td className="hidden text-mist md:table-cell">{m.task}</td>
                  <td><Badge tone={m.status.startsWith('served') ? 'pos' : m.status.startsWith('historical') ? 'neutral' : 'cyan'}>{m.status.split(' (')[0].split(' by')[0]}</Badge></td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </Panel>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Panel title="Latest experiments" actions={<Link to="/lab/experiments" className="text-[12px] text-violet-soft hover:text-snow">History →</Link>}>
          {exp.loading ? <Skeleton className="h-40" /> : exp.error ? <ErrorState error={exp.error} onRetry={exp.reload} /> : (
            <ol className="space-y-2.5">{exp.data!.experiments.slice(0, 6).map((e) => (
              <li key={e.id} className="grid grid-cols-[auto_1fr] gap-x-3">
                <span className="num pt-0.5 text-[11px] text-mist">{e.date.slice(5, 16).replace('T', ' ')}</span>
                <span className="min-w-0"><span className="block truncate text-[12.5px] text-snow">{e.title}</span><span className="block truncate text-[11px] text-mist">{e.category} · {e.status}</span></span>
              </li>
            ))}</ol>
          )}
        </Panel>
        <Panel title="Datasets" actions={<Link to="/lab/datasets" className="text-[12px] text-violet-soft hover:text-snow">Explorer →</Link>}>
          {inv.loading ? <Skeleton className="h-40" /> : inv.error ? <ErrorState error={inv.error} onRetry={inv.reload} /> : (
            <ul className="space-y-2">
              {inv.data!.sources.map((d) => <li key={d.id} className="flex items-baseline justify-between gap-2 text-[12.5px]"><span className="truncate text-snow">{d.name}</span><span className="shrink-0 text-[11px] text-mist">{d.licence}</span></li>)}
              <li className="border-t border-line pt-2" />
              {inv.data!.derived.map((d) => <li key={d.id} className="flex items-baseline justify-between gap-2 text-[12px]"><span className="truncate text-fog">{d.name}</span><span className="num shrink-0 text-[11px] text-mist">{d.rows != null ? d.rows.toLocaleString() : '—'}</span></li>)}
            </ul>
          )}
        </Panel>
        <Panel title="Recent activity" eyebrow="this server session · no text stored" actions={<button onClick={activity.reload} className="text-[12px] text-violet-soft hover:text-snow">Refresh</button>}>
          {activity.loading ? <Skeleton className="h-40" /> : activity.error ? <ErrorState error={activity.error} onRetry={activity.reload} /> : activity.data!.length === 0 ? (
            <div className="py-6 text-center text-[12.5px] text-mist">No requests yet. <Link to="/lab/language" className="text-violet-soft">Run the detector <ArrowRight className="inline size-3" /></Link></div>
          ) : (
            <ul className="space-y-1.5">{[...activity.data!].reverse().map((a, i) => (
              <li key={i} className="grid grid-cols-[auto_1fr_auto] items-center gap-2 text-[12px]">
                <StatusDot ok={a.ok} /><span className="num truncate text-fog">{a.endpoint}</span><span className="num text-mist">{a.ms.toFixed(1)} ms · {a.at.slice(11)}</span>
              </li>
            ))}</ul>
          )}
        </Panel>
      </div>
    </div>
  )
}
