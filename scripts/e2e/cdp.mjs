// Minimal Chrome DevTools Protocol driver for the ECHO UI audit (no dependencies; Node >= 22).
import { spawn } from 'node:child_process'
import { mkdirSync, writeFileSync } from 'node:fs'

export const OUT = process.env.AUDIT_OUT ?? new URL('./out', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1')
mkdirSync(OUT, { recursive: true })
const CHROME = process.env.CHROME ?? 'C:/Program Files/Google/Chrome/Application/chrome.exe'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

export async function launch(port = 9333) {
  const proc = spawn(CHROME, ['--headless=new', '--disable-gpu', `--remote-debugging-port=${port}`, '--no-first-run', '--hide-scrollbars',
    `--user-data-dir=${OUT}/profile-${Date.now()}`, '--window-size=1440,900', 'about:blank'], { stdio: 'ignore' })
  let ver
  for (let i = 0; i < 50 && !ver; i++) { try { ver = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json() } catch { await sleep(200) } }
  const targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json()
  const page = targets.find((t) => t.type === 'page')
  const ws = new WebSocket(page.webSocketDebuggerUrl)
  await new Promise((r) => ws.addEventListener('open', r))
  let id = 0
  const pending = new Map()
  const events = { console: [], exceptions: [], failed: [], http: [] }
  ws.addEventListener('message', (m) => {
    const msg = JSON.parse(m.data)
    if (msg.id && pending.has(msg.id)) { const { res, rej } = pending.get(msg.id); pending.delete(msg.id); msg.error ? rej(new Error(msg.error.message)) : res(msg.result) }
    else if (msg.method === 'Runtime.consoleAPICalled' && ['error', 'warning', 'assert'].includes(msg.params.type))
      events.console.push({ type: msg.params.type, text: msg.params.args.map((a) => a.value ?? a.description ?? '').join(' ').slice(0, 300), at: cur.url })
    else if (msg.method === 'Runtime.exceptionThrown') events.exceptions.push({ text: (msg.params.exceptionDetails.exception?.description ?? msg.params.exceptionDetails.text).slice(0, 400), at: cur.url })
    else if (msg.method === 'Log.entryAdded' && msg.params.entry.level === 'error') events.console.push({ type: 'log', text: msg.params.entry.text.slice(0, 300), url: msg.params.entry.url, at: cur.url })
    else if (msg.method === 'Network.loadingFailed' && !msg.params.canceled) events.failed.push({ error: msg.params.errorText, at: cur.url })
    else if (msg.method === 'Network.responseReceived' && msg.params.response.status >= 400) events.http.push({ status: msg.params.response.status, url: msg.params.response.url, at: cur.url })
  })
  const cur = { url: '' }
  const send = (method, params = {}) => new Promise((res, rej) => { const i = ++id; pending.set(i, { res, rej }); ws.send(JSON.stringify({ id: i, method, params })) })
  await send('Runtime.enable'); await send('Log.enable'); await send('Network.enable'); await send('Page.enable')
  await send('Browser.grantPermissions', { permissions: ['clipboardReadWrite', 'clipboardSanitizedWrite'] }).catch(() => {})

  const api = {
    events, send, cur,
    async eval(expr) {
      const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true })
      if (r.exceptionDetails) throw new Error('eval: ' + (r.exceptionDetails.exception?.description ?? r.exceptionDetails.text))
      return r.result.value
    },
    async viewport(width, height, mobile = false) {
      await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile })
    },
    async goto(url, waitMs = 0) {
      cur.url = url
      await send('Page.navigate', { url })
      await api.waitFor(`document.readyState === 'complete'`, 15000)
      await api.settle()
      if (waitMs) await sleep(waitMs)
    },
    /** wait until no skeletons are visible and the page stopped changing */
    async settle(timeout = 15000) {
      const t0 = Date.now(); let last = ''
      while (Date.now() - t0 < timeout) {
        const s = await api.eval(`document.querySelectorAll('.skeleton,[role=status]').length + ':' + document.body.innerText.length`)
        if (s.startsWith('0:') && s === last) return true
        last = s; await sleep(350)
      }
      return false
    },
    async waitFor(pred, timeout = 15000) {
      const t0 = Date.now()
      while (Date.now() - t0 < timeout) { try { if (await api.eval(`!!(${pred})`)) return true } catch { /* not ready */ } await sleep(150) }
      return false
    },
    async shot(name, full = true) {
      const m = await api.eval(`({w: document.documentElement.scrollWidth, h: Math.min(document.documentElement.scrollHeight, 6000)})`)
      const r = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: full, clip: full ? { x: 0, y: 0, width: m.w, height: m.h, scale: 1 } : undefined })
      writeFileSync(`${OUT}/${name}.png`, Buffer.from(r.data, 'base64'))
    },
    async close() { ws.close(); proc.kill() },
  }
  // page helpers available as window.__a
  await send('Page.addScriptToEvaluateOnNewDocument', { source: `
    window.__a = {
      byText(text, sel = 'button,a,[role=tab],[role=radio],[role=option]') {
        const els = [...document.querySelectorAll(sel)].filter(e => e.offsetParent !== null || e.getClientRects().length)
        return els.find(e => e.textContent.trim() === text) || els.find(e => e.textContent.trim().startsWith(text)) || els.find(e => (e.getAttribute('aria-label')||'') === text) || els.find(e => e.textContent.includes(text))
      },
      click(text, sel) { const e = this.byText(text, sel); if (!e) return 'NOT FOUND: ' + text; e.click(); return 'ok' },
      type(sel, value) {
        const el = typeof sel === 'string' ? document.querySelector(sel) : sel
        if (!el) return 'NOT FOUND: ' + sel
        const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : el.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype
        Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, value)
        el.dispatchEvent(new Event(el.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true }))
        return 'ok'
      },
      text() { return document.querySelector('main')?.innerText ?? document.body.innerText },
      overflowX() { return document.documentElement.scrollWidth - document.documentElement.clientWidth },
      h1() { return document.querySelector('h1')?.textContent ?? null },
    };` })
  return api
}
