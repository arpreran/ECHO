import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useState } from 'react'
import { Badge, Button, Empty, ErrorState, Loading, Panel, Select, useAsync } from '../components/ui'
import { api } from '../lib/api'

export function SampleBrowser() {
  const [f, setF] = useState({ lang: '', label: '', text_type: '', split: '', q: '' })
  const [offset, setOffset] = useState(0)
  const limit = 20
  const s = useAsync(() => api.nlp.samples({ ...f, offset, limit }), [f.lang, f.label, f.text_type, f.split, f.q, offset])
  const set = (k: keyof typeof f) => (v: string) => { setF({ ...f, [k]: v }); setOffset(0) }
  return (
    <Panel title="Browse cleaned DravidianCodeMix comments" eyebrow={s.data ? `${s.data.total.toLocaleString()} matching` : undefined}>
      <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <Select label="Language" value={f.lang} onChange={set('lang')} options={[{ value: '', label: 'All' }, { value: 'kn', label: 'Kannada' }, { value: 'ta', label: 'Tamil' }, { value: 'ml', label: 'Malayalam' }]} />
        <Select label="Label" value={f.label} onChange={set('label')} options={[{ value: '', label: 'All' }, { value: 'positive', label: 'Positive' }, { value: 'neutral', label: 'Neutral' }, { value: 'negative', label: 'Negative' }]} />
        <Select label="Script" value={f.text_type} onChange={set('text_type')} options={[{ value: '', label: 'All' }, { value: 'romanized', label: 'Romanized' }, { value: 'native', label: 'Native' }, { value: 'mixed_script', label: 'Mixed script' }]} />
        <Select label="Split" value={f.split} onChange={set('split')} options={[{ value: '', label: 'All' }, { value: 'train', label: 'Train' }, { value: 'dev', label: 'Dev' }, { value: 'test', label: 'Test' }]} />
        <label className="flex flex-col gap-1"><span className="eyebrow">Contains</span>
          <input defaultValue={f.q} maxLength={100} onKeyDown={(e) => e.key === 'Enter' && set('q')((e.target as HTMLInputElement).value)} onBlur={(e) => e.target.value !== f.q && set('q')(e.target.value)}
            placeholder="Enter to search" className="focus-ring h-8 w-full rounded-md border border-line bg-ink-900 px-2.5 text-[12.5px] text-snow" /></label>
      </div>
      {s.loading ? <Loading /> : s.error ? <ErrorState error={s.error} onRetry={s.reload} /> : !s.data?.rows.length ? <Empty title="No examples match these filters." /> : (
        <>
          <ul className="divide-y divide-line">
            {s.data.rows.map((r, i) => (
              <li key={i} className="flex flex-wrap items-start justify-between gap-3 py-2.5">
                <p className="min-w-0 flex-1 text-[13px] text-fog">{r.text}</p>
                <div className="flex shrink-0 gap-1.5"><Badge>{r.lang}</Badge><Badge>{r.split}</Badge><Badge>{r.text_type}</Badge>
                  <Badge tone={r.label === 'positive' ? 'pos' : r.label === 'negative' ? 'neg' : 'neu'}>{r.label}</Badge></div>
              </li>
            ))}
          </ul>
          <div className="mt-4 flex items-center justify-between text-xs text-mist">
            <span>{offset + 1}–{Math.min(offset + limit, s.data.total)} of {s.data.total.toLocaleString()}</span>
            <div className="flex gap-2">
              <Button size="sm" icon={<ChevronLeft className="size-4" />} disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - limit))}>Prev</Button>
              <Button size="sm" disabled={offset + limit >= s.data.total} onClick={() => setOffset(offset + limit)}>Next<ChevronRight className="size-4" /></Button>
            </div>
          </div>
          <p className="mt-3 text-[11px] text-mist">Comments are user-generated YouTube text from DravidianCodeMix (CC BY 4.0) and may contain offensive language.</p>
        </>
      )}
    </Panel>
  )
}
