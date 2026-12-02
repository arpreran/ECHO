import { ClipboardPaste, Eraser, Play } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Badge, Button, cx, Segmented } from '../components/ui'
import type { Explanation, ModelKind, SentimentLang, SentimentPrediction, TokenTag } from '../lib/api'

// One palette for languages everywhere (v1 fine classes share their base language's colour).
const BASE: Record<string, string> = {
  en: '#93a4ff', kn: '#2dd4bf', ta: '#f5b14c', ml: '#4ade80', te: '#fb923c', other_indic: '#e879f9',
  hi: '#f472b6', mr: '#c084fc', gu: '#a3e635', pa: '#f87171', bn: '#38bdf8', ur: '#e879f9', sd: '#facc15', si: '#60a5fa',
  univ: '#52525b', other: '#ef4444',
}
export const LANG_COLOR: Record<string, string> = { ...BASE, ...Object.fromEntries(Object.entries(BASE).map(([k, v]) => [`${k}_rom`, v])) }
export const LANG_LABEL: Record<string, string> = {
  en: 'English', kn: 'Kannada', kn_rom: 'Kannada (Rom.)', ta: 'Tamil', ta_rom: 'Tamil (Rom.)', ml: 'Malayalam', ml_rom: 'Malayalam (Rom.)',
  hi: 'Hindi', hi_rom: 'Hindi (Rom.)', te: 'Telugu', te_rom: 'Telugu (Rom.)', mr: 'Marathi', mr_rom: 'Marathi (Rom.)',
  gu: 'Gujarati', gu_rom: 'Gujarati (Rom.)', pa: 'Punjabi', pa_rom: 'Punjabi (Rom.)', bn: 'Bengali', bn_rom: 'Bengali (Rom.)',
  ur: 'Urdu', ur_rom: 'Urdu (Rom.)', sd: 'Sindhi', sd_rom: 'Sindhi (Rom.)', si: 'Sinhala', si_rom: 'Sinhala (Rom.)',
  other_indic: 'Other Indic', univ: 'Language-independent', other: 'Unsupported',
}
export const SENT_COLOR: Record<string, string> = { positive: '#3ecf8e', negative: '#f87171', neutral: '#93a4ff', mixed: '#f5b041' }

export const EXAMPLES: { text: string; note: string }[] = [
  { text: 'Yeno hengidiyaa', note: 'Informal Kannada, 2 words' },
  { text: 'nan office ge hogbeku today', note: 'Kannada–English code-mixed' },
  { text: 'meeru ela unnaru', note: 'Romanized Telugu' },
  { text: 'Neenga epdi irukeenga', note: 'Romanized Tamil' },
  { text: 'Padam kollam, pakshe climax mosham aayi', note: 'Romanized Malayalam' },
  { text: 'ಇವತ್ತು class ತುಂಬಾ boring ide.', note: 'Mixed script: Kannada + English' },
  { text: 'Trailer semma mass, waiting for the movie', note: 'Tamil–English' },
  { text: 'Movie thumba chennagide, must watch', note: 'Kannada–English review' },
  { text: 'tumi kemon acho', note: 'Romanized Bengali (other Indic)' },
  { text: 'How are you doing today?', note: 'English' },
  { text: 'nan', note: 'Single ambiguous word' },
  { text: '123 !!! 😀', note: 'No language evidence' },
]

/** Text editor with a toolbar: samples, paste, clear, character count; Ctrl/⌘+Enter runs. */
export function TextInput({ value, onChange, onSubmit, loading, submitLabel = 'Analyse', children, rows = 4, samples = EXAMPLES, placeholder }: {
  value: string; onChange: (v: string) => void; onSubmit: () => void; loading?: boolean; submitLabel?: string; children?: ReactNode
  rows?: number; samples?: { text: string; note: string }[]; placeholder?: string
}) {
  const paste = async () => { try { onChange(await navigator.clipboard.readText()) } catch { /* clipboard permission denied */ } }
  return (
    <div className="panel overflow-hidden rounded-lg focus-within:border-line-strong">
      <div className="flex flex-wrap items-center gap-1 border-b border-line px-2 py-1.5">
        <select aria-label="Load a sample text" value="" onChange={(e) => { const s = samples[Number(e.target.value)]; if (s) onChange(s.text) }}
          className="focus-ring h-7 max-w-[220px] rounded-md border border-line bg-ink-900 px-2 text-[12px] text-fog hover:border-line-strong">
          <option value="" disabled>Samples…</option>
          {samples.map((s, i) => <option key={s.text} value={i}>{s.note} — {s.text.length > 28 ? s.text.slice(0, 28) + '…' : s.text}</option>)}
        </select>
        <Button size="sm" variant="ghost" onClick={paste} icon={<ClipboardPaste className="size-3.5" />}>Paste</Button>
        <Button size="sm" variant="ghost" onClick={() => onChange('')} disabled={!value} icon={<Eraser className="size-3.5" />}>Clear</Button>
        <div className="flex-1" />
        {children}
      </div>
      <textarea value={value} onChange={(e) => onChange(e.target.value)} maxLength={2000} rows={rows} spellCheck={false}
        onKeyDown={(e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); if (value.trim()) onSubmit() } }}
        placeholder={placeholder ?? 'Type or paste Romanized, native-script or code-mixed text…'} aria-label="Input text"
        className="block w-full resize-y bg-transparent px-4 py-3 text-[15px] leading-relaxed text-snow outline-none placeholder:text-mist/60" />
      <div className="flex items-center justify-between gap-3 border-t border-line px-3 py-2">
        <span className="num text-[11px] text-mist">{value.length} / 2000 chars · <span className="kbd">Ctrl</span> <span className="kbd">↵</span> to run</span>
        <Button variant="primary" icon={<Play className="size-3.5" />} loading={loading} disabled={!value.trim()} onClick={onSubmit}>{submitLabel}</Button>
      </div>
    </div>
  )
}

export function ModelControls({ model, setModel, lang, setLang }: { model?: ModelKind; setModel?: (m: ModelKind) => void; lang: SentimentLang; setLang: (l: SentimentLang) => void }) {
  return (
    <>
      {setModel && model && <Segmented size="sm" value={model} onChange={setModel} options={[{ value: 'logreg', label: 'Logistic Regression' }, { value: 'linear_svm', label: 'Linear SVM' }]} />}
      <Segmented size="sm" value={lang} onChange={setLang} options={[{ value: 'auto', label: 'Auto' }, { value: 'kn', label: 'kn' }, { value: 'ta', label: 'ta' }, { value: 'ml', label: 'ml' }]} />
    </>
  )
}

export function TokenStrip({ tokens, showConf = true }: { tokens: TokenTag[]; showConf?: boolean }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {tokens.map((t, i) => {
        const c = LANG_COLOR[t.lang] ?? '#52525b'
        return (
          <div key={i} className={cx('rounded-md border px-2 py-1 text-center', t.uncertain && t.lang !== 'univ' ? 'border-dashed' : '')}
            style={{ borderColor: `${c}55`, background: `${c}12` }}
            title={t.probabilities ? Object.entries(t.probabilities).map(([k, v]) => `${k}: ${(v * 100).toFixed(1)}%`).join('\n') : t.script}>
            <div className="text-[14px] text-snow">{t.token}</div>
            <div className="text-[10px] font-medium" style={{ color: c }}>{LANG_LABEL[t.lang] ?? t.lang}</div>
            {showConf && t.confidence != null && t.lang !== 'univ' && <div className="num text-[10px] text-mist">{t.script === 'Latin' ? `${(t.confidence * 100).toFixed(0)}%` : 'script'}{t.uncertain ? ' · unc.' : ''}</div>}
          </div>
        )
      })}
    </div>
  )
}

export function LangLegend() {
  return (
    <div className="flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-mist">
      {['en', 'kn', 'ta', 'ml', 'te', 'hi', 'mr', 'gu', 'pa', 'bn', 'ur', 'sd', 'si', 'univ'].map((k) => <span key={k} className="inline-flex items-center gap-1.5"><span className="size-2 rounded-sm" style={{ background: LANG_COLOR[k] }} />{LANG_LABEL[k]}</span>)}
    </div>
  )
}

export function ProbBars({ probs, colorFor }: { probs: Record<string, number>; colorFor?: (k: string) => string }) {
  const entries = Object.entries(probs).sort((a, b) => b[1] - a[1])
  return (
    <div className="space-y-1.5">
      {entries.map(([k, v]) => (
        <div key={k} className="grid grid-cols-[120px_1fr_52px] items-center gap-3 text-[12px]">
          <span className="truncate capitalize text-fog">{LANG_LABEL[k] ?? k}</span>
          <div className="h-1.5 overflow-hidden rounded-full bg-white/[0.05]"><div className="h-full rounded-full transition-all" style={{ width: `${v * 100}%`, background: colorFor?.(k) ?? LANG_COLOR[k] ?? '#7c6cf6' }} /></div>
          <span className="num text-right text-mist">{(v * 100).toFixed(1)}%</span>
        </div>
      ))}
    </div>
  )
}

export function SentimentSummary({ p }: { p: SentimentPrediction }) {
  if (!p.supported) return <div className="rounded-xl border border-warn/30 bg-warn/5 p-4 text-sm text-fog">{p.message}</div>
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-[26px] font-semibold capitalize tracking-tight" style={{ color: SENT_COLOR[p.label!] }}>{p.label}</span>
        <Badge tone="violet">{p.model}</Badge>
        <Badge>{p.language_name} model · {p.feature_config}</Badge>
        {p.routing.source === 'lid' ? <Badge tone="cyan">routed by LID: {p.routing.lid?.primary_language_name}</Badge> : <Badge>language chosen manually</Badge>}
      </div>
      {p.probabilities ? (
        <div><div className="eyebrow mb-2">{p.confidence_type}</div><ProbBars probs={p.probabilities} colorFor={(k) => SENT_COLOR[k]} /></div>
      ) : (
        <div>
          <div className="eyebrow mb-2">{p.confidence_type} · margin {p.margin?.toFixed(3)}</div>
          <div className="grid grid-cols-3 gap-2">
            {Object.entries(p.decision_scores ?? {}).map(([k, v]) => (
              <div key={k} className="rounded-md border border-line px-3 py-2 text-center"><div className="text-[11px] capitalize text-mist">{k}</div><div className="font-mono text-sm tabular-nums" style={{ color: SENT_COLOR[k] }}>{v.toFixed(3)}</div></div>
            ))}
          </div>
        </div>
      )}
      <p className="text-xs text-mist">Held-out test macro-F1 of this model: <span className="text-fog">{p.test_macro_f1?.toFixed(3)}</span>. Predictions on very short or out-of-domain text (the data are YouTube movie comments) are less reliable.</p>
    </div>
  )
}

export function ExplanationView({ ex }: { ex: Explanation }) {
  const [view, setView] = useState<'tokens' | 'features'>('tokens')
  const max = Math.max(1e-6, ...ex.tokens.map((t) => Math.abs(t.contribution)))
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-mist">Contributions to the <span className="capitalize text-fog">{ex.target_class}</span> score ({ex.score.toFixed(3)} = tokens + other features {ex.non_token_contribution.toFixed(3)} + bias {ex.bias.toFixed(3)}).</p>
        <Segmented value={view} onChange={setView} options={[{ value: 'tokens', label: 'Tokens' }, { value: 'features', label: 'Top features' }]} />
      </div>
      {view === 'tokens' ? (
        <div className="flex flex-wrap gap-1.5">
          {ex.tokens.map((t, i) => {
            const a = Math.abs(t.contribution) / max
            const c = t.contribution >= 0 ? '52,211,153' : '251,113,133'
            return (
              <span key={i} className="rounded-lg px-2 py-1 text-[15px] text-white" style={{ background: `rgba(${c},${0.08 + a * 0.55})`, border: `1px solid rgba(${c},${0.2 + a * 0.5})` }}
                title={`${t.normalized} · ${LANG_LABEL[t.lang] ?? t.lang} · ${t.contribution >= 0 ? '+' : ''}${t.contribution.toFixed(4)}`}>{t.token}</span>
            )
          })}
        </div>
      ) : (
        <div className="space-y-1.5">
          {ex.top_features.map((f, i) => {
            const w = Math.abs(f.contribution) / Math.max(1e-6, Math.abs(ex.top_features[0].contribution))
            return (
              <div key={i} className="grid grid-cols-[1fr_2fr_70px] items-center gap-3 text-xs">
                <span className="truncate font-mono text-fog" title={f.feature}><span className="mr-1 text-mist">{f.block}</span>“{f.feature}”</span>
                <div className="h-2 rounded-full bg-white/5"><div className="h-full rounded-full" style={{ width: `${w * 100}%`, background: f.contribution >= 0 ? '#34d399' : '#fb7185' }} /></div>
                <span className="text-right font-mono tabular-nums text-mist">{f.contribution >= 0 ? '+' : ''}{f.contribution.toFixed(4)}</span>
              </div>
            )
          })}
        </div>
      )}
      <div className="flex gap-4 text-[11px] text-mist"><span className="inline-flex items-center gap-1"><span className="size-2 rounded bg-pos" />supports {ex.target_class}</span><span className="inline-flex items-center gap-1"><span className="size-2 rounded bg-neg" />opposes</span></div>
      <p className="text-[11px] text-mist">{ex.method}</p>
    </div>
  )
}

export function ConfusionMatrix({ labels, matrix }: { labels: string[]; matrix: number[][] }) {
  const max = Math.max(1, ...matrix.flat())
  return (
    <div className="overflow-x-auto">
      <table className="text-xs">
        <thead><tr><th className="p-1 text-left text-mist">true ↓ / pred →</th>{labels.map((l) => <th key={l} className="p-1 font-medium text-mist">{LANG_LABEL[l] ?? l}</th>)}</tr></thead>
        <tbody>
          {matrix.map((row, i) => (
            <tr key={i}><th className="p-1 pr-3 text-left font-medium text-fog">{LANG_LABEL[labels[i]] ?? labels[i]}</th>
              {row.map((v, j) => <td key={j} className="p-0.5"><div className="grid h-10 min-w-14 place-items-center rounded-md font-mono tabular-nums text-white" style={{ background: i === j ? `rgba(124,108,246,${0.1 + 0.6 * v / max})` : `rgba(251,113,133,${v ? 0.06 + 0.5 * v / max : 0.02})` }}>{v}</div></td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** Deep link support: /lab/...?text=... pre-fills the input and runs it once on load. */
export function useDeepLink(setText: (t: string) => void, run: (t: string) => void) {
  const [params] = useSearchParams()
  const done = useRef(false)
  useEffect(() => {
    const t = params.get('text')
    if (t && !done.current) { done.current = true; setText(t); run(t) }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
}
