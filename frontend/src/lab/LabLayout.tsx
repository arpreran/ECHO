import { ChevronRight, ChevronsLeft, ChevronsRight, CornerDownLeft, Menu, RefreshCw, Search, X } from 'lucide-react'
import { Suspense, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { Logo, useHealth } from '../components/brand'
import { Badge, cx, Loading, Modal, StatusDot, Tip } from '../components/ui'
import { clearApiCache } from '../lib/api'
import { findNav, GROUPS, NAV } from '../lib/nav'

const COLLAPSE_KEY = 'echo.sidebar.collapsed'

export function LabLayout() {
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem(COLLAPSE_KEY) === '1')
  const [mobileOpen, setMobileOpen] = useState(false)
  const [palette, setPalette] = useState(false)
  const loc = useLocation()
  const current = findNav(loc.pathname)
  useEffect(() => { localStorage.setItem(COLLAPSE_KEY, collapsed ? '1' : '0') }, [collapsed])
  useEffect(() => { setMobileOpen(false) }, [loc.pathname])
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setPalette((p) => !p) }
      if ((e.metaKey || e.ctrlKey) && e.key === '\\') { e.preventDefault(); setCollapsed((c) => !c) }
    }
    window.addEventListener('keydown', k)
    return () => window.removeEventListener('keydown', k)
  }, [])
  useEffect(() => { document.title = current ? `${current.label} · ECHO` : 'ECHO — Multilingual Intelligence Research Lab' }, [current])

  return (
    <div className={cx('min-h-screen lg:grid', collapsed ? 'lg:grid-cols-[56px_1fr]' : 'lg:grid-cols-[244px_1fr]')}>
      <Sidebar collapsed={collapsed} setCollapsed={setCollapsed} mobileOpen={mobileOpen} close={() => setMobileOpen(false)} />
      {mobileOpen && <div className="fixed inset-0 z-30 bg-black/60 lg:hidden" onClick={() => setMobileOpen(false)} />}
      <div className="flex min-w-0 flex-col overflow-x-clip">
        <TopBar onMenu={() => setMobileOpen(true)} onSearch={() => setPalette(true)} group={current?.group} page={current?.label} />
        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <Suspense fallback={<PageSkeleton />}>
            <div key={loc.pathname} className="animate-enter"><Outlet /></div>
          </Suspense>
        </main>
      </div>
      <CommandPalette open={palette} onClose={() => setPalette(false)} />
    </div>
  )
}

function Sidebar({ collapsed, setCollapsed, mobileOpen, close }: { collapsed: boolean; setCollapsed: (f: (c: boolean) => boolean) => void; mobileOpen: boolean; close: () => void }) {
  const narrow = collapsed && !mobileOpen
  return (
    <aside className={cx('fixed inset-y-0 left-0 z-40 flex w-[244px] flex-col border-r border-line bg-ink-900 transition-transform duration-200 lg:sticky lg:top-0 lg:h-screen lg:translate-x-0',
      mobileOpen ? 'translate-x-0' : '-translate-x-full', narrow && 'lg:w-[56px]')}>
      <div className={cx('flex h-14 items-center border-b border-line', narrow ? 'justify-center px-0' : 'justify-between px-4')}>
        <Logo to="/lab" sub="Multilingual Research Lab" compact={narrow} />
        <button className="focus-ring rounded-md p-1 text-mist hover:text-snow lg:hidden" aria-label="Close navigation" onClick={close}><X className="size-4" /></button>
      </div>
      <nav className="scroll-thin flex-1 overflow-y-auto px-2 py-3" aria-label="Main">
        {GROUPS.map((g) => (
          <div key={g} className="mb-3">
            {narrow ? <div className="mx-auto my-2 h-px w-6 bg-line" /> : <div className="eyebrow px-2.5 pb-1.5 pt-1">{g}</div>}
            {NAV.filter((n) => n.group === g).map(({ to, end, label, icon: Icon, status }) => {
              const link = (
                <NavLink key={to} to={to} end={end} aria-label={label}
                  className={({ isActive }) => cx('focus-ring group relative flex h-8 items-center gap-2.5 rounded-md text-[13px] transition-colors',
                    narrow ? 'justify-center px-0' : 'px-2.5',
                    isActive ? 'bg-white/[0.06] text-snow before:absolute before:inset-y-1.5 before:-left-2 before:w-[2px] before:rounded-full before:bg-violet-glow' : 'text-mist hover:bg-white/[0.03] hover:text-fog')}>
                  <Icon className="size-[15px] shrink-0" strokeWidth={1.75} />
                  {!narrow && <span className="flex-1 truncate">{label}</span>}
                  {!narrow && status === 'experimental' && <span className="font-mono text-[9.5px] uppercase tracking-wider text-warn/80">exp</span>}
                </NavLink>
              )
              return narrow ? <Tip key={to} label={label + (status === 'experimental' ? ' · experimental' : '')}>{link}</Tip> : link
            })}
          </div>
        ))}
      </nav>
      <div className={cx('hidden border-t border-line py-2 lg:flex', narrow ? 'justify-center' : 'justify-between px-3')}>
        {!narrow && <span className="self-center text-[11px] text-mist">Classical ML · no external AI</span>}
        <Tip label={narrow ? 'Expand sidebar (Ctrl+\\)' : 'Collapse sidebar (Ctrl+\\)'}>
          <button className="focus-ring rounded-md p-1.5 text-mist hover:bg-white/[0.05] hover:text-snow" aria-label={narrow ? 'Expand sidebar' : 'Collapse sidebar'} onClick={() => setCollapsed((c) => !c)}>
            {narrow ? <ChevronsRight className="size-4" /> : <ChevronsLeft className="size-4" />}
          </button>
        </Tip>
      </div>
    </aside>
  )
}

function TopBar({ onMenu, onSearch, group, page }: { onMenu: () => void; onSearch: () => void; group?: string; page?: string }) {
  const { health, online, latency } = useHealth()
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const h = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false) }
    window.addEventListener('mousedown', h)
    return () => window.removeEventListener('mousedown', h)
  }, [open])
  const n = health?.nlp_lab
  const ok = online === false ? false : n ? n.lid_ready && n.lid_v2_ready && n.errors.length === 0 : null
  const mac = typeof navigator !== 'undefined' && /Mac/i.test(navigator.platform)
  return (
    <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-line bg-ink-950/85 px-4 backdrop-blur-md sm:px-6 lg:px-8">
      <button aria-label="Open navigation" onClick={onMenu} className="focus-ring rounded-md p-1 text-mist hover:text-snow lg:hidden"><Menu className="size-5" /></button>
      <nav aria-label="Breadcrumb" className="hidden min-w-0 items-center gap-1.5 text-[13px] sm:flex">
        <span className="text-mist">{group ?? 'ECHO'}</span>
        {page && <><ChevronRight className="size-3.5 text-mist/60" /><span className="truncate text-snow">{page}</span></>}
      </nav>
      <div className="flex-1" />
      <button onClick={onSearch} className="focus-ring flex h-8 w-full min-w-0 max-w-[280px] items-center gap-2 rounded-md border border-line bg-ink-900 px-2.5 text-[12.5px] text-mist hover:border-line-strong hover:text-fog" aria-label="Search and jump to a tool">
        <Search className="size-3.5" /><span className="min-w-0 flex-1 truncate text-left">Search tools…</span><span className="kbd hidden sm:inline-flex">{mac ? '⌘' : 'Ctrl'}</span><span className="kbd hidden sm:inline-flex">K</span>
      </button>
      <div className="relative" ref={ref}>
        <button onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-label="System status" className="focus-ring flex h-8 items-center gap-2 rounded-md border border-line bg-ink-900 px-2.5 hover:border-line-strong">
          <StatusDot ok={ok} pulse />
          <span className="hidden text-[12px] text-fog md:inline">{online === false ? 'API offline' : n ? `v${health?.version}` : 'Connecting'}</span>
        </button>
        {open && (
          <div className="absolute right-0 top-10 z-30 w-72 animate-enter rounded-lg border border-line-strong bg-ink-850 p-3 text-[12.5px] shadow-[var(--shadow-pop)]">
            <div className="eyebrow mb-2">System status</div>
            {online === false ? <p className="text-neg">The API at /api is not reachable. Start the backend on port 8000.</p> : n ? (
              <dl className="grid grid-cols-[1fr_auto] gap-y-1.5">
                <dt className="text-mist">API</dt><dd className="text-snow">v{health?.version} · {latency ?? '—'} ms</dd>
                <dt className="text-mist">LID v2.0</dt><dd><StatusDot ok={n.lid_v2_ready} label={n.lid_v2_ready ? 'loaded' : 'missing'} /></dd>
                <dt className="text-mist">LID v1.1</dt><dd><StatusDot ok={n.lid_ready} label={n.lid_ready ? 'loaded' : 'missing'} /></dd>
                <dt className="text-mist">Sentiment models</dt><dd className="num text-snow">{n.sentiment_models.length}</dd>
                <dt className="text-mist">Transliteration</dt><dd className="text-snow">{n.transliteration_languages.join(', ') || 'none'}</dd>
                <dt className="text-mist">Started</dt><dd className="num text-fog">{health?.started_at.replace('T', ' ')}</dd>
              </dl>
            ) : <Loading rows={3} />}
            {n && n.errors.length > 0 && <ul className="mt-2 space-y-1 text-warn">{n.errors.map((e) => <li key={e}>{e}</li>)}</ul>}
          </div>
        )}
      </div>
    </header>
  )
}

function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [q, setQ] = useState('')
  const [i, setI] = useState(0)
  const nav = useNavigate()
  const items = useMemo(() => {
    const t = q.trim().toLowerCase()
    const base = NAV.map((n) => ({ kind: 'page' as const, id: n.to, label: n.label, group: n.group, description: n.description, icon: n.icon, run: () => nav(n.to), hay: `${n.label} ${n.group} ${n.keywords ?? ''} ${n.description}`.toLowerCase() }))
    const actions = [{ kind: 'action' as const, id: 'refresh', label: 'Reload research data', group: 'Action', description: 'Clear cached registry, benchmarks and experiment data', icon: RefreshCw, run: () => { clearApiCache(); window.location.reload() }, hay: 'reload refresh cache data' }]
    return [...base, ...actions].filter((x) => !t || t.split(/\s+/).every((w) => x.hay.includes(w)))
  }, [q, nav])
  useEffect(() => { if (open) { setQ(''); setI(0) } }, [open])
  useEffect(() => { setI(0) }, [q])
  const go = useCallback((k: number) => { const it = items[k]; if (it) { onClose(); it.run() } }, [items, onClose])
  return (
    <Modal open={open} onClose={onClose} label="Command palette">
      <div className="flex items-center gap-2 border-b border-line px-3">
        <Search className="size-4 text-mist" />
        <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Jump to a tool, page or action…" aria-label="Search"
          onKeyDown={(e) => {
            if (e.key === 'ArrowDown') { e.preventDefault(); setI((x) => Math.min(items.length - 1, x + 1)) }
            if (e.key === 'ArrowUp') { e.preventDefault(); setI((x) => Math.max(0, x - 1)) }
            if (e.key === 'Enter') { e.preventDefault(); go(i) }
          }}
          className="h-12 flex-1 bg-transparent text-[14px] text-snow outline-none placeholder:text-mist" />
        <span className="kbd">Esc</span>
      </div>
      <ul className="scroll-thin max-h-[52vh] overflow-y-auto p-1.5" role="listbox">
        {items.length === 0 && <li className="px-3 py-6 text-center text-[13px] text-mist">No match for “{q}”.</li>}
        {items.map((it, k) => (
          <li key={it.id} role="option" aria-selected={k === i}>
            <button onMouseEnter={() => setI(k)} onClick={() => go(k)} className={cx('flex w-full items-center gap-3 rounded-md px-2.5 py-2 text-left', k === i ? 'bg-white/[0.06]' : '')}>
              <it.icon className="size-4 shrink-0 text-mist" strokeWidth={1.75} />
              <span className="min-w-0 flex-1"><span className="block truncate text-[13px] text-snow">{it.label}</span><span className="block truncate text-[11.5px] text-mist">{it.description}</span></span>
              <span className="text-[11px] text-mist">{it.group}</span>
              {k === i && <CornerDownLeft className="size-3.5 text-mist" />}
            </button>
          </li>
        ))}
      </ul>
    </Modal>
  )
}

function PageSkeleton() {
  return <div className="space-y-4"><div className="skeleton h-6 w-64" /><div className="skeleton h-4 w-96 max-w-full" /><div className="grid gap-4 md:grid-cols-3"><div className="skeleton h-28" /><div className="skeleton h-28" /><div className="skeleton h-28" /></div><div className="skeleton h-64" /></div>
}

// ------------------------------------------------------------------ page parts
export function PageHeader({ eyebrow, title, children, actions, status }: { eyebrow?: string; title: string; children?: ReactNode; actions?: ReactNode; status?: 'experimental' | 'stable' }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0 max-w-3xl">
        {eyebrow && <div className="eyebrow mb-1.5">{eyebrow}</div>}
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-[22px] font-semibold tracking-[-0.02em] text-snow">{title}</h1>
          {status === 'experimental' && <Badge tone="warn" dot>Experimental</Badge>}
        </div>
        {children && <div className="mt-1.5 text-[13px] leading-relaxed text-mist">{children}</div>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

/** Main working area plus a contextual right panel (stacks below on narrow screens). */
export function Workspace({ main, aside }: { main: ReactNode; aside?: ReactNode }) {
  if (!aside) return <>{main}</>
  return (
    <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_320px]">
      <div className="min-w-0 space-y-5">{main}</div>
      <aside className="space-y-4 xl:sticky xl:top-20">{aside}</aside>
    </div>
  )
}
