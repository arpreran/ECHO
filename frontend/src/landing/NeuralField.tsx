import { useEffect, useRef } from 'react'
import { LANGS } from './content'
import { useReducedMotion } from './motion'

/**
 * A slowly rotating 3D network of language clusters (Kannada, Tamil, Malayalam, Telugu, English) drawn on a
 * 2D canvas with a hand-written perspective projection: no WebGL, no 3D library.
 * Cost control: device-pixel ratio capped, fewer nodes on small screens, glow drawn from pre-rendered sprites
 * (no shadowBlur), and the loop stops whenever the canvas is off-screen or the tab is hidden.
 * Under prefers-reduced-motion a single still frame is drawn.
 * Purely decorative: the layout is generated from a seeded random generator and encodes no data.
 */

interface P3 { x: number; y: number; z: number }
interface Node3 extends P3 { c: number; r: number; hub: boolean; phase: number }
interface Edge { a: number; b: number; c: number; bridge: boolean }
interface Pulse { e: number; t: number; v: number; dir: 1 | -1 }

function rng(seed: number) {
  return () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296 }
}

function build(small: boolean) {
  const rand = rng(1729)
  const gauss = () => { let u = 0, v = 0; while (!u) u = rand(); while (!v) v = rand(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v) }
  const nodes: Node3[] = []; const edges: Edge[] = []; const dust: (P3 & { phase: number })[] = []
  const perCluster = small ? 15 : 24
  const hubs: number[] = []
  LANGS.forEach((_, c) => {
    const a = (c / LANGS.length) * Math.PI * 2 + 0.4
    const center = { x: Math.cos(a) * 0.92, y: Math.sin(c * 2.3) * 0.38, z: Math.sin(a) * 0.92 }
    const hub = nodes.length; hubs.push(hub)
    nodes.push({ ...center, c, r: 1, hub: true, phase: rand() * 6.28 })
    const members = [hub]
    for (let i = 0; i < perCluster; i++) {
      members.push(nodes.length)
      nodes.push({ x: center.x + gauss() * 0.27, y: center.y + gauss() * 0.24, z: center.z + gauss() * 0.27, c, r: 0.35 + rand() * 0.45, hub: false, phase: rand() * 6.28 })
    }
    // each member links to its two nearest neighbours in the same cluster
    const seen = new Set<string>()
    for (const i of members) {
      const near = members.filter((j) => j !== i).sort((p, q) => d2(nodes[i], nodes[p]) - d2(nodes[i], nodes[q])).slice(0, i === hub ? 6 : 2)
      for (const j of near) { const k = i < j ? `${i}-${j}` : `${j}-${i}`; if (!seen.has(k)) { seen.add(k); edges.push({ a: i, b: j, c, bridge: false }) } }
    }
  })
  // bridges between clusters: neighbours on the ring, and English to every other language
  const en = LANGS.length - 1
  const pairs: [number, number][] = []
  for (let c = 0; c < LANGS.length; c++) pairs.push([c, (c + 1) % LANGS.length])
  for (let c = 0; c < en; c++) if ((c + 1) % LANGS.length !== en && (en + 1) % LANGS.length !== c) pairs.push([c, en])
  const pick = (c: number) => hubs[c] + 1 + Math.floor(rand() * perCluster)
  for (const [p, q] of pairs) {
    edges.push({ a: hubs[p], b: hubs[q], c: p, bridge: true })
    for (let k = 0; k < 2; k++) edges.push({ a: pick(p), b: pick(q), c: p, bridge: true })
  }
  for (let i = 0; i < (small ? 40 : 80); i++) {
    const r = 1.2 + rand() * 1.1, th = rand() * Math.PI * 2, ph = Math.acos(2 * rand() - 1)
    dust.push({ x: r * Math.sin(ph) * Math.cos(th), y: r * Math.cos(ph) * 0.6, z: r * Math.sin(ph) * Math.sin(th), phase: rand() * 6.28 })
  }
  return { nodes, edges, dust, hubs }
}
function d2(a: P3, b: P3) { return (a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2 }

function sprite(color: string) {
  const s = document.createElement('canvas'); s.width = s.height = 64
  const g = s.getContext('2d')!
  const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32)
  grad.addColorStop(0, '#ffffff'); grad.addColorStop(0.12, color); grad.addColorStop(0.4, color + '55'); grad.addColorStop(1, color + '00')
  g.fillStyle = grad; g.fillRect(0, 0, 64, 64)
  return s
}

export function NeuralField({ className, interactive = true, label = true }: { className?: string; interactive?: boolean; label?: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null)
  const reduced = useReducedMotion()

  useEffect(() => {
    const canvas = ref.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    let w = 0, h = 0, dpr = 1, raf = 0, last = 0, time = 0
    let visible = true
    let scene = build(false)
    const sprites = LANGS.map((l) => sprite(l.color))
    const white = sprite('#c8c4ff')
    const pulses: Pulse[] = []
    let spawnIn = 0
    const ptr = { x: 0, y: 0, tx: 0, ty: 0, px: -1e4, py: -1e4 }
    let proj = new Float32Array(scene.nodes.length * 3)
    let active = -1

    const resize = () => {
      const r = canvas.getBoundingClientRect()
      dpr = Math.min(window.devicePixelRatio || 1, 1.75)
      w = r.width; h = r.height
      canvas.width = Math.max(1, Math.round(w * dpr)); canvas.height = Math.max(1, Math.round(h * dpr))
      const small = w < 520
      if ((scene.nodes.length < 100) !== small) { scene = build(small); proj = new Float32Array(scene.nodes.length * 3); pulses.length = 0 }
      if (reduced) draw(0)
    }

    const project = (p: P3, ax: number, ay: number, out: Float32Array | null, i: number) => {
      const cy = Math.cos(ay), sy = Math.sin(ay), cx = Math.cos(ax), sx = Math.sin(ax)
      const x1 = p.x * cy - p.z * sy, z1 = p.x * sy + p.z * cy
      const y2 = p.y * cx - z1 * sx, z2 = p.y * sx + z1 * cx
      const D = 3.3, F = Math.min(w, h) * (w < 520 ? 1.05 : 1.2)
      const s = F / (z2 + D)
      const X = w / 2 + x1 * s, Y = h / 2 + y2 * s
      const depth = Math.max(0, Math.min(1, (D + 1.4 - (z2 + D)) / 2.8))
      if (out) { out[i * 3] = X; out[i * 3 + 1] = Y; out[i * 3 + 2] = depth }
      return [X, Y, depth, s] as const
    }

    function draw(dt: number) {
      if (!ctx) return
      time += dt
      ptr.x += (ptr.tx - ptr.x) * Math.min(1, dt * 2.5); ptr.y += (ptr.ty - ptr.y) * Math.min(1, dt * 2.5)
      const ay = 0.6 + time * 0.07 + ptr.x * 0.35
      const ax = 0.32 + ptr.y * 0.16
      const { nodes, edges, dust, hubs } = scene
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      ctx.clearRect(0, 0, w, h)
      for (let i = 0; i < nodes.length; i++) project(nodes[i], ax, ay, proj, i)

      // hover: nearest language hub within reach lights its cluster
      active = -1
      if (interactive && !reduced) {
        let best = 70 * 70
        hubs.forEach((n, c) => { const dx = proj[n * 3] - ptr.px, dy = proj[n * 3 + 1] - ptr.py; const dd = dx * dx + dy * dy; if (dd < best) { best = dd; active = c } })
      }

      ctx.globalCompositeOperation = 'lighter'
      // dust
      for (const p of dust) {
        const [X, Y, dep] = project(p, ax * 0.6, ay * 0.6, null, 0)
        ctx.globalAlpha = (0.15 + 0.35 * dep) * (0.6 + 0.4 * Math.sin(time * 0.8 + p.phase))
        ctx.fillStyle = '#9aa0ff'
        ctx.fillRect(X, Y, 1.2, 1.2)
      }
      // edges
      ctx.lineWidth = 1
      for (const e of edges) {
        const ax2 = proj[e.a * 3], ay2 = proj[e.a * 3 + 1], bx = proj[e.b * 3], by = proj[e.b * 3 + 1]
        const dep = (proj[e.a * 3 + 2] + proj[e.b * 3 + 2]) / 2
        const lit = active === e.c || (e.bridge && active >= 0 && (nodes[e.a].c === active || nodes[e.b].c === active))
        if (e.bridge) {
          const g = ctx.createLinearGradient(ax2, ay2, bx, by)
          g.addColorStop(0, LANGS[nodes[e.a].c].color); g.addColorStop(1, LANGS[nodes[e.b].c].color)
          ctx.strokeStyle = g
          ctx.globalAlpha = (lit ? 0.55 : 0.1 + 0.22 * dep)
          ctx.setLineDash([2, 5])
        } else {
          ctx.strokeStyle = LANGS[e.c].color
          ctx.globalAlpha = lit ? 0.5 + 0.3 * dep : 0.05 + 0.24 * dep
          ctx.setLineDash([])
        }
        ctx.beginPath(); ctx.moveTo(ax2, ay2); ctx.lineTo(bx, by); ctx.stroke()
      }
      ctx.setLineDash([])

      // pulses travelling along connections
      if (!reduced) {
        spawnIn -= dt
        if (spawnIn <= 0 && pulses.length < 26) { spawnIn = 0.09 + Math.random() * 0.12; pulses.push({ e: Math.floor(Math.random() * edges.length), t: 0, v: 0.35 + Math.random() * 0.5, dir: Math.random() < 0.5 ? 1 : -1 }) }
        for (let i = pulses.length - 1; i >= 0; i--) {
          const p = pulses[i]; p.t += dt * p.v
          if (p.t >= 1) { pulses.splice(i, 1); continue }
          const e = edges[p.e]; const t = p.dir === 1 ? p.t : 1 - p.t
          const X = proj[e.a * 3] + (proj[e.b * 3] - proj[e.a * 3]) * t, Y = proj[e.a * 3 + 1] + (proj[e.b * 3 + 1] - proj[e.a * 3 + 1]) * t
          const dep = proj[e.a * 3 + 2]
          const s = 10 + 8 * dep
          ctx.globalAlpha = Math.sin(p.t * Math.PI) * (0.5 + 0.5 * dep)
          ctx.drawImage(e.bridge ? white : sprites[e.c], X - s / 2, Y - s / 2, s, s)
        }
      }

      // nodes, back to front
      const order = nodes.map((_, i) => i).sort((p, q) => proj[p * 3 + 2] - proj[q * 3 + 2])
      for (const i of order) {
        const n = nodes[i]; const X = proj[i * 3], Y = proj[i * 3 + 1], dep = proj[i * 3 + 2]
        const tw = reduced ? 1 : 0.75 + 0.25 * Math.sin(time * 1.6 + n.phase)
        const boost = active === n.c ? 1.35 : 1
        const s = (n.hub ? 46 : 14 + 16 * n.r) * (0.55 + 0.6 * dep) * boost
        ctx.globalAlpha = (0.35 + 0.65 * dep) * tw
        ctx.drawImage(sprites[n.c], X - s / 2, Y - s / 2, s, s)
      }

      // hub glyphs
      if (label) {
        ctx.globalCompositeOperation = 'source-over'
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle'
        hubs.forEach((n, c) => {
          const X = proj[n * 3], Y = proj[n * 3 + 1], dep = proj[n * 3 + 2]
          const on = active === c
          const size = Math.round((15 + 10 * dep) * (on ? 1.15 : 1))
          ctx.globalAlpha = 0.45 + 0.55 * dep
          ctx.beginPath(); ctx.arc(X, Y, size * 0.95, 0, Math.PI * 2)
          ctx.fillStyle = 'rgba(8,8,10,0.72)'; ctx.fill()
          ctx.strokeStyle = LANGS[c].color; ctx.globalAlpha *= on ? 1 : 0.7; ctx.lineWidth = 1; ctx.stroke()
          ctx.globalAlpha = 0.6 + 0.4 * dep
          ctx.fillStyle = '#ededf0'
          ctx.font = `500 ${size}px "Noto Sans Kannada","Noto Sans Tamil","Noto Sans Malayalam","Noto Sans Telugu",Inter,sans-serif`
          ctx.fillText(LANGS[c].glyph, X, Y + 1)
          if (on) {
            ctx.font = '500 11px "JetBrains Mono",monospace'
            ctx.fillStyle = LANGS[c].color
            ctx.fillText(LANGS[c].name.toUpperCase(), X, Y + size * 0.95 + 14)
          }
        })
      }
      ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over'
    }

    const loop = (t: number) => {
      const dt = last ? Math.min(0.05, (t - last) / 1000) : 0
      last = t
      draw(dt)
      raf = requestAnimationFrame(loop)
    }
    const start = () => { if (!raf && !reduced && visible && !document.hidden) { last = 0; raf = requestAnimationFrame(loop); canvas.dataset.animating = 'true' } }
    const stop = () => { if (raf) cancelAnimationFrame(raf); raf = 0; canvas.dataset.animating = 'false' }

    const ro = new ResizeObserver(resize)
    ro.observe(canvas)
    resize()
    const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) start(); else stop() })
    io.observe(canvas)
    const onVis = () => (document.hidden ? stop() : start())
    document.addEventListener('visibilitychange', onVis)
    const onMove = (e: PointerEvent) => {
      if (!raf) return
      const r = canvas.getBoundingClientRect()
      ptr.tx = Math.max(-1, Math.min(1, ((e.clientX - r.left) / r.width) * 2 - 1))
      ptr.ty = Math.max(-1, Math.min(1, ((e.clientY - r.top) / r.height) * 2 - 1))
      ptr.px = e.clientX - r.left; ptr.py = e.clientY - r.top
    }
    const onLeave = () => { ptr.tx = 0; ptr.ty = 0; ptr.px = ptr.py = -1e4 }
    if (interactive) { window.addEventListener('pointermove', onMove, { passive: true }); document.addEventListener('pointerleave', onLeave) }
    if (reduced) { canvas.dataset.animating = 'false'; draw(0); document.fonts?.ready.then(() => draw(0)) } else start()

    return () => {
      stop(); ro.disconnect(); io.disconnect()
      document.removeEventListener('visibilitychange', onVis)
      window.removeEventListener('pointermove', onMove); document.removeEventListener('pointerleave', onLeave)
    }
  }, [reduced, interactive, label])

  return <canvas ref={ref} className={className} aria-hidden="true" data-testid="neural-field" />
}
