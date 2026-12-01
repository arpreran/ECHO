import app from '../App.tsx?raw'
import { describe, expect, it } from 'vitest'
import { findNav, GROUPS, NAV } from './nav'


describe('navigation', () => {
  it('every sidebar entry has a route in App.tsx', () => {
    for (const n of NAV) {
      const sub = n.to.replace(/^\/lab\/?/, '')
      if (sub === '') expect(app).toContain('<Route index element=')
      else expect(app).toContain(`path="${sub}"`)
    }
  })
  it('groups are the four product areas and every entry belongs to one', () => {
    expect(GROUPS).toEqual(['Overview', 'Language Intelligence', 'Text Analysis', 'Research'])
    for (const n of NAV) expect(GROUPS).toContain(n.group)
  })
  it('has no Companion entry and no unimplemented module', () => {
    const labels = NAV.map((n) => n.label.toLowerCase()).join(' ')
    for (const banned of ['companion', 'chat', 'voice', 'emotion', 'named entity', 'pos tagging']) expect(labels).not.toContain(banned)
  })
  it('resolves breadcrumbs by the most specific route', () => {
    expect(findNav('/lab')?.label).toBe('Research Dashboard')
    expect(findNav('/lab/registry/lid-v2.0')?.label).toBe('Model Registry')
    expect(findNav('/lab/language')?.group).toBe('Language Intelligence')
  })
})
