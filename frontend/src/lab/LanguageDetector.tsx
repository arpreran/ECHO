import { useState } from 'react'
import { Badge, ErrorState, Panel, Toggle } from '../components/ui'
import { api, api2, type LIDResult, type LIDv2Result } from '../lib/api'
import { PageHeader } from './LabLayout'
import { LANG_LABEL, TextInput } from './shared'
import { KV, Limitations, Note, OffsetTable, STATUS_TONE, V2_COLOR, V2_LABEL, V2Legend, V2ProbBars, V2TokenStrip } from './v2'

const SCRIPT_COLOR: Record<string, string> = { Latin: '#a5b4fc', Kannada: '#22d3ee', Tamil: '#fbbf24', Malayalam: '#34d399', Devanagari: '#f472b6', Telugu: '#fb923c', Gujarati: '#a3e635', Gurmukhi: '#f87171', Bengali: '#2dd4bf', Arabic: '#e879f9', Sinhala: '#60a5fa' }

export function LanguageDetector() {
  const [text, setText] = useState('Yeno hengidiyaa')
  const [res, setRes] = useState<LIDv2Result | null>(null)
  const [v1, setV1] = useState<LIDResult | null>(null)
  const [compare, setCompare] = useState(true)
  const [err, setErr] = useState<unknown>(null)
  const [loading, setLoading] = useState(false)
  const run = async () => {
    setLoading(true); setErr(null)
    try {
      const [a, b] = await Promise.all([api2.lid(text), compare ? api.nlp.lid(text) : Promise.resolve(null)])
      setRes(a); setV1(b)
    } catch (e) { setErr(e) } finally { setLoading(false) }
  }
  const shown = res ? (res.label === 'uncertain' ? res.forced_label : res.label) : null
  return (
    <div>
      <PageHeader eyebrow="Module 1 · LID v2.0" title="Language Detector">
        Five primary languages (English, Kannada, Tamil, Malayalam, Telugu) plus Other Indic, in native script, Latin letters or both.
        Native scripts are decided by a Unicode rule. Latin text goes to a TF-IDF n-gram classifier chosen from a 15-configuration benchmark on
        validation data (exact configuration in the Model Registry), whose scores are converted into calibrated probabilities. When the probability is below the validation-chosen
        threshold, the detector answers <em>Uncertain</em> instead of forcing a language; inputs of three words or fewer use a stricter threshold.
      </PageHeader>
      <TextInput value={text} onChange={setText} onSubmit={run} loading={loading} submitLabel="Identify">
        <Toggle checked={compare} onChange={setCompare} label="Compare with v1.1" />
      </TextInput>
      {err != null && <div className="mt-6"><ErrorState error={err} onRetry={run} /></div>}
      {res && (
        <>
          <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_1.2fr]">
            <Panel title="Sentence-level decision" eyebrow={res.model_version}>
              <div className="flex flex-wrap items-baseline gap-3">
                <span className="h-display text-2xl font-semibold" style={{ color: V2_COLOR[res.label] ?? '#fff' }}>{res.label_name}</span>
                {res.probability != null && <span className="font-mono text-sm text-fog">{(res.probability * 100).toFixed(1)}%</span>}
              </div>
              {res.label === 'uncertain' && res.forced_label && (
                <p className="mt-1 text-sm text-fog">Best guess: <span style={{ color: V2_COLOR[res.forced_label] }}>{V2_LABEL[res.forced_label]}</span> (below threshold {res.threshold?.toFixed(2)})</p>
              )}
              <div className="mt-3 flex flex-wrap gap-2">
                <Badge tone={STATUS_TONE[res.status]}>{res.status.replace('_', ' ')}</Badge>
                <Badge>decided by: {res.decision_source}</Badge>
                <Badge>{res.text_type.replace('_', ' ')}</Badge>
                {res.short_input && <Badge tone="warn">short input ({res.n_word_tokens} word{res.n_word_tokens === 1 ? '' : 's'})</Badge>}
              </div>
              <div className="mt-4"><KV rows={[
                ['Confidence type', res.probability_type],
                ['Threshold', res.threshold != null ? res.threshold.toFixed(3) : '—'],
                ['Alternatives', res.alternatives.length ? res.alternatives.map((a) => `${V2_LABEL[a.label]} ${(a.probability * 100).toFixed(1)}%`).join(' · ') : '—'],
              ]} /></div>
              {res.probabilities ? (
                <div className="mt-5"><div className="eyebrow mb-2">Calibrated probabilities (Latin-script words)</div><V2ProbBars probs={res.probabilities} highlight={shown} /></div>
              ) : <Note>No probability is shown: {res.decision_source === 'unicode-script' || res.decision_source.startsWith('unicode') ? 'the script decided the language by rule.' : 'there was nothing a model could use.'}</Note>}
              {res.notes.length > 0 && <ul className="mt-4 list-disc space-y-1 pl-5 text-xs text-fog">{res.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
            </Panel>
            <Panel title="Script profile" eyebrow={`${res.script_profile.letter_count} letters`}>
              <div className="flex h-4 overflow-hidden rounded-full bg-white/5">
                {Object.entries(res.script_profile.distribution).map(([s, v]) => <div key={s} style={{ width: `${v * 100}%`, background: SCRIPT_COLOR[s] ?? '#64748b' }} title={`${s} ${(v * 100).toFixed(1)}%`} />)}
              </div>
              <div className="mt-3 flex flex-wrap gap-3 text-xs text-fog">
                {Object.entries(res.script_profile.distribution).map(([s, v]) => <span key={s} className="inline-flex items-center gap-1.5"><span className="size-2 rounded-full" style={{ background: SCRIPT_COLOR[s] }} />{s} {(v * 100).toFixed(1)}%</span>)}
              </div>
              <div className="eyebrow mb-2 mt-6">Word-level tags</div>
              <V2TokenStrip tokens={res.tokens} />
              <div className="mt-3"><V2Legend /></div>
              <Note>{res.token_tagger?.note ?? 'Word labels combine the word model with the sentence context (heuristic, not calibrated).'} Hover a word for the word model alone.</Note>
            </Panel>
          </div>
          {res.explanation && (
            <Panel className="mt-6" title="Why this language?" eyebrow={res.explanation.score_type}>
              <div className="grid gap-x-6 gap-y-1.5 sm:grid-cols-2">
                {res.explanation.features.map((f) => (
                  <div key={f.feature} className="grid grid-cols-[1fr_70px] items-center gap-2 text-xs">
                    <code className="truncate text-fog">{f.feature.replace(/ /g, '␣')}</code>
                    <span className={`text-right tabular-nums ${f.contribution >= 0 ? 'text-pos' : 'text-neg'}`}>{f.contribution >= 0 ? '+' : ''}{f.contribution.toFixed(3)}</span>
                  </div>
                ))}
              </div>
              <Note>{res.explanation.method} Target class: {V2_LABEL[res.explanation.target_class]}.</Note>
            </Panel>
          )}
          <Panel className="mt-6" title="Token table" eyebrow="character offsets [start, end)"><OffsetTable tokens={res.tokens} /></Panel>
          {v1 && (
            <Panel className="mt-6" title="v1.1 on the same input" eyebrow="previous deployed model (13 classes)">
              <div className="flex flex-wrap items-baseline gap-3 text-sm">
                <span className="text-white">{v1.primary_language_name}</span>
                {v1.confidence != null && <span className="font-mono text-fog">{(v1.confidence * 100).toFixed(1)}%</span>}
                {v1.uncertain && <Badge tone="warn">uncertain</Badge>}
                <span className="text-xs text-mist">tokens: {v1.tokens.map((t) => `${t.token}/${LANG_LABEL[t.lang] ?? t.lang}`).join('  ')}</span>
              </div>
              <Note>v1.1 has no validation-tuned abstention and reports uncalibrated softmax probabilities. See Model Benchmarking for the measured differences.</Note>
            </Panel>
          )}
          <Limitations items={[
            'Telugu was trained and tested on formal (Wikipedia-style) romanizations only; informal Telugu chat is not covered by any data in ECHO.',
            'Accuracy on 1–3-word inputs is much lower than on sentences; the detector abstains more often there by design.',
            'Arabic script is labelled Other Indic (Urdu/Sindhi) and flagged uncertain: Arabic and Persian are not distinguished.',
          ]} />
        </>
      )}
    </div>
  )
}
