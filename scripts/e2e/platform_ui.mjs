// Browser checks for platform additions outside sentiment (research build).
//   node scripts/e2e/platform_ui.mjs http://127.0.0.1:8010
// Language Detector: the opt-in native-script refinement (Hindi/Marathi, Urdu/Sindhi) and the unchanged default.
import { launch, OUT } from './cdp.mjs'
import { mkdirSync } from 'node:fs'
mkdirSync(OUT, { recursive: true })
const B = (process.argv[2] ?? 'http://127.0.0.1:8010').replace(/\/$/, '')
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const a = await launch(9449)
const results = []
const check = (name, cond, extra = '') => { results.push(!!cond); console.log(`${cond ? 'PASS' : 'FAIL'} ${name}${extra ? '  ' + extra : ''}`) }
const setText = (t) => a.eval(`(() => { const x = document.querySelector('textarea'); Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(x, ${JSON.stringify(t)}); x.dispatchEvent(new Event('input', { bubbles: true })) })()`)
const clickBtn = (label) => a.eval(`(() => { const b = [...document.querySelectorAll('button')].find(x => x.textContent.trim().startsWith(${JSON.stringify(label)})); if (b) b.click(); return !!b })()`)
const toggle = () => a.eval(`(() => { const t = document.querySelector('button[role=switch][aria-label^="Hindi/Marathi"]'); if (t) t.click(); return !!t })()`)
const panelText = () => a.eval(`document.querySelector('.native-refine')?.innerText ?? ''`)
await a.viewport(1440, 900)

await a.goto(B + '/lab/language')
check('research toggle present and off by default', await a.eval(`document.querySelector('button[role=switch][aria-label^="Hindi/Marathi"]')?.getAttribute('aria-checked') === 'false'`))
await setText('मी आज ऑफिसला जाणार आहे'); await clickBtn('Detect language')
await a.waitFor(`document.body.innerText.includes('Dominant language')`, 20000); await sleep(400)
check('default: no refinement panel (unchanged behaviour)', (await panelText()) === '')
check('toggle on', await toggle())
for (const [text, want] of [['मी आज ऑफिसला जाणार आहे', 'Marathi'], ['मैं आज दफ्तर जा रहा हूँ', 'Hindi'], ['مان اڄ آفيس ويندس', 'Sindhi'], ['میں آج دفتر جاؤں گا', 'Urdu']]) {
  await setText(text); await clickBtn('Detect language')   // consecutive expected labels differ, so waiting for the exact label is a sound check
  const ok = await a.waitFor(`document.querySelector('.native-refine-label')?.textContent === ${JSON.stringify(want)}`, 20000)
  check(`refinement shows ${want}`, ok, (await panelText()).slice(0, 80).replace(/\n/g, ' '))
  if (want === 'Marathi') { await sleep(300); await a.shot('language_native_refine', false) }
}
await setText('ನಾನು ಇವತ್ತು ಆಫೀಸಿಗೆ ಹೋಗಬೇಕು'); await clickBtn('Detect language')
check('other native scripts: refinement says not needed', await a.waitFor(`(document.querySelector('.native-refine')?.innerText ?? '').includes('Only Devanagari')`, 20000))
const errs = a.events.exceptions.concat(a.events.console.filter((c) => c.type === 'error'))
check('no console errors or exceptions', errs.length === 0, JSON.stringify(errs).slice(0, 200))
check('no failed API responses', a.events.http.filter((h) => h.url.includes('/api/')).length === 0, JSON.stringify(a.events.http).slice(0, 200))
console.log(`${results.filter(Boolean).length}/${results.length} passed`)
await a.close()
process.exit(results.every(Boolean) ? 0 : 1)
