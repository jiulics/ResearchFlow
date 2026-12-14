import { describe, it, expect } from 'vitest'
import { defaults, intervalText } from '../src/features/plots/models'
import { appearance } from '../src/features/plots/publication'

describe('Named publication presets', () => {
  it('selects visual settings without smuggling in labels, sources or analysis options', () => {
    const source = {
      ...defaults(),
      title: 'Source title',
      xlabel: 'Time',
      metric: 'AP',
      grouped: true,
      smoothing: 9,
      normalize: true,
      series: [{ id: 42 }],
    }
    expect(Object.keys(appearance(source)).sort()).toEqual([
      'dpi',
      'font_family',
      'font_size',
      'grid',
      'height',
      'legend',
      'line_width',
      'markers',
      'palette',
      'width',
    ])
    const target = { ...defaults(), title: 'Other', smoothing: 3, interval: 'sem' }
    Object.assign(target, appearance(source))
    expect(target).toMatchObject({
      title: 'Other',
      smoothing: 3,
      interval: 'sem',
      xlabel: '',
      normalize: false,
      grouped: false,
    })
  })

  it('keeps colors independent of later edits and preserves the chosen typography', () => {
    const source = defaults()
    source.font_family = 'serif'
    const preset = appearance(source)
    source.palette[0] = '#123456'
    source.font_family = 'sans'
    const applied = appearance(preset)
    applied.palette[1] = '#abcdef'
    expect(preset.palette).toEqual(defaults().palette)
    expect(applied.font_family).toBe('serif')
  })
})

describe('Interval labels', () => {
  it('preserves narrow nonzero intervals instead of rounding them to a single point', () => {
    const limits: [number, number] = [0.8999999982937948, 0.900000023706205]
    expect(intervalText(limits)).toBe('[0.8999999982937948, 0.900000023706205]')
    expect(intervalText([0.9, 0.9])).toBe('[0.9, 0.9]')
    expect(intervalText([0, 0.123456789])).toBe('[0, 0.1234568]')
    expect(intervalText(null)).toBe('—')
  })
})
