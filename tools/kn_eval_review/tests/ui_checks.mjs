// Browser checks for the review tool (headless Chrome via scripts/e2e/cdp.mjs). Run through run_tests.py, which
// starts a server whose progress/exports go to a temporary folder:  node ui_checks.mjs <base url> <review dir>
const { launch } = await import(new globalThis.URL('../../../scripts/e2e/cdp.mjs', import.meta.url).href)
import { existsSync, readdirSync, readFileSync } from 'node:fs'
const URL = process.argv[2], RDIR = process.argv[3]
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const a = await launch(9444)
const results = []
const check = (name, cond, extra = '') => { results.push(cond); console.log(`${cond ? 'PASS' : 'FAIL'} ${name}${extra ? '  ' + extra : ''}`) }
const key = async (k, code, vk) => {
  await a.send('Input.dispatchKeyEvent', { type: 'keyDown', key: k, code, windowsVirtualKeyCode: vk, text: k.length === 1 ? k : undefined })
  await a.send('Input.dispatchKeyEvent', { type: 'keyUp', key: k, code, windowsVirtualKeyCode: vk })
  await sleep(120)
}
const open = async () => { await a.send('Page.navigate', { url: URL }); await a.waitFor(`document.querySelector('.kn')`, 15000); await sleep(400) }
const st = () => a.eval(`({id: document.querySelector('.meta .id')?.textContent, text: document.querySelector('.kn')?.textContent,
  pressed: [...document.querySelectorAll('.choice[aria-pressed=true]')].map(b => b.dataset.l), diff: document.getElementById('diff')?.textContent,
  stats: document.getElementById('stats').innerText, pos: document.getElementById('pos').textContent, save: document.getElementById('save').textContent,
  notes: document.getElementById('notes')?.value, proposed: document.querySelector('.prop .lab')?.textContent})`)

await a.viewport(1280, 860)
await a.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'light' }] })
await open()
let s = await st()
check('loads first sentence and 0/357', s.id === 'kn-eval-0001' && s.stats.includes('0/357'), s.stats.split('\n')[0])
check('shows Kannada text, gloss, proposed label, category, alternative', s.text.includes('ಉತ್ಪನ್ನ') && s.proposed === 'positive'
  && await a.eval(`!!document.querySelector('.gloss') && document.querySelector('.meta').textContent.includes('strong positive') && document.querySelectorAll('.prop .k').length === 3`))
await a.shot('desk_initial', false)

await key('2', 'Digit2', 50)
await sleep(700)
s = await st()
check('key 2 selects Negative; disagreement hint shown; saved to disk', s.pressed.join() === 'negative' && s.diff.includes('Differs') && s.save.startsWith('Saved to disk'), s.save)
check('proposed label untouched in view', s.proposed === 'positive')
await a.eval(`document.getElementById('notes').focus()`)
await a.send('Input.insertText', { text: 'ಪರೀಕ್ಷಾ ಟಿಪ್ಪಣಿ, "quoted", comma' })
await key('Escape', 'Escape', 27)
await key('ArrowRight', 'ArrowRight', 39)
s = await st()
check('→ moves to next sentence', s.id === 'kn-eval-0002', s.pos)
await key('2', 'Digit2', 50)
await a.eval(`document.querySelector('.choice[data-l=drop]').click()`)
await sleep(600)
s = await st()
check('clicking Drop replaces the label', s.pressed.join() === 'drop' && s.diff.includes('drop'))
await key('ArrowLeft', 'ArrowLeft', 37)
s = await st()
check('← returns; label and notes kept', s.id === 'kn-eval-0001' && s.pressed.join() === 'negative' && s.notes.startsWith('ಪರೀಕ್ಷಾ'))
await key('2', 'Digit2', 50)   // same key again un-selects
s = await st()
check('pressing the chosen label again clears it', s.pressed.length === 0)
await key('2', 'Digit2', 50)
await sleep(600)
s = await st()
check('progress shows 2/357 verified, 2 disagree', s.stats.includes('2/357') && /disagree\s*2/.test(s.stats), s.stats.replace(/\n/g, ' | '))

// filters
await a.eval(`(() => { const f = document.getElementById('fcat'); f.value = 'mixed'; f.dispatchEvent(new Event('change')) })()`)
s = await st()
check('category filter: mixed → 30 items', s.pos.startsWith('1 of 30') && (await a.eval(`document.querySelector('.meta').textContent.includes('mixed')`)), s.pos)
await a.eval(`(() => { const f = document.getElementById('fcat'); f.value = ''; f.dispatchEvent(new Event('change'));
  const l = document.getElementById('flab'); l.value = 'neutral'; l.dispatchEvent(new Event('change')) })()`)
s = await st()
check('proposed-label filter: neutral → 130 items', s.pos.startsWith('1 of 130') && s.proposed === 'neutral', s.pos)
await a.eval(`(() => { const l = document.getElementById('flab'); l.value = ''; l.dispatchEvent(new Event('change'));
  const f = document.getElementById('fstat'); f.value = 'disagree'; f.dispatchEvent(new Event('change')) })()`)
s = await st()
check('status filter: disagrees with draft → 2 items', s.pos.startsWith('1 of 2'), s.pos)
await a.eval(`(() => { const f = document.getElementById('fstat'); f.value = 'todo'; f.dispatchEvent(new Event('change')) })()`)
s = await st()
check('status filter: not reviewed → 355 items', s.pos.startsWith('1 of 355'), s.pos)
await a.eval(`(() => { const f = document.getElementById('fstat'); f.value = ''; f.dispatchEvent(new Event('change')) })()`)
await a.eval(`(() => { const j = document.getElementById('jump'); j.value = '200'; j.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter'})) })()`)
s = await st()
check('go to id 200', s.id === 'kn-eval-0200')
await a.eval(`document.getElementById('nextTodo').click()`)
s = await st()
check('next unreviewed skips reviewed rows', s.id === 'kn-eval-0201')

// reload: restore from disk + browser copy
await open()
s = await st()
check('after reload: progress restored (2/357), opens first unreviewed', s.stats.includes('2/357') && s.id === 'kn-eval-0003', s.id)
await a.eval(`(() => { const j = document.getElementById('jump'); j.value = '1'; j.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter'})) })()`)
s = await st()
check('after reload: label and notes of 0001 intact', s.pressed.join() === 'negative' && s.notes.startsWith('ಪರೀಕ್ಷಾ'))

// browser-only fallback: wipe the disk copy is not done; instead check localStorage holds the same data
const ls = await a.eval(`Object.keys(localStorage).filter(k => k.startsWith('kn-eval-review:v0.1:')).map(k => Object.keys(JSON.parse(localStorage[k]).reviews).length)`)
check('browser backup copy present', ls.length === 1 && ls[0] === 2, JSON.stringify(ls))

// export
await a.eval(`window.confirm = () => true; document.getElementById('export').click()`)
await a.waitFor(`document.getElementById('toast').textContent.startsWith('Exported')`, 8000)
const toast = await a.eval(`document.getElementById('toast').textContent`)
const files = readdirSync(RDIR).filter((f) => f.includes('REVIEWED'))
check('export button writes a reviewed CSV into the review folder', toast.includes('2/357') && files.length === 1, toast)
const csv = readFileSync(`${RDIR}/${files[0]}`, 'utf8')
check('exported CSV carries the reviewer label + notes', csv.includes('ಪರೀಕ್ಷಾ ಟಿಪ್ಪಣಿ') && csv.split('\n')[1].includes(',negative,'))

// query-string URLs (regression: ?fbclid / ?utm_source used to return {"error": "not found"})
for (const q of ['?fbclid=test', '?utm_source=chatgpt.com', 'index.html?source=test']) {
  a.events.console.length = 0; a.events.exceptions.length = 0; a.events.http.length = 0
  await a.send('Page.navigate', { url: URL + q })
  const rendered = await a.waitFor(`document.querySelector('.kn')`, 15000)
  await sleep(500)
  s = await st()
  check(`page renders at /${q} with progress restored`, rendered && s.stats.includes('2/357') && a.events.http.length === 0 && a.events.console.length === 0,
    JSON.stringify(a.events.http).slice(0, 160))
}
// a save made from a query-string URL persists after refresh
await a.eval(`(() => { const j = document.getElementById('jump'); j.value = '3'; j.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter'})) })()`)
await key('3', 'Digit3', 51)
await sleep(800)
s = await st()
check('label chosen on a ?query URL is saved to disk', s.save.startsWith('Saved to disk'), s.save)
await a.send('Page.navigate', { url: URL + '?fbclid=again' }); await a.waitFor(`document.querySelector('.kn')`, 15000); await sleep(400)
await a.eval(`(() => { const j = document.getElementById('jump'); j.value = '3'; j.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter'})) })()`)
s = await st()
check('after refresh: 3/357 and kn-eval-0003 = neutral', s.stats.includes('3/357') && s.id === 'kn-eval-0003' && s.pressed.join() === 'neutral', s.stats.split('\n')[0])
const prog = JSON.parse(readFileSync(`${RDIR}/progress_v0.1.json`, 'utf8'))
check('progress file on disk holds the 3 reviews', Object.values(prog.reviews).filter((r) => r.label).length === 3)
a.events.console.length = 0; a.events.exceptions.length = 0
await a.send('Page.navigate', { url: URL }); await a.waitFor(`document.querySelector('.kn')`, 15000); await sleep(400)

// responsive + dark
await a.viewport(390, 844, true)
await sleep(300)
const overflow = await a.eval(`document.documentElement.scrollWidth > window.innerWidth + 1`)
check('phone width (390px): no horizontal overflow', !overflow)
await a.shot('phone', false)
await a.eval(`document.getElementById('toast').style.display='none'`)
await a.viewport(1280, 860)
await a.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'dark' }] })
await sleep(300)
await a.shot('desk_dark', false)
check('no console errors or exceptions', a.events.exceptions.length === 0 && a.events.console.length === 0, JSON.stringify([a.events.exceptions, a.events.console]).slice(0, 300))
console.log(`${results.filter(Boolean).length}/${results.length} passed`)
await a.close()
process.exit(results.every(Boolean) ? 0 : 1)
