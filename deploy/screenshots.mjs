// Screenshots of a deployed ECHO (local container or public URL).
//   node deploy/screenshots.mjs <base url> <out dir>
import { launch } from '../scripts/e2e/cdp.mjs'
import { mkdirSync, writeFileSync } from 'node:fs'
const [B, OUT] = [process.argv[2].replace(/\/$/, ''), process.argv[3]]
mkdirSync(OUT, { recursive: true })
const a = await launch(9451)
await a.viewport(1440, 900)
const shot = async (name) => { const r = await a.send('Page.captureScreenshot', { format: 'png' }); writeFileSync(`${OUT}/${name}.png`, Buffer.from(r.data, 'base64')) }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
for (const [route, name] of [['/', '01_landing'], ['/lab', '02_overview'], ['/lab/code-mixing', '04_code_mixing'], ['/lab/transliteration', '05_transliteration'],
  ['/lab/benchmarks', '08_benchmarks'], ['/lab/registry', '09_registry']]) {
  await a.goto(B + route); await sleep(1200); await shot(name)
}
await a.goto(B + '/lab/language')
await a.eval(`document.querySelector('button[role=switch][aria-label^="Hindi/Marathi"]').click()`)
await a.eval(`(() => { const x = document.querySelector('textarea'); Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(x, 'मी आज ऑफिसला जाणार आहे'); x.dispatchEvent(new Event('input', { bubbles: true })) })()`)
await a.eval(`[...document.querySelectorAll('button')].find(b => b.textContent.trim().startsWith('Detect language')).click()`)
await a.waitFor(`!!document.querySelector('.native-refine-label')`, 20000); await sleep(500); await shot('03_language_detector_native_refine')
await a.goto(B + '/lab/sentiment?gen=v2')
await a.eval(`(() => { const x = document.querySelector('textarea'); Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(x, 'Padam kollam, pakshe climax mosham aayi'); x.dispatchEvent(new Event('input', { bubbles: true })) })()`)
await a.eval(`[...document.querySelectorAll('button')].find(b => b.textContent.trim().startsWith('Classify (v2)')).click()`)
await a.waitFor(`!!document.querySelector('.v2-label')`, 20000); await sleep(500); await shot('06_sentiment_v2')
await a.goto(B + '/lab/sentiment?gen=v2&tab=evaluation'); await sleep(1500); await shot('07_sentiment_v2_evaluation')
await a.close()
console.log('screenshots ->', OUT)
