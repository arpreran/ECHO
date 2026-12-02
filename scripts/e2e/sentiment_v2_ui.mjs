// Browser checks for Sentiment v2 (and the unchanged v1 default) against a running research server.
//   node scripts/e2e/sentiment_v2_ui.mjs http://127.0.0.1:8010
// Screenshots go to $AUDIT_OUT (default scripts/e2e/out). Exit code 1 on any failure.
import { launch, OUT } from './cdp.mjs'
import { mkdirSync } from 'node:fs'
mkdirSync(OUT, { recursive: true })
const B = (process.argv[2] ?? 'http://127.0.0.1:8010').replace(/\/$/, '')
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const a = await launch(9447)
const results = []
const check = (name, cond, extra = '') => { results.push(!!cond); console.log(`${cond ? 'PASS' : 'FAIL'} ${name}${extra ? '  ' + extra : ''}`) }
const click = (text, sel = 'button,[role=tab],[role=radio]') => a.eval(`(() => { const e = [...document.querySelectorAll(${JSON.stringify(sel)})].find(x => x.textContent.trim().startsWith(${JSON.stringify(text)}) && (x.offsetParent !== null)); if (!e) return false; e.click(); return true })()`)
const setText = (sel, text) => a.eval(`(() => { const t = document.querySelector(${JSON.stringify(sel)}); const set = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set; set.call(t, ${JSON.stringify(text)}); t.dispatchEvent(new Event('input', { bubbles: true })); return true })()`)
const has = (t) => a.eval(`document.body.innerText.includes(${JSON.stringify(t)})`)
await a.viewport(1440, 900)

// ---------------------------------------------------------------- v1 default unchanged
await a.goto(B + '/lab/sentiment')
check('v1 is the default generation', await a.eval(`[...document.querySelectorAll('[role=radio][aria-checked=true],[role=radio][aria-pressed=true],[aria-checked=true]')].some(e => e.textContent.includes('v1 · production'))`))
check('v1 tabs unchanged', (await has('Analyse & explain')) && (await has('Model features (global)')) && !(await has('LR vs SVM')))
await click('Classify', 'button')
check('v1 classify still works (3-class)', await a.waitFor(`/Why (positive|negative|neutral)\\?/i.test(document.body.innerText)`, 20000))
await sleep(400); await a.shot('v1_sentiment', true)

// ---------------------------------------------------------------- v2 analyse
await a.goto(B + '/lab/sentiment?gen=v2')
check('v2 tabs present', (await has('LR vs SVM')) && (await has('Batch')) && (await has('Evaluation')))
await click('Classify (v2)', 'button')
check('v2 prediction rendered', await a.waitFor(`!!document.querySelector('.v2-label')`, 20000))
const lab = await a.eval(`document.querySelector('.v2-label').textContent`)
check('v2 label is one of 4 classes', ['positive', 'negative', 'neutral', 'mixed'].includes(lab), lab)
check('calibrated probability bars for 4 classes', await a.eval(`['positive','negative','neutral','mixed'].every(c => [...document.querySelectorAll('span')].some(s => s.textContent.trim().toLowerCase() === c))`))
check('language, script, version and sha badges', (await has('language: Kannada')) && (await has('script: native')) && (await has('sentiment-kn-logreg-2.0.0-research')) && (await has('sha ')))
check('confidence / abstention state shown', (await has('confident')) || (await has('not confident')))
check('exact explanation panel', await a.eval(`document.body.innerText.toLowerCase().includes('exact linear decomposition')`))
await a.shot('v2_analyse_factual', true)
// contrast sample -> evidence highlight
await setText('textarea', 'ಊಟ ರುಚಿಯಾಗಿತ್ತು, ಆದರೆ ಸೇವೆ ತುಂಬಾ ನಿಧಾನವಾಗಿತ್ತು.')
await click('Classify (v2)', 'button'); await sleep(300)
check('contrast marker highlighted', await a.waitFor(`[...document.querySelectorAll('mark[data-cue=contrast]')].some(m => m.textContent === 'ಆದರೆ')`, 20000))
await setText('textarea', 'ಈ ಚಿತ್ರ ನನಗೆ ಸ್ವಲ್ಪವೂ ಇಷ್ಟವಾಗಲಿಲ್ಲ.')
await click('Classify (v2)', 'button'); await sleep(300)
check('negation cue highlighted', await a.waitFor(`[...document.querySelectorAll('mark[data-cue=negation]')].some(m => m.textContent === 'ಇಷ್ಟವಾಗಲಿಲ್ಲ')`, 20000))
await a.shot('v2_analyse_negation', true)
await setText('textarea', 'Padam kollam, pakshe climax mosham aayi')
await click('Classify (v2)', 'button'); await sleep(300)
check('romanized Malayalam contrast: pakshe highlighted', await a.waitFor(`[...document.querySelectorAll('mark[data-cue=contrast]')].some(m => m.textContent === 'pakshe') && document.body.innerText.includes('Malayalam model')`, 20000))
await sleep(300); await a.shot('v2_analyse_contrast_ml', true)
// forced language -> v2 warning
await setText('textarea', 'This movie is very good')
await click('kn', '[role=radio],button'); await click('Classify (v2)', 'button'); await sleep(300)
check('forced language shows a v2 warning', await a.waitFor(`!!document.querySelector('[data-warning=unsupported_language_forced]')`, 20000))

// ---------------------------------------------------------------- compare
await click('LR vs SVM', '[role=tab],button'); await sleep(300)
await click('Compare LR vs SVM', 'button')
check('LR vs SVM compare shows two v2 results', await a.waitFor(`document.querySelectorAll('.v2-label').length === 2`, 25000))
await a.shot('v2_compare', true)

// ---------------------------------------------------------------- batch
await click('Batch', '[role=tab],button'); await sleep(300)
await click('Analyse batch', 'button')
check('batch table filled (7 rows)', await a.waitFor(`document.querySelectorAll('.batch-table tbody tr').length === 7`, 30000))
check('batch marks the English line unsupported', await a.eval(`[...document.querySelectorAll('.batch-table tbody tr')].some(r => r.textContent.includes('Worst movie') && r.textContent.includes('unsupported'))`))
check('CSV download offered', await a.eval(`[...document.querySelectorAll('button')].some(b => b.textContent.includes('Download CSV'))`))
await a.shot('v2_batch', true)

// ---------------------------------------------------------------- evaluation
await click('Evaluation', '[role=tab],button'); await sleep(300)
check('evaluation table with 6 models', await a.waitFor(`document.querySelectorAll('.eval-table tbody tr').length === 6`, 20000))
check('candidate panel marked provisional', await has('PROVISIONAL'))
check('ablation panel present', await a.waitFor(`!!document.querySelector('.ablation-table')`, 5000))
check('candidate chart rendered', await a.eval(`!!document.querySelector('.recharts-surface')`))
await a.shot('v2_evaluation', true)

// ---------------------------------------------------------------- features
await click('Model features (global)', '[role=tab],button'); await sleep(300)
check('v2 global features include Mixed', await a.waitFor(`document.body.innerText.toLowerCase().includes('pushes towards mixed')`, 20000))

// ---------------------------------------------------------------- phone layout + console
await a.viewport(390, 844, true)
await a.goto(B + '/lab/sentiment?gen=v2&tab=batch')
check('phone width: no horizontal page overflow', !(await a.eval(`document.documentElement.scrollWidth > window.innerWidth + 1`)))
const errs = a.events.exceptions.concat(a.events.console.filter((c) => c.type === 'error'))
check('no console errors or exceptions', errs.length === 0, JSON.stringify(errs).slice(0, 300))
check('no failed API responses', a.events.http.filter((h) => h.url.includes('/api/')).length === 0, JSON.stringify(a.events.http).slice(0, 300))
console.log(`${results.filter(Boolean).length}/${results.length} passed  (screenshots: ${OUT})`)
await a.close()
process.exit(results.every(Boolean) ? 0 : 1)
