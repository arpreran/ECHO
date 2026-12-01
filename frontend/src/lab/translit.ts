import type { TranslitResult } from '../lib/api'

/** Rebuild the output text: each word replaced by its chosen candidate, everything between words copied unchanged. */
export function composeTransliteration(res: Pick<TranslitResult, 'input' | 'words'>, pick: Record<number, number>): string {
  let out = ''
  let pos = 0
  res.words.forEach((w, i) => {
    out += res.input.slice(pos, w.start) + (w.candidates[pick[i] ?? 0]?.text ?? w.input)
    pos = w.end
  })
  return out + res.input.slice(pos)
}
