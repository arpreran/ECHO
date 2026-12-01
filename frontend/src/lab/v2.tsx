// Shared visual components for the language-intelligence workspaces (v2 label space).
import { AlertTriangle, Info } from 'lucide-react'
import { Fragment, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Badge, Bar, cx } from '../components/ui'
import type { ModuleStatus, V2Token } from '../lib/api'
import { LANG_COLOR } from './shared'

export const V2_COLOR: Record<string, string> = {
  en: LANG_COLOR.en, kn: LANG_COLOR.kn, ta: LANG_COLOR.ta, ml: LANG_COLOR.ml, te: LANG_COLOR.te, other_indic: LANG_COLOR.other_indic,
  uncertain: '#a1a1aa', unknown: '#71717a', univ: '#52525b', other: '#ef4444',
}
export const V2_LABEL: Record<string, string> = {
  en: 'English', kn: 'Kannada', ta: 'Tamil', ml: 'Malayalam', te: 'Telugu', other_indic: 'Other Indic',
  uncertain: 'Uncertain', unknown: 'Unknown', univ: 'Language-independent', other: 'Mixed / unsupported',
}
export const V2_SHORT: Record<string, string> = { en: 'EN', kn: 'KN', ta: 'TA', ml: 'ML', te: 'TE', other_indic: 'IND', univ: '·', other: '?', uncertain: '?', unknown: '?' }
export const STATUS_TONE: Record<string, 'pos' | 'warn' | 'neg' | 'neutral' | 'violet' | 'cyan'> = {
  COMPLETE: 'pos', EXPERIMENTAL: 'warn', PARTIAL: 'violet', PLANNED: 'neutral',
  predicted: 'pos', uncertain: 'warn', insufficient_evidence: 'neutral', unsupported_script: 'neg',
}
export const STATUS_LABEL: Record<string, string> = { predicted: 'Accepted', uncertain: 'Uncertain — abstained', insufficient_evidence: 'No language evidence', unsupported_script: 'Unsupported script' }

/** 'predicted' only means "above the validation-chosen abstention threshold" (0.26 for sentences), so the badge
 *  says Accepted and adds a probability band instead of implying confidence. Rule decisions have no probability. */
export function probBand(p: number | null | undefined): { label: string; tone: 'pos' | 'cyan' | 'warn' } | null {
  if (p == null) return null
  return p >= 0.9 ? { label: 'high probability', tone: 'pos' } : p >= 0.6 ? { label: 'moderate probability', tone: 'cyan' } : { label: 'low probability', tone: 'warn' }
}

export function DecisionBadge({ status, probability, prefix }: { status: string; probability?: number | null; prefix?: string }) {
  const band = status === 'predicted' ? probBand(probability) : null
  const text = status === 'predicted' ? (band ? `Accepted · ${band.label}` : 'Accepted · script rule') : STATUS_LABEL[status] ?? status
  return <Badge tone={band?.tone ?? STATUS_TONE[status] ?? 'neutral'} dot>{prefix}{text}</Badge>
}

export function ModuleBadge({ status }: { status: ModuleStatus['status'] }) {
  return <Badge tone={STATUS_TONE[status]} dot>{status.charAt(0) + status.slice(1).toLowerCase()}</Badge>
}

export function LangChip({ label, className }: { label: string | null | undefined; className?: string }) {
  const c = V2_COLOR[label ?? 'unknown'] ?? '#71717a'
  return (
    <span className={cx('inline-flex h-5 items-center gap-1.5 rounded border px-1.5 text-[11px] font-medium', className)} style={{ color: c, borderColor: `${c}40`, background: `${c}12` }}>
      <span className="size-1.5 rounded-full" style={{ background: c }} />{V2_LABEL[label ?? 'unknown'] ?? label}
    </span>
  )
}

/** The original text with each token highlighted by language; tokens are buttons that select themselves. */
export function AnnotatedText({ text, tokens, selected, onSelect, size = 'lg' }: { text: string; tokens: V2Token[]; selected?: number | null; onSelect?: (i: number) => void; size?: 'md' | 'lg' }) {
  const parts: ReactNode[] = []
  let pos = 0
  tokens.forEach((t, i) => {
    if (t.start > pos) parts.push(<span key={`g${i}`} className="text-mist">{text.slice(pos, t.start)}</span>)
    const c = V2_COLOR[t.label ?? 'unknown'] ?? '#71717a'
    const lang = t.label && !['univ', 'other'].includes(t.label)
    parts.push(
      <button key={i} type="button" onClick={() => onSelect?.(i)} aria-pressed={selected === i}
        aria-label={`${t.token}: ${V2_LABEL[t.label ?? 'unknown']}${t.uncertain ? ', uncertain' : ''}`}
        className={cx('focus-ring relative rounded-[4px] px-[3px] py-[1px] transition-colors', lang ? 'hover:brightness-125' : 'text-mist', t.uncertain && lang && 'underline decoration-dotted decoration-1 underline-offset-4',
          selected === i && 'ring-1 ring-snow/70')}
        style={lang ? { background: `${c}1f`, color: '#ededf0', boxShadow: `inset 0 -2px 0 ${c}` } : undefined}>
        {t.token}
      </button>,
    )
    pos = t.end
  })
  if (pos < text.length) parts.push(<span key="tail" className="text-mist">{text.slice(pos)}</span>)
  return <p className={cx('whitespace-pre-wrap break-words leading-[2.1]', size === 'lg' ? 'text-[18px]' : 'text-[15px]')}>{parts}</p>
}

export function TokenInspector({ token, index }: { token: V2Token | null; index?: number | null }) {
  if (!token) return <p className="text-[12.5px] text-mist">Select a token in the text to inspect its prediction.</p>
  const probs = token.word_model_probabilities
  return (
    <div className="space-y-3">
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-[18px] text-snow">{token.token}</span>
        <span className="num text-[11px] text-mist">#{index} · [{token.start}, {token.end})</span>
      </div>
      <div className="flex flex-wrap gap-1.5"><LangChip label={token.label} />{token.uncertain && token.label !== 'univ' && <Badge tone="warn">uncertain</Badge>}<Badge>{token.script}</Badge></div>
      <KV rows={[
        ['Confidence', token.probability != null ? <span className="num text-snow">{token.probability.toFixed(3)}</span> : '—'],
        ['Type', token.probability_type ?? 'token type'],
        ['Source', token.source ?? '—'],
      ]} />
      {token.alternatives.length > 0 && (
        <div><div className="eyebrow mb-1.5">Alternatives</div>
          <div className="space-y-1">{token.alternatives.map((a) => <div key={a.label} className="grid grid-cols-[90px_1fr_44px] items-center gap-2 text-[12px]"><span className="text-fog">{V2_LABEL[a.label] ?? a.label}</span><Bar value={a.probability} color={V2_COLOR[a.label]} /><span className="num text-right text-mist">{a.probability.toFixed(2)}</span></div>)}</div></div>
      )}
      {probs && (
        <div><div className="eyebrow mb-1.5">Word model alone</div>
          <div className="space-y-1">{Object.entries(probs).sort((a, b) => b[1] - a[1]).map(([k, v]) => <div key={k} className="grid grid-cols-[90px_1fr_44px] items-center gap-2 text-[12px]"><span className="text-fog">{V2_LABEL[k] ?? k}</span><Bar value={v} color={V2_COLOR[k]} /><span className="num text-right text-mist">{v.toFixed(2)}</span></div>)}</div></div>
      )}
    </div>
  )
}

export function V2TokenStrip({ tokens, onSelect, selected }: { tokens: V2Token[]; onSelect?: (i: number) => void; selected?: number | null }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {tokens.map((t, i) => {
        const c = V2_COLOR[t.label ?? 'unknown'] ?? '#52525b'
        return (
          <button key={i} type="button" onClick={() => onSelect?.(i)} className={cx('focus-ring rounded-md border px-2 py-1 text-center transition-colors', t.uncertain && t.label !== 'univ' ? 'border-dashed' : '', selected === i && 'ring-1 ring-snow/70')}
            style={{ borderColor: `${c}55`, background: `${c}12` }}>
            <div className="text-[14px] text-snow">{t.token}</div>
            <div className="text-[10px] font-medium" style={{ color: c }}>{V2_LABEL[t.label ?? 'unknown'] ?? t.label}</div>
            <div className="num text-[10px] text-mist">{t.probability != null ? `${(t.probability * 100).toFixed(0)}%` : t.source === 'unicode-script' ? 'script' : ''}</div>
          </button>
        )
      })}
    </div>
  )
}

export function V2Legend() {
  return (
    <div className="flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-mist">
      {['en', 'kn', 'ta', 'ml', 'te', 'other_indic', 'univ'].map((k) => <span key={k} className="inline-flex items-center gap-1.5"><span className="size-2 rounded-sm" style={{ background: V2_COLOR[k] }} />{V2_LABEL[k]}</span>)}
      <span className="inline-flex items-center gap-1.5"><span className="underline decoration-dotted underline-offset-2">abc</span> uncertain</span>
    </div>
  )
}

export function V2ProbBars({ probs, highlight }: { probs: Record<string, number>; highlight?: string | null }) {
  const entries = Object.entries(probs).sort((a, b) => b[1] - a[1])
  return (
    <div className="space-y-1.5">
      {entries.map(([k, v]) => (
        <div key={k} className="grid grid-cols-[96px_1fr_52px] items-center gap-3 text-[12px]">
          <span className={cx('truncate', k === highlight ? 'text-snow' : 'text-fog')}>{V2_LABEL[k] ?? k}</span>
          <Bar value={v} color={V2_COLOR[k]} />
          <span className="num text-right text-mist">{(v * 100).toFixed(1)}%</span>
        </div>
      ))}
    </div>
  )
}

export function OffsetTable({ tokens, selected, onSelect }: { tokens: V2Token[]; selected?: number | null; onSelect?: (i: number) => void }) {
  return (
    <div className="scroll-thin max-h-[420px] overflow-auto">
      <table className="table-pro">
        <thead><tr>{['#', 'Token', 'Start', 'End', 'Script', 'Label', 'Conf.', 'Type', 'Alternatives'].map((h) => <th key={h}>{h}</th>)}</tr></thead>
        <tbody>
          {tokens.map((t, i) => (
            <tr key={i} onClick={() => onSelect?.(i)} className={cx(onSelect && 'cursor-pointer', selected === i && '[&>td]:bg-violet-glow/[0.08]')}>
              <td className="num text-mist">{i}</td>
              <td className="text-snow">{t.token}</td>
              <td className="num text-fog">{t.start}</td>
              <td className="num text-fog">{t.end}</td>
              <td className="text-fog">{t.script}</td>
              <td><span style={{ color: V2_COLOR[t.label ?? 'unknown'] }}>{V2_LABEL[t.label ?? 'unknown'] ?? t.label}</span>{t.uncertain && t.label !== 'univ' && <span className="text-warn"> ?</span>}</td>
              <td className="num text-fog">{t.probability != null ? t.probability.toFixed(3) : '—'}</td>
              <td className="text-mist">{t.source === 'unicode-script' ? 'script rule' : t.probability_type ? 'heuristic' : 'token type'}</td>
              <td className="num text-mist">{t.alternatives.map((a) => `${a.label} ${a.probability.toFixed(2)}`).join(', ')}</td>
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
    <div className="rounded-lg border border-warn/20 bg-warn/[0.03] p-3">
      <div className="mb-1.5 flex items-center gap-1.5 font-mono text-[10.5px] font-medium uppercase tracking-[0.12em] text-warn"><AlertTriangle className="size-3.5" />{title}</div>
      <ul className="list-disc space-y-1 pl-4 text-[12px] leading-relaxed text-fog marker:text-warn/60">{items.map((x) => <li key={x}>{x}</li>)}</ul>
    </div>
  )
}

export function Note({ children }: { children: ReactNode }) {
  return <p className="mt-3 flex gap-1.5 text-[11.5px] leading-relaxed text-mist"><Info className="mt-0.5 size-3.5 shrink-0" /><span>{children}</span></p>
}

export function KV({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-[minmax(96px,auto)_1fr] gap-x-4 gap-y-1.5 text-[12px]">
      {rows.map(([k, v]) => <Fragment key={k}><dt className="text-mist">{k}</dt><dd className="min-w-0 break-words text-fog">{v}</dd></Fragment>)}
    </dl>
  )
}

/** Right-panel card describing the model behind a tool, with a link to its registry entry. */
export function ModelCard({ title = 'Model', rows, registryId, children }: { title?: string; rows: [string, ReactNode][]; registryId?: string; children?: ReactNode }) {
  return (
    <section className="panel rounded-lg p-4">
      <div className="mb-3 flex items-center justify-between"><span className="eyebrow">{title}</span>{registryId && <Link to={`/lab/registry/${encodeURIComponent(registryId)}`} className="text-[11.5px] text-violet-soft hover:text-snow">Registry →</Link>}</div>
      <KV rows={rows} />
      {children}
    </section>
  )
}

export function ConfusionMatrix({ rows, cols, matrix }: { rows: string[]; cols: string[]; matrix: number[][] }) {
  return (
    <div className="scroll-thin overflow-x-auto">
      <table className="num text-[11px]">
        <thead><tr><th className="px-1.5 py-1 text-left font-sans font-normal text-mist">gold ↓ · pred →</th>{cols.map((c) => <th key={c} className="px-1 py-1 font-medium text-mist">{V2_SHORT[c] ?? c}</th>)}</tr></thead>
        <tbody>
          {matrix.map((r, i) => {
            const tot = r.reduce((a, b) => a + b, 0) || 1
            return (
              <tr key={rows[i]}>
                <td className="px-1.5 py-0.5 font-sans text-fog">{V2_LABEL[rows[i]] ?? rows[i]}</td>
                {r.map((v, j) => {
                  const share = v / tot
                  const diag = cols[j] === rows[i]
                  return <td key={j} className="p-0.5"><div className="grid h-8 min-w-12 place-items-center rounded-[4px] text-snow" title={`${(100 * share).toFixed(1)}% of gold ${rows[i]}`}
                    style={{ background: diag ? `rgba(124,108,246,${0.12 + 0.6 * share})` : v ? `rgba(248,113,113,${0.08 + Math.min(0.6, share * 3)})` : 'rgba(255,255,255,0.02)' }}>{v.toLocaleString()}</div></td>
                })}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
