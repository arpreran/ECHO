import { ChevronDown, ChevronRight, History } from 'lucide-react'
import { Fragment, useMemo, useState } from 'react'
import { Badge, CopyButton, Empty, ErrorState, Loading, Panel, SearchInput, Select, useAsync, type Tone } from '../components/ui'
import { api2 } from '../lib/api'
import { PageHeader } from './LabLayout'
import { KV } from './v2'

const STATUS_TONE: Record<string, Tone> = { current: 'pos', superseded: 'warn' }
const fmt = (v: number | string) => typeof v === 'number' ? (Number.isInteger(v) ? v.toLocaleString() : v.toFixed(4)) : v

export function ExperimentHistory() {
  const ex = useAsync(() => api2.experiments())
  const [q, setQ] = useState('')
  const [cat, setCat] = useState('all')
  const [status, setStatus] = useState('all')
  const [sort, setSort] = useState<'new' | 'old'>('new')
  const [open, setOpen] = useState<string | null>(null)
  const items = ex.data?.experiments ?? []
  const cats = [...new Set(items.map((e) => e.category))].sort()
  const list = useMemo(() => {
    const t = q.toLowerCase()
    const r = items.filter((e) => (cat === 'all' || e.category === cat) && (status === 'all' || (status === 'historical' ? e.status.startsWith('historical') : e.status === status))
      && (!t || `${e.title} ${e.script} ${e.models.join(' ')} ${e.dataset}`.toLowerCase().includes(t)))
    return sort === 'new' ? r : [...r].reverse()
  }, [items, q, cat, status, sort])
  return (
    <div className="space-y-5">
      <PageHeader eyebrow="Research" title="Experiment History"
        actions={<><SearchInput value={q} onChange={setQ} placeholder="Search experiments…" className="w-56" />
          <Select value={cat} onChange={setCat} options={[{ value: 'all', label: 'All categories' }, ...cats.map((c) => ({ value: c, label: c }))]} />
          <Select value={status} onChange={setStatus} options={[{ value: 'all', label: 'Any status' }, { value: 'current', label: 'Current' }, { value: 'historical', label: 'Historical' }, { value: 'superseded', label: 'Superseded' }]} />
          <Select value={sort} onChange={setSort} options={[{ value: 'new', label: 'Newest first' }, { value: 'old', label: 'Oldest first' }]} /></>}>
        Every experiment output file with its date, script, models, data and headline metrics. Historical results are preserved, never overwritten; superseded runs stay listed.
      </PageHeader>
      {ex.loading ? <Panel><Loading rows={10} /></Panel> : ex.error ? <ErrorState error={ex.error} onRetry={ex.reload} /> : list.length === 0 ? (
        <Empty icon={<History className="size-5" />} title="No experiment matches" hint="Clear the filters." />
      ) : (
        <Panel padded={false} title={`${list.length} of ${items.length} experiments`} eyebrow={`index generated ${ex.data!.generated_at.replace('T', ' ')}`}>
          <div className="scroll-thin overflow-x-auto">
            <table className="table-pro">
              <thead><tr><th className="w-8" /><th>Date</th><th>Experiment</th><th className="hidden md:table-cell">Category</th><th className="hidden lg:table-cell">Data</th><th>Status</th></tr></thead>
              <tbody>{list.map((e) => {
                const isOpen = open === e.id
                return (
                  <Fragment key={e.id}>
                    <tr className="cursor-pointer" onClick={() => setOpen(isOpen ? null : e.id)}>
                      <td><button aria-expanded={isOpen} aria-label={isOpen ? 'Collapse' : 'Expand'} className="focus-ring rounded text-mist">{isOpen ? <ChevronDown className="size-3.5" /> : <ChevronRight className="size-3.5" />}</button></td>
                      <td className="num whitespace-nowrap text-mist">{e.date.replace('T', ' ')}</td>
                      <td><span className="text-snow">{e.title}</span><div className="num text-[11px] text-mist">{e.script}</div></td>
                      <td className="hidden text-fog md:table-cell">{e.category}</td>
                      <td className="hidden max-w-[240px] text-[11.5px] text-mist lg:table-cell">{e.dataset}</td>
                      <td><Badge tone={STATUS_TONE[e.status] ?? 'neutral'} dot>{e.status.split(' (')[0]}</Badge></td>
                    </tr>
                    {isOpen && (
                      <tr><td colSpan={6} className="bg-ink-900/60">
                        <div className="grid gap-5 py-2 md:grid-cols-[1fr_1.2fr]">
                          <div className="space-y-3">
                            <KV rows={[['Models', e.models.join(', ') || '—'], ['Data', e.dataset], ['Status', e.status], ['File', <span className="num inline-flex items-center gap-1">{e.source}<CopyButton text={e.source} label="Copy path" /></span>], ['Size', `${(e.bytes / 1024).toFixed(1)} KB`]]} />
                            {e.note && <p className="text-[11.5px] text-warn/90">{e.note}</p>}
                          </div>
                          <div>
                            <div className="eyebrow mb-1.5">Headline metrics (from the file)</div>
                            <div className="grid grid-cols-1 gap-x-6 gap-y-1 sm:grid-cols-2">
                              {Object.entries(e.metrics).map(([k, v]) => <div key={k} className="flex justify-between gap-3 text-[12px]"><span className="truncate text-mist">{k.replace(/_/g, ' ')}</span><span className="num text-snow">{fmt(v)}</span></div>)}
                            </div>
                          </div>
                        </div>
                      </td></tr>
                    )}
                  </Fragment>
                )
              })}</tbody>
            </table>
          </div>
        </Panel>
      )}
    </div>
  )
}
