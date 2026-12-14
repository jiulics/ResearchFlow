import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { differences } from '../src/features/reader/scientificTerms'
import { issues } from '../src/features/reader/parallel'

const corpus = new URL('../../../tests/fixtures/scientific-literals.json', import.meta.url)
const samples = JSON.parse(readFileSync(corpus, 'utf8')) as { text: string; literals: string[] }[]

describe('Scientific expressions shared with paragraph translation', () => {
  it.each(samples)('reads $text', ({ text, literals }) => {
    const values = differences(text, '').flatMap((term) => Array(term.count).fill(term.value))
    expect(values.sort()).toEqual([...literals].sort())
    expect(differences(text, [...literals].reverse().join('；'))).toEqual([])
  })
})

describe('Research expression review', () => {
  it('reports only net differences, retaining source typography on each side', () => {
    expect(differences('12.5 ms, 12.5ms, 12.5 ms; CNN', '12.5ms，CNN，GPU，GPU')).toEqual([
      { kind: '数值', value: '12.5 ms', count: 2, side: 'missing' },
      { kind: '缩写', value: 'GPU', count: 2, side: 'added' },
    ])
    expect(differences('4.8 GHz', '4.8GHz 和 4.8 GHz，99.9％')).toEqual([
      { kind: '数值', value: '4.8GHz', count: 1, side: 'added' },
      { kind: '数值', value: '99.9％', count: 1, side: 'added' },
    ])
  })

  it.each([
    ['25 °C and 93.5 ± 0.4%', '９３．５±０．４％，25℃。'],
    ['Fig.2(a) [1, 3–5] (12b)', '（12b）【3-5；1】，图 2（a）'],
    ['2 × 10⁻³ kg/m³ and 0.25 µm', '0.25μm 与 2e−3kg/m^3'],
    ['+2.1e−5 or 10⁻⁴ s', '+2.1E-5或10^{-4}s'],
    ['CO₂ H₂O R² α₁', 'CO_2 H_2O R^{2} α_1'],
    ['20%–30% and 5 m/s²', '5 m / s^2，20％ - 30 %'],
    ['mAP@0.5:0.95, F1, ResNet-50, YOLOv8', 'YOLOv8 的 F1，ResNet-50、mAP@0.5:0.95'],
    [
      '1,024 bytes in 32 runs, 17 models and 16 inputs',
      '共 1024 字节，32 次运行、17 个模型及 16 个输入',
    ],
    [String.raw`\[ E=mc^{2} \] (3)`, '$E = mc²$（3）'],
    [
      String.raw`\begin{align*}x=2\\y=3\end{align*}`,
      String.raw`\begin{align*}
x = 2 \\ y = 3
\end{align*}`,
    ],
  ])('ignores punctuation and layout changes in %s', (source, target) => {
    expect(differences(source, target)).toEqual([])
  })

  it.each([
    ['Use 2 as a baseline and 5 models for 3 trials', '2 作为基线，使用 5 个模型进行 3 次实验'],
    ['1.2 × 10⁻³ ms', '1.2 E − 3 ms'],
    ['R², CO₂, μ₂', 'R ^ 2、CO _ 2、μ _2'],
    ['α₁ μ₂ Δ₁', 'α_1 μ_2 Δ_1'],
    ['A GPU-powered CNN-based monitor with IoU', 'GPU驱动，CNN的IoU'],
    ['GPU-Powered CNN-Based Classifiers', 'GPU驱动的CNN分类器'],
    ['mAP @ 0.5 : 0.95; mAP50 – 95', 'mAP50-95、mAP@0.5:0.95'],
    ['R-CNN, ViT-B/16 and 2D/3D', '2D/3D、ViT-B/16 及 R-CNN'],
    ['+1.2 × 10⁻³ m/s²', '+1.2e-3m/s^2'],
  ])('keeps scientific symbols distinct from nearby words in %s', (original, target) => {
    expect(differences(original, target)).toEqual([])
  })

  it('compares nested math as one expression', () => {
    const formula = String.raw`\begin{equation}\begin{aligned}x&=1\\y&=2\end{aligned}\end{equation}`
    expect(differences(formula, '')).toEqual([
      { kind: '公式', value: formula, count: 1, side: 'missing' },
    ])
  })

  it('describes the missing count when copies still exist in a translation', () => {
    expect(issues('12.5 ms 12.5ms 12.5 ms', '12.5ms')).toEqual(['数字不一致。译文缺少 12.5 ms × 2'])
  })

  it('compares a whole equation without counting its contents again', () => {
    expect(differences('$F_1=2pr/(p+r)$ (4) [2]', '（4）［2］')).toEqual([
      { kind: '公式', value: '$F_1=2pr/(p+r)$', count: 1, side: 'missing' },
    ])
  })

  it.each([
    ['1.5 × 10⁻³', '1.5 × 10⁻⁴'],
    ['10 ms', '10 s'],
    ['7.3%', '7.3'],
    ['[1, 2–3]', '[1, 2–4]'],
    ['H₂O', 'H₂O₂'],
    ['mAP50-95', 'mAP50-90'],
    ['YOLOv8', 'YOLOv9'],
    ['CNN', 'RNN'],
    ['−4.2e−3', '4.2e−3'],
  ])('retains meaningful changes from %s to %s', (before, after) => {
    expect(differences(before, after)).toEqual([
      expect.objectContaining({ value: before, count: 1, side: 'missing' }),
      expect.objectContaining({ value: after, count: 1, side: 'added' }),
    ])
  })

  it('keeps the existing review messages and unmatched-marker warning', () => {
    const notes = issues('93.5% [12] $E=mc^2$ (3)', '92% [21] (3) ⟦1⟧')
    for (const text of ['数字不一致', '引用不一致', '公式或编号不一致', '存在未替换的标记'])
      expect(notes.join()).toContain(text)
    expect(differences('', '⟦1⟧')).toEqual([
      { kind: '标记', value: '⟦1⟧', count: 1, side: 'added' },
    ])
    expect(issues('93.5% [12].', '准确率为 93.5％ ［12］。')).toEqual([])
  })

  it('does not merge quantities and units across paragraph boundaries', () => {
    expect(differences('Epoch 3\n\nA new approach', '第 3 轮\n\n新方法')).toEqual([])
  })

  it('counts repeated phrases and keeps numbers after malformed math openers', () => {
    const raw = '\\[ '.repeat(1200) + 'Sample 7; '.repeat(1000)
    expect(differences(raw, '')).toEqual([
      { kind: '数值', value: '7', count: 1000, side: 'missing' },
    ])
  })
})
