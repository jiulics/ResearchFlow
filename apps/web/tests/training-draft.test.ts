import { describe, expect, it } from 'vitest'
import { formatRows, validNumber, type DraftRow } from '../src/features/remote/parameterLines'
import type { Parameter } from '../src/features/remote/trainingDraft'

const epochs: Parameter = {
  key: 'epochs',
  label: '训练轮数',
  value: 40,
  minimum: 1,
  maximum: 1000,
  step: 1,
}
const seed: Parameter = { ...epochs, key: 'seed', value: 0, minimum: 0 }
const lr: Parameter = {
  ...epochs,
  key: 'learning_rate',
  value: 0.001,
  minimum: 1e-7,
  maximum: 1,
  step: null,
}
const image: Parameter = {
  ...epochs,
  key: 'image_size',
  value: 640,
  minimum: 32,
  maximum: 4096,
  step: 32,
}
function choose(rule: Parameter, text = String(rule.value)): DraftRow {
  return { rule, selected: true, text }
}

describe('Training draft preview', () => {
  it('formats only fixed flags with numbers and preserves zero seeds', () => {
    const rows = [choose(epochs), choose(seed), choose(lr, '2e-4'), choose(image)]
    expect(formatRows('python', '', rows)).toEqual([
      '--epochs',
      '40',
      '--seed',
      '0',
      '--lr',
      '0.0002',
    ])
    expect(formatRows('yolo', '', rows)).toEqual(['epochs=40', 'seed=0', 'lr0=0.0002', 'imgsz=640'])
  })

  it('skips existing flags and aliases, unchecked rows and duplicate suggestions', () => {
    const rows = [choose(epochs), choose(seed), choose(seed), choose(lr)]
    expect(formatRows('python', '--epochs\n10\n--learning_rate=0.1', rows)).toEqual(['--seed', '0'])
    expect(formatRows('yolo', 'data=test.yaml\nlr0=0.2\nepochs=5', rows)).toEqual(['seed=0'])
    expect(formatRows('python', '', [{ ...choose(epochs), selected: false }])).toEqual([])
  })

  it('cannot apply nonnumeric, blank, out-of-range or unsuitable edited values', () => {
    for (const text of [
      '',
      '  ',
      'Infinity',
      '10.2',
      '50\n--other',
      '--epochs',
      '1e500',
      '1001',
      '0',
    ]) {
      expect(formatRows('python', '', [choose(lr), choose(epochs, text)])).toEqual([])
    }
    expect(validNumber(image, '640')).toBe(true)
    expect(validNumber(image, '641')).toBe(false)
    expect(validNumber(seed, '')).toBe(false)
    expect(validNumber(lr, '1e-8')).toBe(false)
    expect(validNumber(lr, '1e-7')).toBe(true)
  })
})
