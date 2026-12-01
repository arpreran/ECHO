// ECHO design-system primitives. Every page builds on these; keep them small and consistent.
import { AlertTriangle, Check, Copy, Inbox, Loader2, RotateCcw, X } from 'lucide-react'
import { useCallback, useEffect, useRef, useState, type ButtonHTMLAttributes, type ReactNode } from 'react'

export function cx(...c: (string | false | null | undefined)[]) { return c.filter(Boolean).join(' ') }

// --------------------------------------------------------------------- button
type Variant = 'primary' | 'ghost' | 'subtle' | 'danger'
export function Button({ variant = 'subtle', size = 'md', loading, icon, children, className, ...rest }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: 'sm' | 'md' | 'lg'; loading?: boolean; icon?: ReactNode }) {
  const v = {
    primary: 'bg-violet-glow text-white hover:bg-[#8b7cff] shadow-[0_0_0_1px_rgba(255,255,255,0.12)_inset,0_1px_2px_rgba(0,0,0,0.5)]',
    ghost: 'text-fog hover:bg-white/[0.05] hover:text-snow',
    subtle: 'bg-ink-800 text-fog border border-line hover:border-line-strong hover:text-snow',
    danger: 'bg-neg/10 text-neg border border-neg/30 hover:bg-neg/15',
  }[variant]
  const s = { sm: 'h-7 px-2.5 text-xs gap-1.5', md: 'h-8 px-3 text-[13px] gap-2', lg: 'h-10 px-4 text-sm gap-2' }[size]
  return (
    <button type="button" {...rest} disabled={rest.disabled || loading}
      className={cx('focus-ring inline-flex shrink-0 items-center justify-center rounded-md font-medium transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-45', v, s, className)}>
      {loading ? <Loader2 className="size-3.5 animate-spin" /> : icon}
      {children}
    </button>
  )
}

// ---------------------------------------------------------------------- panel
export function Panel({ title, eyebrow, actions, children, className, padded = true, glass }: { title?: ReactNode; eyebrow?: string; actions?: ReactNode; children: ReactNode; className?: string; padded?: boolean; glass?: boolean }) {
  void glass
  return (
    <section className={cx('panel min-w-0 rounded-lg', className)}>
      {(title || actions || eyebrow) && (
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-2.5">
          <div className="min-w-0">
            {eyebrow && <div className="eyebrow">{eyebrow}</div>}
            {title && <h3 className="truncate text-[13px] font-semibold text-snow">{title}</h3>}
          </div>
          {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </header>
      )}
      <div className={padded ? 'p-4' : ''}>{children}</div>
    </section>
  )
}

// ---------------------------------------------------------------------- badge
export type Tone = 'neutral' | 'cyan' | 'violet' | 'pos' | 'neg' | 'neu' | 'warn'
export function Badge({ children, tone = 'neutral', className, dot }: { children: ReactNode; tone?: Tone; className?: string; dot?: boolean }) {
  const t = {
    neutral: 'bg-white/[0.04] text-fog border-line',
    cyan: 'bg-cyan-glow/[0.08] text-cyan-soft border-cyan-glow/25',
    violet: 'bg-violet-glow/10 text-violet-soft border-violet-glow/30',
    pos: 'bg-pos/[0.08] text-pos border-pos/25',
    neg: 'bg-neg/[0.08] text-neg border-neg/25',
    neu: 'bg-neu/[0.08] text-neu border-neu/25',
    warn: 'bg-warn/[0.08] text-warn border-warn/25',
  }[tone]
  return (
    <span className={cx('inline-flex h-5 items-center gap-1.5 whitespace-nowrap rounded border px-1.5 text-[11px] font-medium', t, className)}>
      {dot && <span className="size-1.5 rounded-full bg-current" />}{children}
    </span>
  )
}

// --------------------------------------------------------------------- inputs
export function Toggle({ checked, onChange, label, hint, disabled }: { checked: boolean; onChange: (v: boolean) => void; label: string; hint?: string; disabled?: boolean }) {
  return (
    <label className={cx('inline-flex cursor-pointer items-center gap-2.5', disabled && 'opacity-50')}>
      <button type="button" role="switch" aria-checked={checked} aria-label={label} disabled={disabled} onClick={() => onChange(!checked)}
        className={cx('focus-ring relative h-[18px] w-8 shrink-0 rounded-full border transition-colors', checked ? 'border-violet-glow/60 bg-violet-glow/60' : 'border-line-strong bg-ink-800')}>
        <span className={cx('absolute top-[2px] size-3 rounded-full bg-snow transition-all', checked ? 'left-[16px]' : 'left-[2px] bg-mist')} />
      </button>
      <span className="text-[12.5px] text-fog">{label}{hint && <span className="block text-[11px] text-mist">{hint}</span>}</span>
    </label>
  )
}

export function Select<T extends string>({ value, onChange, options, label, className }: { value: T; onChange: (v: T) => void; options: { value: T; label: string }[]; label?: string; className?: string }) {
  return (
    <label className={cx('inline-flex flex-col gap-1', className)}>
      {label && <span className="eyebrow">{label}</span>}
      <select value={value} onChange={(e) => onChange(e.target.value as T)} aria-label={label}
        className="focus-ring h-8 rounded-md border border-line bg-ink-900 px-2.5 text-[12.5px] text-snow hover:border-line-strong">
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </label>
  )
}

export function Segmented<T extends string>({ value, onChange, options, size = 'md' }: { value: T; onChange: (v: T) => void; options: { value: T; label: ReactNode }[]; size?: 'sm' | 'md' }) {
  return (
    <div className="inline-flex rounded-md border border-line bg-ink-900 p-0.5" role="radiogroup">
      {options.map((o) => (
        <button key={o.value} type="button" role="radio" aria-checked={value === o.value} onClick={() => onChange(o.value)}
          className={cx('focus-ring rounded-[5px] font-medium transition-colors', size === 'sm' ? 'px-2 py-0.5 text-[11px]' : 'px-2.5 py-1 text-xs',
            value === o.value ? 'bg-ink-700 text-snow shadow-[0_0_0_1px_rgba(255,255,255,0.06)]' : 'text-mist hover:text-fog')}>
          {o.label}
        </button>
      ))}
    </div>
  )
}

export function Tabs<T extends string>({ value, onChange, tabs }: { value: T; onChange: (v: T) => void; tabs: { value: T; label: ReactNode; count?: number }[] }) {
  return (
    <div className="flex gap-1 overflow-x-auto border-b border-line scroll-thin" role="tablist">
      {tabs.map((t) => (
        <button key={t.value} role="tab" type="button" aria-selected={value === t.value} onClick={() => onChange(t.value)}
          className={cx('focus-ring relative -mb-px whitespace-nowrap px-3 py-2 text-[13px] transition-colors',
            value === t.value ? 'text-snow after:absolute after:inset-x-2 after:bottom-0 after:h-[2px] after:rounded-full after:bg-violet-glow' : 'text-mist hover:text-fog')}>
          {t.label}{t.count != null && <span className="ml-1.5 rounded bg-white/[0.06] px-1 font-mono text-[10px] text-mist">{t.count}</span>}
        </button>
      ))}
    </div>
  )
}

export function SearchInput({ value, onChange, placeholder = 'Filter…', className }: { value: string; onChange: (v: string) => void; placeholder?: string; className?: string }) {
  return (
    <input value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} aria-label={placeholder}
      className={cx('focus-ring h-8 rounded-md border border-line bg-ink-900 px-2.5 text-[12.5px] text-snow placeholder:text-mist/70 hover:border-line-strong', className)} />
  )
}

// --------------------------------------------------------------------- states
export function Skeleton({ className }: { className?: string }) { return <div className={cx('skeleton', className)} /> }

export function Loading({ label = 'Loading', rows = 3 }: { label?: string; rows?: number }) {
  return (
    <div className="space-y-2.5 py-2" role="status" aria-label={label}>
      {Array.from({ length: rows }).map((_, i) => <Skeleton key={i} className={cx('h-4', i % 3 === 2 ? 'w-2/3' : 'w-full')} />)}
      <span className="sr-only">{label}…</span>
    </div>
  )
}

export function Spinner({ className }: { className?: string }) { return <Loader2 className={cx('size-4 animate-spin text-violet-soft', className)} /> }

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const msg = error instanceof Error ? error.message : String(error)
  return (
    <div className="flex items-start gap-3 rounded-lg border border-neg/25 bg-neg/[0.05] px-4 py-3" role="alert">
      <AlertTriangle className="mt-0.5 size-4 shrink-0 text-neg" />
      <div className="min-w-0 flex-1 text-[13px] text-fog">{msg}</div>
      {onRetry && <Button size="sm" icon={<RotateCcw className="size-3" />} onClick={onRetry}>Retry</Button>}
    </div>
  )
}

export function Empty({ title, hint, action, icon }: { title: string; hint?: string; action?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed border-line px-6 py-10 text-center">
      <span className="text-mist">{icon ?? <Inbox className="size-5" />}</span>
      <p className="text-[13px] font-medium text-snow">{title}</p>
      {hint && <p className="max-w-sm text-xs text-mist">{hint}</p>}
      {action}
    </div>
  )
}

// --------------------------------------------------------------- data display
export function Stat({ label, value, hint, tone }: { label: string; value: ReactNode; hint?: ReactNode; tone?: 'pos' | 'neg' | 'warn' }) {
  return (
    <div className="panel rounded-lg px-4 py-3">
      <div className="eyebrow">{label}</div>
      <div className={cx('mt-1.5 text-[22px] font-medium leading-none', typeof value === 'number' || typeof value === 'string' ? 'num' : 'tracking-tight', tone === 'pos' ? 'text-pos' : tone === 'neg' ? 'text-neg' : tone === 'warn' ? 'text-warn' : 'text-snow')}>{value}</div>
      {hint && <div className="mt-1.5 text-[11.5px] leading-snug text-mist">{hint}</div>}
    </div>
  )
}

export function StatusDot({ ok, label, pulse }: { ok: boolean | null; label?: string; pulse?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2 text-xs text-mist">
      <span className="relative flex size-2">
        {ok && pulse && <span className="absolute inline-flex size-full animate-ping rounded-full bg-pos opacity-40" />}
        <span className={cx('relative inline-flex size-2 rounded-full', ok === null ? 'animate-pulse bg-mist' : ok ? 'bg-pos' : 'bg-neg')} />
      </span>
      {label}
    </span>
  )
}

export function Bar({ value, color = 'var(--color-violet-glow)', className }: { value: number; color?: string; className?: string }) {
  return <div className={cx('h-1.5 overflow-hidden rounded-full bg-white/[0.05]', className)}><div className="h-full rounded-full transition-[width] duration-300" style={{ width: `${Math.max(0, Math.min(1, value)) * 100}%`, background: color }} /></div>
}

export function Tip({ label, children }: { label: string; children: ReactNode }) {
  return (
    <span className="group/tip relative inline-flex">
      {children}
      <span role="tooltip" className="pointer-events-none absolute bottom-full left-1/2 z-50 mb-1.5 -translate-x-1/2 whitespace-nowrap rounded-md border border-line-strong bg-ink-700 px-2 py-1 text-[11px] text-snow opacity-0 shadow-[var(--shadow-pop)] transition-opacity duration-100 group-hover/tip:opacity-100 group-focus-within/tip:opacity-100">{label}</span>
    </span>
  )
}

export function CopyButton({ text, label = 'Copy', size = 'sm' }: { text: string; label?: string; size?: 'sm' | 'md' }) {
  const [done, setDone] = useState(false)
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setDone(true); setTimeout(() => setDone(false), 1400) } catch { /* clipboard unavailable */ }
  }
  return <Button size={size} variant="ghost" onClick={copy} aria-label={label} icon={done ? <Check className="size-3.5 text-pos" /> : <Copy className="size-3.5" />}>{done ? 'Copied' : label}</Button>
}

export function Modal({ open, onClose, children, label, className }: { open: boolean; onClose: () => void; children: ReactNode; label: string; className?: string }) {
  useEffect(() => {
    if (!open) return
    const k = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', k)
    return () => window.removeEventListener('keydown', k)
  }, [open, onClose])
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 px-4 pt-[12vh] backdrop-blur-[2px]" onMouseDown={onClose}>
      <div role="dialog" aria-modal="true" aria-label={label} onMouseDown={(e) => e.stopPropagation()}
        className={cx('w-full max-w-xl animate-enter overflow-hidden rounded-xl border border-line-strong bg-ink-850 shadow-[var(--shadow-pop)]', className)}>
        {children}
      </div>
    </div>
  )
}
export const CloseIcon = X

// ----------------------------------------------------------------------- data
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [loading, setLoading] = useState(true)
  const fnRef = useRef(fn)
  fnRef.current = fn
  const reload = useCallback(() => {
    setLoading(true); setError(null)
    fnRef.current().then((d) => setData(d)).catch(setError).finally(() => setLoading(false))
  }, [])
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(reload, deps)
  return { data, error, loading, reload, setData }
}

export const pct = (v: number | null | undefined, d = 1) => (v == null ? '—' : `${(v * 100).toFixed(d)}%`)
export const num = (v: number | null | undefined, d = 3) => (v == null ? '—' : v.toFixed(d))
