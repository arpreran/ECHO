import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Health } from '../lib/api'
import { cx } from './ui'

export function Mark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" className={cx('shrink-0', className)} aria-hidden="true">
      <circle cx="22" cy="32" r="4.5" fill="#a89bff" />
      <path d="M31 21a15 15 0 0 1 0 22" fill="none" stroke="#a89bff" strokeWidth="4.5" strokeLinecap="round" />
      <path d="M39 14a25 25 0 0 1 0 36" fill="none" stroke="#7c6cf6" strokeOpacity=".75" strokeWidth="4.5" strokeLinecap="round" />
      <path d="M47 8a33 33 0 0 1 0 48" fill="none" stroke="#22d3ee" strokeOpacity=".6" strokeWidth="4.5" strokeLinecap="round" />
    </svg>
  )
}

export function Logo({ to = '/', sub, compact }: { to?: string; sub?: string; compact?: boolean }) {
  return (
    <Link to={to} className="focus-ring flex items-center gap-2.5 rounded-md" aria-label="ECHO home">
      <span className="grid size-7 place-items-center rounded-md border border-line-strong bg-ink-800"><Mark className="size-5" /></span>
      {!compact && (
        <span className="leading-tight">
          <span className="block text-[13px] font-semibold tracking-[0.2em] text-snow">ECHO</span>
          {sub && <span className="block text-[10.5px] text-mist">{sub}</span>}
        </span>
      )}
    </Link>
  )
}

/** Polls /api/health so the connection state shown in the UI is real. */
export function useHealth(intervalMs = 20000) {
  const [health, setHealth] = useState<Health | null>(null)
  const [online, setOnline] = useState<boolean | null>(null)
  const [latency, setLatency] = useState<number | null>(null)
  useEffect(() => {
    let alive = true
    const check = () => {
      const t = performance.now()
      api.health().then((h) => { if (alive) { setHealth(h); setOnline(true); setLatency(Math.round(performance.now() - t)) } })
        .catch(() => alive && setOnline(false))
    }
    check()
    const id = setInterval(check, intervalMs)
    return () => { alive = false; clearInterval(id) }
  }, [intervalMs])
  return { health, online, latency }
}
