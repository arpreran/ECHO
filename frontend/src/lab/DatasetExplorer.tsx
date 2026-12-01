import { Database, ExternalLink } from 'lucide-react'
import { useMemo, useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Badge, cx, Empty, ErrorState, Loading, Panel, SearchInput, Select, Tabs, useAsync, type Tone } from '../components/ui'
import { api2, type DatasetEntry } from '../lib/api'
import { PageHeader } from './LabLayout'
import { SampleBrowser } from './SampleBrowser'
import { KV, Note, V2_COLOR, V2_LABEL } from './v2'

const KIND_TONE: Record<string, Tone> = { source: 'cyan', processed: 'violet', augmented: 'warn', synthetic: 'warn', gold: 'neutral' }
const PALETTE = ['#93a4ff', '#2dd4bf', '#f5b14c', '#4ade80', '#fb923c', '#e879f9', '#38bdf8', '#f87171', '#a3e635', '#c084fc']
const color = (k: string, i: number) => V2_COLOR[k] ?? { positive: '#3ecf8e', negative: '#f87171', neutral: '#93a4ff' }[k] ?? PALETTE[i % PALETTE.length]
const label = (k: string) => V2_LABEL[k] ?? k.replace(/_/g, ' ')

/** Rows x columns count table with a stacked distribution bar per row. */
function CountTable({ data, rowLabel = 'Split' }: { data: Record<string, Record<string, number>>; rowLabel?: string }) {
  const raw = [...new Set(Object.values(data).flatMap((r) => Object.keys(r)))]
  // numeric buckets ('1', '2-3', '16+') in numeric order; everything else keeps first-seen order
  const cols = raw.every((c) => /^\d/.test(c)) ? [...raw].sort((x, y) => parseInt(x) - parseInt(y)) : raw
  return (
    <div className="scroll-thin overflow-x-auto">
      <table className="table-pro">
        <thead><tr><th>{rowLabel}</th>{cols.map((c) => <th key={c} className="text-right">{label(c)}</th>)}<th className="text-right">Total</th><th className="w-[28%]">Distribution</th></tr></thead>
        <tbody>{Object.entries(data).map(([r, row]) => {
          const tot = Object.values(row).reduce((a, b) => a + b, 0) || 1
          return (
            <tr key={r}>
              <td className="text-fog">{label(r)}</td>
              {cols.map((c) => <td key={c} className="num text-right text-snow">{(row[c] ?? 0).toLocaleString()}</td>)}
              <td className="num text-right text-mist">{tot.toLocaleString()}</td>
              <td><div className="flex h-2 overflow-hidden rounded-full bg-white/[0.04]">{cols.map((c, i) => row[c] ? <div key={c} title={`${label(c)} ${(100 * row[c] / tot).toFixed(1)}%`} style={{ width: `${100 * row[c] / tot}%`, background: color(c, i) }} /> : null)}</div></td>
            </tr>
          )
        })}</tbody>
      </table>
    </div>
  )
}

function Flat({ data, title }: { data: Record<string, number>; title: string }) {
  const tot = Object.values(data).reduce((a, b) => a + b, 0) || 1
  return (
    <Panel title={title} padded={false}>
      <div className="scroll-thin overflow-x-auto"><table className="table-pro"><tbody>{Object.entries(data).sort((a, b) => b[1] - a[1]).map(([k, v], i) => (
        <tr key={k}><td className="text-fog">{label(k)}</td><td className="num text-right text-snow">{v.toLocaleString()}</td><td className="w-[40%]"><div className="h-1.5 overflow-hidden rounded-full bg-white/[0.04]"><div className="h-full rounded-full" style={{ width: `${100 * v / tot}%`, background: color(k, i) }} /></div></td></tr>
      ))}</tbody></table></div>
    </Panel>
  )
}

function Detail({ d }: { d: DatasetEntry }) {
  return (
    <div className="space-y-5">
      <section className="panel rounded-lg p-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2"><h2 className="text-[17px] font-semibold text-snow">{d.name}</h2><Badge tone={KIND_TONE[d.kind]}>{d.kind}</Badge>{d.licence && <Badge>{d.licence}</Badge>}</div>
            {d.used_for && <p className="mt-1 text-[12.5px] text-mist">{d.used_for}</p>}
          </div>
          {d.rows != null && <div className="text-right"><div className="eyebrow">Samples</div><div className="num text-[22px] text-snow">{d.rows.toLocaleString()}</div></div>}
        </div>
        <div className="mt-4 grid gap-4 border-t border-line pt-4 md:grid-cols-2">
          <KV rows={[
            ['Source', d.url ? <a href={d.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-violet-soft hover:text-snow">{d.url.replace(/^https?:\/\//, '')}<ExternalLink className="size-3" /></a> : d.file ? <span className="num">{d.file}</span> : '—'],
            ['Citation', d.citation ?? '—'],
            ['Languages', d.languages ? <span className="flex flex-wrap gap-1">{d.languages.map((l) => <span key={l} className="num rounded bg-white/[0.05] px-1 text-[11px]">{l}</span>)}</span> : '—'],
          ]} />
          <KV rows={[['Annotation', d.annotation ?? '—'], ['Quality', d.quality_status ?? '—'], ...(d.checksum ? [['Checksum', <span className="num break-all text-[11px]">{d.checksum}</span>] as [string, ReactNode]] : [])]} />
        </div>
      </section>
      {d.split_by_label && <Panel title="Split × class distribution" padded={false}><CountTable data={d.split_by_label} /></Panel>}
      {d.sentiment_label_distribution && <Panel title="Sentiment labels after cleaning" eyebrow="language / split" padded={false}><CountTable data={d.sentiment_label_distribution} rowLabel="Language / split" /></Panel>}
      {d.sentiment_cleaning && (
        <Panel title="Sentiment cleaning steps" padded={false}>
          <div className="scroll-thin overflow-x-auto"><table className="table-pro"><thead><tr><th>Language</th><th className="text-right">Input</th><th className="text-right">After label filter</th><th className="text-right">Conflicts removed</th><th className="text-right">Duplicates removed</th><th className="text-right">Leakage removed</th><th className="text-right">Final</th></tr></thead>
            <tbody>{Object.entries(d.sentiment_cleaning).map(([l, c]) => <tr key={l}><td className="text-fog">{label(l)}</td>{['input', 'after_label_filter', 'conflicting_duplicates_removed', 'within_split_duplicates_removed', 'cross_split_leakage_removed', 'final'].map((k) => <td key={k} className="num text-right text-snow">{Number(c[k] ?? 0).toLocaleString()}</td>)}</tr>)}</tbody></table></div>
        </Panel>
      )}
      <div className="grid gap-5 xl:grid-cols-2">
        {d.source_by_form && <Panel title="Source × script form" padded={false}><CountTable data={d.source_by_form} rowLabel="Source" /></Panel>}
        {d.clean_vs_flagged && <Panel title="Label quality by split" padded={false}><CountTable data={d.clean_vs_flagged} /></Panel>}
        {d.length_buckets && <Panel title="Length (words) by split" padded={false}><CountTable data={d.length_buckets} /></Panel>}
        {d.by_language_split && <Panel title="Lexicon pairs by language and split" padded={false}><CountTable data={d.by_language_split} rowLabel="Language" /></Panel>}
        {d.quality_flags && <Flat title="Quality flags (rows flagged)" data={d.quality_flags} />}
        {d.dedup && <Flat title="De-duplication and leakage removal" data={d.dedup} />}
        {d.sources && <Flat title="Word sources" data={d.sources} />}
        {d.attestation && <Flat title="Attestation" data={d.attestation} />}
        {d.labels_count && <Flat title="Variants per language" data={d.labels_count} />}
        {d.token_labels && <Flat title="Gold token labels" data={d.token_labels} />}
      </div>
      {d.files && <Panel title="Gold-set files"><ul className="num space-y-1 text-[12px] text-fog">{d.files.map((f) => <li key={f}>datasets/gold/lid_v2/{f}</li>)}</ul><Note>Guidelines, sampling plan and tooling exist; no human annotations have been collected yet, so no gold results are reported anywhere in ECHO.</Note></Panel>}
    </div>
  )
}

export function DatasetExplorer() {
  const inv = useAsync(() => api2.inventory())
  const [params, setParams] = useSearchParams()
  const tab = params.get('tab') === 'samples' ? 'samples' : 'inventory'
  const [q, setQ] = useState('')
  const [kind, setKind] = useState('all')
  const all = useMemo(() => inv.data ? [...inv.data.sources, ...inv.data.derived] : [], [inv.data])
  const list = all.filter((d) => (kind === 'all' || d.kind === kind) && (!q || `${d.name} ${d.licence ?? ''} ${d.used_for ?? ''} ${(d.languages ?? []).join(' ')}`.toLowerCase().includes(q.toLowerCase())))
  const selId = params.get('id') ?? all[0]?.id
  const sel = all.find((d) => d.id === selId)
  return (
    <div className="space-y-5">
      <PageHeader eyebrow="Research" title="Dataset Explorer">
        Every dataset behind ECHO: licence, provenance, size, splits, class distribution, quality checks and annotation status. Computed from the processed files by
        <code className="mx-1 text-fog">experiments/build_research_index.py</code>; row-level text is shown only for the CC BY 4.0 comment corpus.
      </PageHeader>
      <Tabs value={tab} onChange={(t) => setParams(t === 'samples' ? { tab: 'samples' } : {})} tabs={[{ value: 'inventory', label: 'Inventory', count: all.length || undefined }, { value: 'samples', label: 'Comment browser' }]} />
      {tab === 'samples' ? <SampleBrowser /> : inv.loading ? <Panel><Loading rows={8} /></Panel> : inv.error ? <ErrorState error={inv.error} onRetry={inv.reload} /> : (
        <div className="grid items-start gap-5 lg:grid-cols-[300px_minmax(0,1fr)]">
          <section className="panel rounded-lg lg:sticky lg:top-20">
            <div className="space-y-2 border-b border-line p-3">
              <SearchInput value={q} onChange={setQ} placeholder="Filter datasets…" className="w-full" />
              <Select value={kind} onChange={setKind} className="w-full" options={[{ value: 'all', label: 'All kinds' }, { value: 'source', label: 'Source datasets' }, { value: 'processed', label: 'Processed' }, { value: 'augmented', label: 'Augmented' }, { value: 'synthetic', label: 'Synthetic' }, { value: 'gold', label: 'Gold (human)' }]} />
            </div>
            <ul className="p-1.5">
              {list.length === 0 && <li className="px-3 py-6 text-center text-[12.5px] text-mist">No dataset matches.</li>}
              {list.map((d) => (
                <li key={d.id}>
                  <button onClick={() => setParams({ id: d.id })} aria-current={d.id === selId}
                    className={cx('focus-ring flex w-full items-start gap-2.5 rounded-md px-2.5 py-2 text-left', d.id === selId ? 'bg-white/[0.06]' : 'hover:bg-white/[0.03]')}>
                    <Database className="mt-0.5 size-3.5 shrink-0 text-mist" />
                    <span className="min-w-0 flex-1"><span className="block truncate text-[12.5px] text-snow">{d.name}</span><span className="block truncate text-[11px] text-mist">{d.kind}{d.licence ? ` · ${d.licence}` : ''}</span></span>
                    {d.rows != null && <span className="num shrink-0 text-[11px] text-mist">{d.rows >= 1000 ? `${(d.rows / 1000).toFixed(d.rows >= 100000 ? 0 : 1)}k` : d.rows}</span>}
                  </button>
                </li>
              ))}
            </ul>
            <div className="border-t border-line px-3 py-2 text-[11px] text-mist">Generated {inv.data!.generated_at.replace('T', ' ')}</div>
          </section>
          {sel ? <Detail d={sel} /> : <Empty title="Select a dataset" />}
        </div>
      )}
    </div>
  )
}
