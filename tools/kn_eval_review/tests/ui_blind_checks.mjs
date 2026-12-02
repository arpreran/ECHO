// Browser checks for the blind review task. Run through run_tests.py:  node ui_blind_checks.mjs <base url> <review dir>
const { launch } = await import(new globalThis.URL('../../../scripts/e2e/cdp.mjs', import.meta.url).href)
import { readFileSync } from 'node:fs'
const BASE = process.argv[2], RDIR = process.argv[3]
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const a = await launch(9445)
const results = []
const check = (name, cond, extra = '') => { results.push(cond); console.log(`${cond ? 'PASS' : 'FAIL'} ${name}${extra ? '  ' + extra : ''}`) }
const key = async (k, code, vk) => {
  await a.send('Input.dispatchKeyEvent', { type: 'keyDown', key: k, code, windowsVirtualKeyCode: vk, text: k.length === 1 ? k : undefined })
  await a.send('Input.dispatchKeyEvent', { type: 'keyUp', key: k, code, windowsVirtualKeyCode: vk })
  await sleep(150)
}
await a.viewport(1280, 860)
await a.send('Page.navigate', { url: BASE })
await a.waitFor(`document.querySelector('.kn')`, 15000)
await sleep(400)
const vis = (sel) => `(() => { const e = document.querySelector('${sel}'); return !!e && e.offsetParent !== null })()`
check('blind mode on', await a.eval(`document.body.classList.contains('blind')`))
check('first item kn2a-001 with Kannada text', await a.eval(`document.querySelector('.meta .id').textContent === 'kn2a-001' && /[\\u0C80-\\u0CFF]/.test(document.querySelector('.kn').textContent)`))
check('no proposed-label panel visible', !(await a.eval(vis('.prop'))))
check('no "proposed" hint on any button', await a.eval(`document.querySelectorAll('.choice .proposed').length === 0`))
check('category and proposed filters hidden', !(await a.eval(vis('#fcat'))) && !(await a.eval(vis('#flab'))))
check('no gloss shown', await a.eval(`!document.querySelector('.gloss')`))
check('stats do not mention a draft', await a.eval(`!/draft/.test(document.getElementById('stats').innerText)`))
check('blind instructions shown', await a.eval(`/Blind review/.test(document.getElementById('blindhelp').textContent)`))
await key('3', 'Digit3', 51)
await sleep(700)
check('key 3 labels neutral and saves to disk', await a.eval(`document.querySelector('.choice[aria-pressed=true]')?.dataset.l === 'neutral' && document.getElementById('save').textContent.startsWith('Saved to disk')`))
check('no "differs from draft" hint after choosing', await a.eval(`!/draft/i.test(document.getElementById('diff').textContent)`))
await a.eval(`(() => { const j = document.getElementById('jump'); j.value = '7'; j.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter'})) })()`)
check('go to 7 opens kn2a-007', await a.eval(`document.querySelector('.meta .id').textContent === 'kn2a-007'`))
await a.send('Page.navigate', { url: BASE + '?fbclid=x' }); await a.waitFor(`document.querySelector('.kn')`, 15000); await sleep(400)
check('after reload: progress restored (1/100)', await a.eval(`document.getElementById('stats').innerText.includes('1/100')`))
const prog = JSON.parse(readFileSync(`${RDIR}/progress_v0.1.json`, 'utf8'))
check('progress file has kn2a-001 = neutral', prog.reviews['kn2a-001']?.label === 'neutral')
check('no console errors', a.events.exceptions.length === 0 && a.events.console.length === 0, JSON.stringify([a.events.exceptions, a.events.console]).slice(0, 200))
await a.shot('blind_task', false)
console.log(`${results.filter(Boolean).length}/${results.length} passed`)
await a.close()
process.exit(results.every(Boolean) ? 0 : 1)
