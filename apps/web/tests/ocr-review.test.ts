import { describe, expect, it } from 'vitest'
import { editorText, findOcrIssues } from '../src/features/reader/text/ocrReview'

function selections(raw: string) {
  const text = editorText(raw)
  return findOcrIssues(text).map(({ kind, start, end }) => [kind, text.slice(start, end)])
}

describe('Reviewing numerical OCR in a page draft', () => {
  it.each([
    ['识别率 93 . 5%，测量 4. 8GHz。', [' . ', '. ']],
    ['0 .25 μm，８　． ３％，6\u2009.\u202f2 ms', [' .', '　． ', '\u2009.\u202f']],
  ] as const)('selects the decimal and adjacent spaces only in %s', (sample, spans) => {
    expect(selections(sample)).toEqual(spans.map((text) => ['decimal', text]))
  })

  it.each([
    ['1.2 x 10⁻³', 'x'],
    ['2 X 10 ^ −4', 'X'],
    ['−5.1x10^{-3} kg', 'x'],
    ['８．６ｘ１０⁵', 'ｘ'],
    ['12.3\u00a0X\u00a010^+8', 'X'],
  ])('selects only the possible multiplication sign in %s', (sample, operator) => {
    expect(selections(sample)).toEqual([['power', operator]])
  })

  it.each([
    ['精度 1O2.5 分', 'O'],
    ['噪声 2.0l5dB', 'l'],
    ['42I8 次', 'I'],
    ['增益 O.76', 'O'],
    ['正确率 1.O%', 'O'],
    ['体积 １０Ｏ２ m³', 'Ｏ'],
    ['长度 3OO.9 mm', 'OO'],
  ])('uses numeric context for %s', (sample, letters) => {
    expect(selections(sample)).toEqual([['letter', letters]])
  })

  it.each([
    '640 x 480，输入 224X224，表格尺寸 5 x 10 cm',
    '变量 x 10⁻³，a x b，令 x = 10³，1.2 × 10⁻³、1.2e-3',
    'CO₂、H2O、Fe2O3、O2、IoU、mAP50-95、F1',
    '型号 YOLOv8、ResNet-1O1、A1O2、X1l5、B-52、ISO-1O0',
    '1 l、10l、1.5l/min、5 mL、2 mol、0.25 µm',
    '1.2 V，１２．３４％，1,200 epochs at 4.8 GHz',
    '1.\n2，12\n. 4，5 x\n10⁻³',
    '第 1 页第一页。第 2 页：I、O、l。',
  ])('leaves ordinary expressions alone in %s', (sample) => {
    expect(selections(sample)).toEqual([])
  })

  it('keeps signs in reading order and uses the textarea UTF-16 offsets after CRLF', () => {
    const raw = '🧪\r\n第 1 组 1O . 7 x 10⁻³\r第二组 1O . 7 x 10⁻³'
    const text = editorText(raw)
    expect(text).toBe(raw.replace(/\r\n?/g, '\n'))
    const issues = findOcrIssues(text)
    expect(issues.map((issue) => issue.kind)).toEqual([
      'letter',
      'decimal',
      'power',
      'letter',
      'decimal',
      'power',
    ])
    expect(issues[4].start).toBe(text.lastIndexOf(' . '))
    expect(issues[5].start).toBe(text.lastIndexOf('x'))
  })

  it('handles a dense page without losing the last correction', () => {
    const text = '93 . 5% 1O2; '.repeat(14000)
    const issues = findOcrIssues(text)
    expect(issues).toHaveLength(28000)
    expect(issues.at(-1)?.start).toBe(text.lastIndexOf('O'))
    expect(findOcrIssues('1'.repeat(200000))).toEqual([])
  })
})
