// Shared UI for NLP Lab 2.0 pages (v2 label space: en, kn, ta, ml, te, other_indic).
import { AlertTriangle, Info } from 'lucide-react'
import { Fragment, type ReactNode } from 'react'
import { Badge, cx } from '../components/ui'
import type { ModuleStatus, V2Token } from '../lib/api'

export const V2_COLOR: Record<string, string> = {
  en: '#a5b4fc', kn: '#22d3ee', ta: '#fbbf24', ml: '#34d399', te: '#fb923c', other_indic: '#f472b6',
  uncertain: '#94a3b8', unknown: '#64748b', univ: '#475569', other: '#ef4444',
}
export const V2_LABEL: Record<string, string> = {
  en: 'English', kn: 'Kannada', ta: 'Tamil', ml: 'Malayalam', te: 'Telugu', other_indic: 'Other Indic',
  uncertain: 'Uncertain', unknown: 'Unknown', univ: 'Language-independent', other: 'Mixed / unsupported',
}
export const STATUS_TONE: Record<string, 'pos' | 'warn' | 'neg' | 'neutral' | 'violet' | 'cyan'> = {
  COMPLETE: 'pos', EXPERIMENTAL: 'warn', PARTIAL: 'violet', PLANNED: 'neutral',
  predicted: 'pos', uncertain: 'warn', insufficient_evidence: 'neutral', unsupported_script: 'neg',
}

export function ModuleBadge({ status }: { status: ModuleStatus['status'] }) {
  return <Badge tone={STATUS_TONE[status]}>{status}</Badge>
}

export function V2TokenStrip({ tokens }: { tokens: V2Token[] }) {
  return (
    <div className="flex flex-wrap gap-2">
      {tokens.map((t, i) => {
        const c = V2_COLOR[t.label ?? 'unknown'] ?? '#64748b'
        const tip = [`chars ${t.start}–${t.end} · ${t.script}`, t.source ? `source: ${t.source}` : '',
          ...(t.word_model_probabilities ? ['word model alone:', ...Object.entries(t.word_model_probabilities).map(([k, v]) => `  ${k} ${(v * 100).toFixed(1)}%`)] : [])].filter(Boolean).join('\n')
        return (
          <div key={i} title={tip} className={cx('rounded-xl border px-3 py-2 text-center', t.uncertain && t.label !== 'univ' ? 'border-dashed' : '')}
            style={{ borderColor: `${c}66`, background: `${c}14` }}>
            <div className="text-[15px] text-white">{t.token}</div>
            <div className="mt-0.5 text-[10px] font-medium" style={{ color: c }}>{V2_LABEL[t.label ?? 'unknown'] ?? t.label}</div>
            <div className="text-[10px] tabular-nums text-mist">
              {t.probability != null ? `${(t.probability * 100).toFixed(0)}%` : t.source === 'unicode-script' ? 'script rule' : ''}
              {t.uncertain && t.label !== 'univ' ? ' · uncertain' : ''}
            </div>
          </div>
        )
      })}
    </div>
  )
}

export function V2Legend() {
  return (
    <div className="flex flex-wrap gap-3 text-[11px] text-mist">
      {['en', 'kn', 'ta', 'ml', 'te', 'other_indic', 'univ'].map((k) => <span key={k} className="inline-flex items-center gap-1.5"><span className="size-2 rounded-full" style={{ background: V2_COLOR[k] }} />{V2_LABEL[k]}</span>)}
      <span className="inline-flex items-center gap-1.5"><span className="size-3 rounded border border-dashed border-mist" />uncertain token</span>
    </div>
  )
}

export function V2ProbBars({ probs, highlight }: { probs: Record<string, number>; highlight?: string | null }) {
  const entries = Object.entries(probs).sort((a, b) => b[1] - a[1])
  return (
    <div className="space-y-2">
      {entries.map(([k, v]) => (
        <div key={k} className="grid grid-cols-[110px_1fr_52px] items-center gap-3 text-xs">
          <span className={cx('truncate', k === highlight ? 'text-white' : 'text-fog')}>{V2_LABEL[k] ?? k}</span>
          <div className="h-2 overflow-hidden rounded-full bg-white/5"><div className="h-full rounded-full" style={{ width: `${v * 100}%`, background: V2_COLOR[k] ?? '#22d3ee' }} /></div>
          <span className="text-right tabular-nums text-mist">{(v * 100).toFixed(1)}%</span>
        </div>
      ))}
    </div>
  )
}

export function OffsetTable({ tokens }: { tokens: V2Token[] }) {
  return (
    <div className="scroll-thin overflow-x-auto">
      <table className="w-full text-left text-xs">
        <thead className="text-mist"><tr>{['#', 'Token', 'Start', 'End', 'Script', 'Label', 'Confidence', 'Type', 'Alternatives'].map((h) => <th key={h} className="px-2 py-1.5 font-medium">{h}</th>)}</tr></thead>
        <tbody>
          {tokens.map((t, i) => (
            <tr key={i} className="border-t border-line/60">
              <td className="px-2 py-1.5 text-mist">{i}</td>
              <td className="px-2 py-1.5 text-white">{t.token}</td>
              <td className="px-2 py-1.5 tabular-nums text-fog">{t.start}</td>
              <td className="px-2 py-1.5 tabular-nums text-fog">{t.end}</td>
              <td className="px-2 py-1.5 text-fog">{t.script}</td>
              <td className="px-2 py-1.5" style={{ color: V2_COLOR[t.label ?? 'unknown'] }}>{V2_LABEL[t.label ?? 'unknown'] ?? t.label}{t.uncertain && t.label !== 'univ' ? ' (uncertain)' : ''}</td>
              <td className="px-2 py-1.5 tabular-nums text-fog">{t.probability != null ? t.probability.toFixed(3) : '—'}</td>
              <td className="px-2 py-1.5 text-mist">{t.source === 'unicode-script' ? 'script rule' : t.probability_type ? 'heuristic' : 'token type'}</td>
              <td className="px-2 py-1.5 text-mist">{t.alternatives.map((a) => `${a.label} ${a.probability.toFixed(2)}`).join(', ')}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function Limitations({ items, title = 'Limitations' }: { items: string[]; title?: string }) {
  if (!items.length) return null
  return (
    <div className="mt-4 rounded-xl border border-warn/20 bg-warn/[0.04] p-3">
      <div className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-warn"><AlertTriangle className="size-3.5" />{title}</div>
      <ul className="list-disc space-y-0.5 pl-5 text-xs leading-relaxed text-fog">{items.map((x) => <li key={x}>{x}</li>)}</ul>
    </div>
  )
}

export function Note({ children }: { children: ReactNode }) {
  return <p className="mt-3 flex gap-1.5 text-[11px] leading-relaxed text-mist"><Info className="mt-0.5 size-3.5 shrink-0" /><span>{children}</span></p>
}

export function KV({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-[minmax(120px,auto)_1fr] gap-x-4 gap-y-1.5 text-xs">
      {rows.map(([k, v]) => <Fragment key={k}><dt className="text-mist">{k}</dt><dd className="text-fog">{v}</dd></Fragment>)}
    </dl>
  )
}

export function ConfusionMatrix({ rows, cols, matrix }: { rows: string[]; cols: string[]; matrix: number[][] }) {
  const max = Math.max(1, ...matrix.map((r, i) => Math.max(...r.filter((_, j) => cols[j] !== rows[i]), 0)))
  return (
    <div className="scroll-thin overflow-x-auto">
      <table className="text-[11px] tabular-nums">
        <thead><tr><th className="px-1.5 py-1 text-left text-mist">gold ↓ / pred →</th>{cols.map((c) => <th key={c} className="px-1.5 py-1 text-mist">{c}</th>)}</tr></thead>
        <tbody>
          {matrix.map((r, i) => {
            const tot = r.reduce((a, b) => a + b, 0) || 1
            return (
              <tr key={rows[i]}>
                <td className="px-1.5 py-1 text-fog">{rows[i]}</td>
                {r.map((v, j) => {
                  const diag = cols[j] === rows[i]
                  const a = diag ? 0.15 + 0.5 * (v / tot) : Math.min(0.75, v / max * 0.75)
                  return <td key={j} className="px-1.5 py-1 text-center text-white" style={{ background: diag ? `rgba(52,211,153,${a})` : v ? `rgba(251,113,133,${a})` : 'transparent' }} title={`${(100 * v / tot).toFixed(1)}% of gold ${rows[i]}`}>{v}</td>
                })}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
