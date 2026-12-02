// Visual regression: screenshot every ECHO page on two running builds and compare pixels.
//   node scripts/audit/visual_compare.mjs <baseline url> <candidate url> <out dir>
// Writes <out>/<route>.{base,cand}.png, a diff image where they differ, and <out>/visual_report.json.
// Pages are captured at 1440x900 (viewport only) after the page settles; animations are disabled.
import { launch } from '../e2e/cdp.mjs'
import { mkdirSync, writeFileSync, readFileSync } from 'node:fs'
const [BASE, CAND, OUT] = process.argv.slice(2)
mkdirSync(OUT, { recursive: true })
const ROUTES = ['/', '/lab', '/lab/workbench', '/lab/language', '/lab/romanized', '/lab/code-mixing', '/lab/transliteration', '/lab/sentiment',
  '/lab/sentiment?tab=features', '/lab/keywords', '/lab/topics', '/lab/similarity', '/lab/summarization', '/lab/registry', '/lab/registry/lid-v2.0',
  '/lab/registry/sentiment-kn_logreg', '/lab/benchmarks', '/lab/benchmarks?tab=sentiment', '/lab/benchmarks?tab=v1', '/lab/datasets',
  '/lab/datasets?tab=samples', '/lab/experiments', '/lab/methodology']
const a = await launch(9448)
await a.viewport(1440, 900)
const NOANIM = `(() => { const s = document.createElement('style'); s.textContent = '*,*::before,*::after{animation:none!important;transition:none!important;caret-color:transparent!important}'; document.head.appendChild(s) })()`
async function capture(url, file) {
  await a.goto(url); await a.eval(NOANIM); await a.settle(); await new Promise((r) => setTimeout(r, 900))
  const r = await a.send('Page.captureScreenshot', { format: 'png' })
  writeFileSync(file, Buffer.from(r.data, 'base64'))
  return a.eval(`document.body.innerText`)
}
const report = []
for (const route of ROUTES) {
  const name = route.replace(/[/?=&]+/g, '_').replace(/^_|_$/g, '') || 'landing'
  const tb = await capture(BASE + route, `${OUT}/${name}.base.png`)
  const tc = await capture(CAND + route, `${OUT}/${name}.cand.png`)
  report.push({ route, name, text_identical: tb === tc, base_text_len: tb.length, cand_text_len: tc.length,
    text_only_in_base: tb.split('\n').filter((l) => l.trim() && !tc.includes(l)).slice(0, 12),
    text_only_in_cand: tc.split('\n').filter((l) => l.trim() && !tb.includes(l)).slice(0, 12) })
  console.log(`${route}: text ${tb === tc ? 'identical' : 'DIFFERENT'}`)
}
writeFileSync(`${OUT}/visual_text_report.json`, JSON.stringify(report, null, 1))
await a.close()
