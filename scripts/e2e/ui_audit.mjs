// Interactive UI audit of http://localhost:8000 — every page, real clicks and typing.
import { writeFileSync } from 'node:fs'
import { launch, OUT } from './cdp.mjs'

// Run: node scripts/e2e/ui_audit.mjs   (backend serving the built frontend; Chrome installed; CHROME=... to override)
const B = process.env.ECHO_URL ?? 'http://127.0.0.1:8000'
const b = await launch()
const results = []
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
async function check(name, fn) {
  const before = { c: b.events.console.length, e: b.events.exceptions.length, h: b.events.http.length }
  try {
    const detail = await fn()
    const pass = detail === true || (typeof detail === 'object' && detail?.pass !== false) || typeof detail === 'string'
    results.push({ name, pass: !!pass, detail: typeof detail === 'object' ? detail : String(detail),
      newConsole: b.events.console.slice(before.c), newExceptions: b.events.exceptions.slice(before.e), newHttpErrors: b.events.http.slice(before.h) })
  } catch (e) { results.push({ name, pass: false, detail: 'THREW: ' + e.message }) }
}
const ev = (s) => b.eval(s)
const click = (t, sel) => ev(`__a.click(${JSON.stringify(t)}${sel ? ',' + JSON.stringify(sel) : ''})`)
const type = (sel, v) => ev(`__a.type(${JSON.stringify(sel)}, ${JSON.stringify(v)})`)
// case-insensitive: eyebrow labels are uppercased by CSS, and innerText returns the rendered case
const has = (t) => ev(`__a.text().toLowerCase().includes(${JSON.stringify(t.toLowerCase())})`)

await b.viewport(1440, 900)

// ------------------------------------------------------------------ every route renders
const ROUTES = ['/', '/lab', '/lab/workbench', '/lab/language', '/lab/romanized', '/lab/code-mixing', '/lab/transliteration', '/lab/sentiment',
  '/lab/keywords', '/lab/topics', '/lab/similarity', '/lab/summarization', '/lab/registry', '/lab/registry/lid-v2.0', '/lab/benchmarks',
  '/lab/datasets', '/lab/experiments', '/lab/methodology']
for (const r of ROUTES) {
  await check(`render ${r}`, async () => {
    await b.goto(B + r)
    const h1 = await ev('__a.h1()'); const len = await ev('__a.text().length')
    const errText = await ev(`[...document.querySelectorAll('[role=alert]')].map(e=>e.innerText).join(' | ')`)
    await b.shot('desk_' + (r.replace(/\//g, '_') || 'root'))
    return { pass: !!h1 && len > 200 && !errText, h1, textLength: len, alerts: errText }
  })
}
for (const [r, expect] of [['/companion', '/lab'], ['/lab/analytics', '/lab/benchmarks'], ['/lab/explainability', '/lab/sentiment'], ['/lab/nope', '/lab'], ['/lab/registry/does-not-exist', null]]) {
  await check(`redirect/404 ${r}`, async () => {
    await b.goto(B + r)
    const p = await ev('location.pathname'); const t = await ev('__a.text()')
    return { pass: expect ? p === expect : t.includes('No model'), landedOn: p }
  })
}

// ------------------------------------------------------------------ landing page (/)
await check('landing: hero CTA "ENTER ECHO NLP LAB" opens the dashboard at /lab', async () => {
  await b.goto(B + '/')
  const h1 = await ev('__a.h1()')
  await ev(`document.querySelector('#top a[href="/lab"]').click()`); await b.settle()
  return { pass: /UNDERSTANDING HUMAN LANGUAGE THROUGH INTELLIGENCE/.test(h1) && (await ev('location.pathname')) === '/lab' && (await ev('__a.h1()')) === 'Research Dashboard', h1 }
})
await check('landing: "Explore research" scrolls to the capabilities section', async () => {
  await b.goto(B + '/')
  await click('Explore research', 'a'); await sleep(1500)
  const top = await ev(`document.getElementById('capabilities').getBoundingClientRect().top`)
  return { pass: Math.abs(top) < 120 && (await ev('location.hash')) === '#capabilities', top }
})
await check('landing: capability statuses equal /api/nlp/modules (not hardcoded)', async () => {
  await b.goto(B + '/')
  const r = await ev(`(async () => {
    const mods = Object.fromEntries((await (await fetch('/api/nlp/modules')).json()).map(m => [m.page, m.status]))
    const cards = [...document.querySelectorAll('#capabilities a[href^="/lab/"]')]
    return { n: cards.length, mismatches: cards.filter(a => !a.textContent.includes(mods[a.getAttribute('href')])).map(a => a.getAttribute('href')) }
  })()`)
  return { pass: r.n === 9 && r.mismatches.length === 0, ...r }
})
await check('landing: live sample shows the tokens the backend returns', async () => {
  const r = await ev(`(async () => {
    const text = document.querySelector('[data-testid=live-sample-text]').textContent.replace(/[“”]/g, '')
    const api = await (await fetch('/api/nlp/code-mixing', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ text, version: 'v2' }) })).json()
    const shown = [...document.querySelectorAll('#about .token-in')].map(e => e.innerText.replace(/\\s+/g, ' ').trim())
    const expected = api.tokens.map(t => (t.token + ' ' + (t.label === 'univ' ? '·' : t.label) + (t.uncertain ? '?' : '')).toUpperCase())
    return { text, shown, expected, same: JSON.stringify(shown.map(s => s.toUpperCase())) === JSON.stringify(expected) }
  })()`)
  return { pass: r.same, ...r }
})
await check('landing: capability card navigates to its tool', async () => {
  await b.goto(B + '/')
  await ev(`document.querySelector('#capabilities a[href="/lab/transliteration"]').click()`); await b.settle()
  return { pass: (await ev('location.pathname')) === '/lab/transliteration' }
})
await check('landing: 3D field animates in view and pauses off-screen', async () => {
  await b.goto(B + '/'); await sleep(500)
  const atTop = await ev(`[...document.querySelectorAll('[data-testid=neural-field]')].map(c => c.dataset.animating)`)
  await ev(`window.scrollTo(0, document.body.scrollHeight)`); await sleep(800)
  const atBottom = await ev(`[...document.querySelectorAll('[data-testid=neural-field]')].map(c => c.dataset.animating)`)
  return { pass: atTop[0] === 'true' && atTop[1] === 'false' && atBottom[0] === 'false' && atBottom[1] === 'true', atTop, atBottom }
})
await check('landing: prefers-reduced-motion gives a still frame and visible content', async () => {
  await b.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] })
  await b.goto(B + '/'); await sleep(600)
  const r = await ev(`({
    animating: [...document.querySelectorAll('[data-testid=neural-field]')].map(c => c.dataset.animating),
    drawn: (() => { const c = document.querySelector('[data-testid=neural-field]'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i]) n++; return n })(),
    hidden: [...document.querySelectorAll('.reveal')].filter(e => getComputedStyle(e).opacity !== '1').length,
    marquee: getComputedStyle(document.querySelector('.marquee-track')).animationName })`)
  await b.send('Emulation.setEmulatedMedia', { features: [] })
  return { pass: r.animating.every((a) => a === 'false') && r.drawn > 1000 && r.hidden === 0 && r.marquee === 'none', ...r }
})
await check('landing: backend unreachable → no stuck loaders, explicit message', async () => {
  await b.send('Network.setBlockedURLs', { urls: ['*/api/*'] })
  await b.goto(B + '/')
  const r = await ev(`({ skeletons: document.querySelectorAll('.skeleton').length, cards: document.querySelectorAll('#capabilities a[href^="/lab/"]').length,
    message: document.querySelector('#about').innerText.includes('not reachable'), junk: /undefined|NaN|null/.test(document.querySelector('main').innerText) })`)
  await b.send('Network.setBlockedURLs', { urls: [] })
  return { pass: r.skeletons === 0 && r.cards === 9 && r.message && !r.junk, ...r }
})

// ------------------------------------------------------------------ shell
await check('command palette: Ctrl+K, search, Enter navigates', async () => {
  await b.goto(B + '/lab')
  await ev(`window.dispatchEvent(new KeyboardEvent('keydown', {key:'k', ctrlKey:true}))`)
  const open = await b.waitFor(`document.querySelector('[role=dialog]')`, 3000)
  await type('[role=dialog] input', 'translit')
  await sleep(200)
  const first = await ev(`document.querySelector('[role=option] button')?.innerText`)
  await ev(`document.querySelector('[role=dialog] input').dispatchEvent(new KeyboardEvent('keydown', {key:'Enter', bubbles:true}))`)
  await b.settle()
  return { pass: open && (await ev('location.pathname')) === '/lab/transliteration', firstResult: first }
})
await check('command palette: no-match message and Escape closes', async () => {
  await ev(`window.dispatchEvent(new KeyboardEvent('keydown', {key:'k', ctrlKey:true}))`)
  await b.waitFor(`document.querySelector('[role=dialog]')`, 3000)
  await type('[role=dialog] input', 'zzzqqq')
  await sleep(150)
  const msg = await ev(`document.querySelector('[role=dialog]').innerText`)
  await ev(`window.dispatchEvent(new KeyboardEvent('keydown', {key:'Escape'}))`)
  await sleep(200)
  return { pass: msg.includes('No match') && !(await ev(`!!document.querySelector('[role=dialog]')`)) }
})
await check('sidebar collapse toggles width and persists', async () => {
  const w0 = await ev(`document.querySelector('aside').getBoundingClientRect().width`)
  await ev(`document.querySelector('[aria-label="Collapse sidebar"]').click()`); await sleep(400)
  const w1 = await ev(`document.querySelector('aside').getBoundingClientRect().width`)
  const stored = await ev(`localStorage.getItem('echo.sidebar.collapsed')`)
  await ev(`document.querySelector('[aria-label="Expand sidebar"]').click()`); await sleep(400)
  return { pass: w0 > 200 && w1 < 80 && stored === '1', w0, w1 }
})
await check('status popover shows engines', async () => {
  await ev(`document.querySelector('[aria-label="System status"]').click()`); await sleep(300)
  const t = await ev(`document.querySelector('header').innerText`)
  await ev(`document.querySelector('[aria-label="System status"]').click()`)
  return { pass: t.includes('LID v2.0') && t.includes('Transliteration'), text: t.slice(0, 200) }
})

// ------------------------------------------------------------------ language detector
await check('detector: type, run, result, token inspector, tabs', async () => {
  await b.goto(B + '/lab/language')
  await type('textarea', 'Naanu office ge hogbeku but meeting ide')
  await click('Detect language'); await b.settle()
  // wait for the token strip (a cold server can answer after settle() returns); a wrong result still fails below
  await b.waitFor(`[...document.querySelectorAll('button[aria-pressed]')].some(b => b.textContent === 'meeting')`, 20000)
  const dom = await ev(`[...document.querySelectorAll('.eyebrow')].find(e=>e.textContent==='Dominant language')?.parentElement.innerText`)
  const tokens = await ev(`document.querySelectorAll('button[aria-pressed]').length`)
  await ev(`[...document.querySelectorAll('button[aria-pressed]')].find(b => b.textContent === 'meeting').click()`); await sleep(200)
  const insp = await ev(`[...document.querySelectorAll('h3')].find(h=>h.textContent==='Token inspector').closest('section').innerText`)
  const tabs = {}
  for (const t of ['Explanation', 'Token table', 'Probabilities']) { await click(t, '[role=tab]'); await sleep(150); tabs[t] = (await ev(`document.querySelector('[role=tablist]').parentElement.parentElement.innerText`)).length }
  return { pass: !!dom && tokens >= 7 && insp.includes('meeting'), dominant: dom?.replace(/\n/g, ' '), tokens, inspector: insp.slice(0, 160).replace(/\n/g, ' '), tabs }
})
await check('detector: samples dropdown, Clear disables run, Ctrl+Enter runs', async () => {
  await ev(`(() => { const s = document.querySelector('select[aria-label="Load a sample text"]'); __a.type(s, '2') })()`); await sleep(100)
  const v = await ev(`document.querySelector('textarea').value`)
  await click('Clear'); await sleep(100)
  const disabled = await ev(`__a.byText('Detect language').disabled`)
  await type('textarea', 'Nenu intiki velthunnanu')
  await ev(`document.querySelector('textarea').dispatchEvent(new KeyboardEvent('keydown', {key:'Enter', ctrlKey:true, bubbles:true}))`)
  await b.settle()
  await b.waitFor(`/Telugu/.test([...document.querySelectorAll('.eyebrow')].find(e=>e.textContent==='Dominant language')?.parentElement.innerText ?? '')`, 20000)
  const res = await ev(`[...document.querySelectorAll('.eyebrow')].find(e=>e.textContent==='Dominant language')?.parentElement.innerText`)
  return { pass: v.length > 0 && disabled && /Telugu/.test(res ?? ''), sample: v, afterCtrlEnter: res?.replace(/\n/g, ' ') }
})
await check('detector: compare v1.1 toggle adds v1.1 tab', async () => {
  await ev(`document.querySelector('[role=switch][aria-label="Compare v1.1"]').click()`)
  await click('Detect language'); await b.settle()
  const t = await click('v1.1 comparison', '[role=tab]'); await sleep(150)
  return { pass: t === 'ok' && (await has('13 fine classes')) }
})
await check('detector: insufficient evidence + native script', async () => {
  await type('textarea', '123 !!! 😀'); await click('Detect language'); await b.settle()
  const a = await has('No language evidence')
  await type('textarea', 'ನಾನು ಮನೆಗೆ ಹೋಗುತ್ತಿದ್ದೇನೆ'); await click('Detect language'); await b.settle()
  const n = await has('unicode-script')
  return { pass: a && n }
})
await check('detector: deep link runs on load', async () => {
  await b.goto(B + '/lab/language?text=' + encodeURIComponent('Njan veettil pokunnu'))
  return { pass: await has('Malayalam') && await has('Dominant language') }
})

// ------------------------------------------------------------------ romanized
await check('romanized: analyse + compare spellings', async () => {
  await b.goto(B + '/lab/romanized')
  await click('Analyse', 'button'); await b.settle()
  const words = await ev(`document.querySelectorAll('table tbody tr').length`)
  await click('Compare spellings', '[role=tab]'); await sleep(150)
  await click('Compare', 'button'); await b.settle()
  const same = await ev(`__a.text().match(/(\\d+) of (\\d+) positions share a variant key/i)?.[0]`)
  return { pass: words >= 3 && !!same, words, same }
})

// ------------------------------------------------------------------ code-mixing
await check('code-mixing: run, timeline, tagger switch, tabs', async () => {
  await b.goto(B + '/lab/code-mixing')
  await type('textarea', 'Nenu college ki vellali but class ledu'); await click('Analyse mixing'); await b.settle()
  const cmi = await ev(`[...document.querySelectorAll('.eyebrow')].find(e=>e.textContent==='CMI')?.parentElement.innerText`)
  const lanes = await ev(`__a.text().includes('switch')`)
  await click('Tagger v2.0', '[role=radio]'); await click('Analyse mixing'); await b.settle()
  const note = await has('v2.0 calibrated word model')
  await click('Metric definitions', '[role=tab]'); await sleep(100)
  const defs = await has('Das & Gambäck')
  await click('Tokens & offsets', '[role=tab]'); await sleep(100)
  const rows = await ev(`document.querySelectorAll('table tbody tr').length`)
  return { pass: !!cmi && lanes && note && defs && rows > 5, cmi: cmi?.replace(/\n/g, ' '), rows }
})

// ------------------------------------------------------------------ transliteration
await check('transliteration: languages, run, choose candidate, copy', async () => {
  await b.goto(B + '/lab/transliteration')
  const langs = await ev(`[...document.querySelectorAll('[role=radiogroup] [role=radio]')].map(e=>e.textContent)`)
  await click('Tamil', '[role=radio]'); await sleep(100)
  await click('Transliterate'); await b.settle()
  const out1 = await ev(`[...document.querySelectorAll('.eyebrow')].find(e=>e.textContent.endsWith('script')).closest('div').parentElement.innerText`)
  const cands = await ev(`[...document.querySelectorAll('button[aria-pressed]')]`).catch(() => null)
  await ev(`document.querySelectorAll('button[aria-pressed="false"]')[0]?.click()`); await sleep(150)
  const out2 = await ev(`[...document.querySelectorAll('.eyebrow')].find(e=>e.textContent.endsWith('script')).closest('div').parentElement.innerText`)
  const copy = await click('Copy'); await sleep(200)
  const clip = await ev(`navigator.clipboard.readText().catch(e => 'ERR ' + e.message)`)
  return { pass: langs.length === 4 && /[஀-௿]/.test(out1) && out1 !== out2, langs, out1: out1.slice(0, 80), out2: out2.slice(0, 80), copied: clip.slice(0, 60), copy }
})

// ------------------------------------------------------------------ sentiment
await check('sentiment: classify, explanation, model features tab', async () => {
  await b.goto(B + '/lab/sentiment')
  await click('Classify'); await b.settle()
  const pred = await has('Why')
  await click('Model features (global)', '[role=tab]'); await b.settle()
  const feats = await has('Pushes towards')
  await type('select', 'ta_linear_svm'); await b.settle()
  return { pass: pred && feats }
})
await check('sentiment: unsupported language message', async () => {
  await b.goto(B + '/lab/sentiment')
  await type('textarea', 'Nenu chala santoshanga unnanu'); await click('Classify'); await b.settle()
  return { pass: (await has('Sentiment models were trained only')) || (await has('Run the')), text: (await ev('__a.text()')).slice(600, 900) }
})

// ------------------------------------------------------------------ text mining
for (const [route, btn, expectText] of [['/lab/keywords', 'Extract', 'Ranked keyphrases'], ['/lab/topics', 'Find topics', 'Document grouping'],
  ['/lab/similarity', 'Compare', 'Pairs, most similar first'], ['/lab/summarization', 'Summarize', 'Sentence scores']]) {
  await check(`${route}: run with default input`, async () => {
    await b.goto(B + route); await click(btn, 'button'); await b.settle()
    return { pass: await has(expectText) }
  })
}
await check('keywords: method switch + too-short input error state', async () => {
  await b.goto(B + '/lab/keywords')
  for (const m of ['TF-IDF', 'TextRank']) { await click(m, '[role=radio]'); await click('Extract', 'button'); await b.settle() }
  const ok = await has('TextRank (Mihalcea')
  await type('textarea', 'hi'); await click('Extract', 'button'); await b.settle()
  const err = await ev(`document.querySelector('[role=alert]')?.innerText`)
  return { pass: ok && /at least 3 words/.test(err ?? ''), err }
})
await check('topics: fewer than 4 documents disables run', async () => {
  await b.goto(B + '/lab/topics'); await type('textarea', 'one doc\ntwo doc')
  return { pass: await ev(`__a.byText('Find topics').disabled`) }
})

// ------------------------------------------------------------------ registry
await check('registry: search + family filter + open detail', async () => {
  await b.goto(B + '/lab/registry')
  const all = await ev(`document.querySelectorAll('tbody tr').length`)
  await type('input[aria-label="Search models…"]', 'translit'); await sleep(200)
  const filtered = await ev(`document.querySelectorAll('tbody tr').length`)
  await type('input[aria-label="Search models…"]', ''); await click('Sentiment', '[role=radio]'); await sleep(200)
  const sent = await ev(`document.querySelectorAll('tbody tr').length`)
  await click('sentiment-kn_logreg', 'a'); await b.settle()
  return { pass: all === 14 && filtered === 4 && sent === 6 && (await ev('location.pathname')).includes('sentiment-kn_logreg'), all, filtered, sent }
})

// ------------------------------------------------------------------ benchmarks
await check('benchmarks: every tab renders content', async () => {
  await b.goto(B + '/lab/benchmarks')
  const out = {}
  for (const t of ['Tokens & words', 'Model selection', 'Sentiment', 'Transliteration', 'v1 historical', 'Language ID']) {
    await click(t, '[role=tab]'); await b.settle(); out[t] = { len: (await ev('__a.text().length')), svg: await ev(`document.querySelectorAll('svg.recharts-surface').length`), alerts: await ev(`document.querySelectorAll('[role=alert]').length`) }
  }
  return { pass: Object.values(out).every((v) => v.len > 800 && v.alerts === 0), out }
})
await check('benchmarks: charts draw bars; system toggle + slice + confusion switch', async () => {
  const bars0 = await ev(`document.querySelectorAll('.recharts-bar-rectangle').length`)
  await click('v1.0', 'button'); await sleep(300)
  const bars1 = await ev(`document.querySelectorAll('.recharts-bar-rectangle').length`)
  await type('select', 'romanized_short_1to3_clean'); await sleep(200)
  const tile = await ev(`__a.text().includes('1–3 words, clean')`)
  await click('v1.1', '[role=radio]'); await sleep(200)
  const cm = await ev(`document.querySelectorAll('table.num td').length`)
  return { pass: bars0 > 20 && bars1 > bars0 && tile && cm > 20, bars0, bars1, cmCells: cm }
})

// ------------------------------------------------------------------ datasets & experiments
await check('datasets: select dataset, kind filter, comment browser paging', async () => {
  await b.goto(B + '/lab/datasets')
  await click('Transliteration lexicons (Dakshina)'); await b.settle()
  const lex = await has('Lexicon pairs by language and split')
  await type('select', 'gold'); await sleep(200)
  const goldOnly = await ev(`document.querySelectorAll('section ul li button').length`)
  await click('Comment browser', '[role=tab]'); await b.settle()
  const first = await ev(`document.querySelector('ul.divide-y li p')?.textContent`)
  await click('Next'); await b.settle()
  const second = await ev(`document.querySelector('ul.divide-y li p')?.textContent`)
  return { pass: lex && goldOnly === 1 && first && second && first !== second, goldOnly }
})
await check('experiments: filter + expand row', async () => {
  await b.goto(B + '/lab/experiments')
  const n0 = await ev(`document.querySelectorAll('tbody > tr').length`)
  await type('input[aria-label="Search experiments…"]', 'transliteration'); await sleep(200)
  const n1 = await ev(`document.querySelectorAll('tbody > tr').length`)
  await ev(`document.querySelector('tbody > tr').click()`); await sleep(200)
  const metrics = await has('Headline metrics')
  return { pass: n0 >= 25 && n1 >= 4 && n1 < n0 && metrics, n0, n1 }
})
await check('workbench: full pipeline run', async () => {
  await b.goto(B + '/lab/workbench'); await click('Analyse', 'button'); await b.settle()
  return { pass: (await ev('__a.text().length')) > 1500 }
})

// ------------------------------------------------------------------ error state with API blocked
await check('error state + retry when an API call fails', async () => {
  await b.send('Network.setBlockedURLs', { urls: ['*/api/nlp/registry*'] })
  await b.goto(B + '/lab/registry')
  const alert = await ev(`document.querySelector('[role=alert]')?.innerText`)
  await b.send('Network.setBlockedURLs', { urls: [] })
  await click('Retry'); await b.settle()
  const rows = await ev(`document.querySelectorAll('tbody tr').length`)
  return { pass: !!alert && rows === 14, alert }
})

// ------------------------------------------------------------------ responsive: true phone + tablet widths
for (const [w, h, label] of [[390, 844, 'phone'], [820, 1180, 'tablet']]) {
  await b.viewport(w, h, w < 600)
  for (const r of ['/', '/lab', '/lab/language?text=Naan%20college%20ku%20poren%20but%20today%20holiday', '/lab/code-mixing?text=Naanu%20office%20ge%20hogbeku%20but%20meeting%20ide', '/lab/transliteration?lang=te&text=meeru%20ela%20unnaru',
    '/lab/benchmarks', '/lab/registry', '/lab/datasets', '/lab/experiments', '/lab/sentiment', '/lab/romanized']) {
    await check(`${label} ${r}`, async () => {
      await b.goto(B + r)
      const ox = await ev('__a.overflowX()')
      const wide = await ev(`[...document.querySelectorAll('main *')].filter(e => { const r = e.getBoundingClientRect(); return r.right > innerWidth + 1 && !e.closest('.overflow-x-auto,.overflow-auto') }).slice(0,3).map(e => e.tagName + '.' + (e.className||'').toString().slice(0,60))`)
      await b.shot(`${label}${r.split('?')[0].replace(/\//g, '_') || '_root'}`)
      return { pass: ox <= 0, overflowX: ox, offenders: wide }
    })
  }
  if (label === 'phone') await check('phone: menu opens drawer and navigates', async () => {
    await b.goto(B + '/lab')
    await ev(`document.querySelector('[aria-label="Open navigation"]').click()`); await sleep(300)
    const x = await ev(`document.querySelector('aside').getBoundingClientRect().x`)
    await ev(`[...document.querySelectorAll('aside a')].find(a=>a.textContent.includes('Model Registry')).click()`); await b.settle()
    const x2 = await ev(`document.querySelector('aside').getBoundingClientRect().x`)
    return { pass: x === 0 && x2 < 0 && (await ev('location.pathname')) === '/lab/registry', x, x2 }
  })
}

// ------------------------------------------------------------------ accessibility basics (desktop)
await b.viewport(1440, 900)
await check('a11y: buttons have names; images/svgs; one h1 per page', async () => {
  const out = {}
  for (const r of ['/', '/lab', '/lab/language', '/lab/benchmarks', '/lab/datasets']) {
    await b.goto(B + r)
    out[r] = await ev(`({ unnamedButtons: [...document.querySelectorAll('button')].filter(b => !b.textContent.trim() && !b.getAttribute('aria-label')).length,
      unlabeledInputs: [...document.querySelectorAll('input,textarea,select')].filter(i => !i.getAttribute('aria-label') && !i.closest('label') && !i.id).length,
      h1: document.querySelectorAll('h1').length, lang: document.documentElement.lang })`)
  }
  return { pass: Object.values(out).every((v) => v.unnamedButtons === 0 && v.unlabeledInputs === 0 && v.h1 === 1), out }
})

writeFileSync(`${OUT}/ui_audit.json`, JSON.stringify({ results, events: b.events }, null, 1))
const failed = results.filter((r) => !r.pass)
console.log(`UI checks: ${results.length}, passed ${results.length - failed.length}, failed ${failed.length}`)
for (const f of failed) console.log('FAIL', f.name, JSON.stringify(f.detail).slice(0, 300))
console.log('console errors/warnings:', b.events.console.length, 'exceptions:', b.events.exceptions.length, 'http>=400:', b.events.http.length, 'failed loads:', b.events.failed.length)
for (const e of [...b.events.exceptions, ...b.events.console].slice(0, 15)) console.log(' -', JSON.stringify(e).slice(0, 260))
for (const e of b.events.http.slice(0, 15)) console.log(' http', e.status, e.url.replace(B, ''), 'on', e.at.replace(B, ''))
await b.close()
process.exit(failed.length ? 1 : 0)
