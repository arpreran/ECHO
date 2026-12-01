import { describe, expect, it } from 'vitest'
import { composeTransliteration } from './translit'

const res = {
  input: 'naanu, 2024 hogtini!',
  words: [
    { input: 'naanu', start: 0, end: 5, ambiguous: true, candidates: [{ text: 'ನಾನು', source: 'lexicon' as const }, { text: 'ನಾಣು', source: 'model' as const }] },
    { input: 'hogtini', start: 12, end: 19, ambiguous: false, candidates: [{ text: 'ಹೋಗ್ತಿನಿ', source: 'model' as const }] },
  ],
}

describe('composeTransliteration', () => {
  it('keeps punctuation, digits and spacing between words', () => {
    expect(composeTransliteration(res, {})).toBe('ನಾನು, 2024 ಹೋಗ್ತಿನಿ!')
  })
  it('uses the picked alternative', () => {
    expect(composeTransliteration(res, { 0: 1 })).toBe('ನಾಣು, 2024 ಹೋಗ್ತಿನಿ!')
  })
  it('falls back to the input word when there is no candidate', () => {
    expect(composeTransliteration({ input: 'abc', words: [{ input: 'abc', start: 0, end: 3, ambiguous: false, candidates: [] }] }, {})).toBe('abc')
  })
})
