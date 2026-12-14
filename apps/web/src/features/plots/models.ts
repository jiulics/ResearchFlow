export type Series = { id: number; label: string; group: string }
export type Style = {
  kind: keyof typeof kinds
  normalize: boolean
  smoothing: number
  grouped: boolean
  interval: keyof typeof intervals
  summary: 'last' | 'mean' | 'min' | 'max' | 'epoch'
  epoch: number | null
  title: string
  xlabel: string
  ylabel: string
  palette: string[]
  legend: 'top' | 'inside' | 'hide'
  grid: boolean
  markers: boolean
  width: number
  height: number
  font_family: 'auto' | 'sans' | 'serif'
  font_size: number
  line_width: number
  dpi: number
}
export type Plot = Style & { series: Series[]; metric: string }
export type Conditions = {
  dataset: string | null
  evaluation: string | null
  seed: number | null
  fold?: number | null
  link_seed?: number | null
  resampling_seed?: number | null
}
type PointContext = {
  epoch_range?: [number, number] | null
  reasons?: string[]
}
export type Member = { id: number; step: number | null }
export type StatisticMember = Member & Conditions & { included?: boolean }

export function rangeLabel(range: PointContext['epoch_range']) {
  if (!range) return '—'
  return range[0] === range[1] ? String(range[0]) : range[0] + ' – ' + range[1]
}
export type Observation = { epoch: number; raw: number | null; processed: number | null }
export type Version = {
  id: number
  name: string
  version: number
  created_at: string
  metric: string
  config: Plot
  sources: (Conditions &
    PointContext & {
      id: number
      name: string
      filename: string
      sha256: string
      first: number | null
      last: number | null
      n: number
    })[]
}
export const kinds = {
  line: '曲线图',
  scatter: '散点图',
  bar: '柱状图',
  box: '箱线图',
  heatmap: '热力图',
}
export const intervals = {
  sd: '样本标准差',
  sem: '均值标准误',
  ci95: '95% 均值置信区间',
  none: '仅均值',
}
export const supportsIntervals = (kind: Style['kind']) => ['line', 'bar', 'scatter'].includes(kind)
export const reduced = (kind: Style['kind']) => kind === 'bar' || kind === 'box'
export const number = (value: number | null) =>
  value === null ? '—' : String(Number(value.toPrecision(7)))
export function intervalText(bounds: [number, number] | null) {
  if (!bounds) return '—'
  const [low, high] = bounds.map(number)
  const narrowed = low === high && bounds[0] !== bounds[1]
  return '[' + (narrowed ? bounds : [low, high]).join(', ') + ']'
}
export type Preview = {
  fonts: string[]
  scale: {
    left: number
    right: number
    low: number
    high: number
    top?: number
    bottom?: number
    steps?: number[]
  }
  image: string
  statistics: (PointContext & {
    label: string
    members: StatisticMember[]
    n: number
    mean: number | null
    quartiles: (number | null)[] | null
    sd: number | null
    sem: number | null
    ci95: [number, number] | null
    half_width: number | null
    inference: string
    step: number | null
  })[]
  warnings: string[]
}
export const formats = ['svg', 'pdf', 'png', 'tiff', 'xlsx']
export const palettes = {
  classic: ['#2855eb', '#078779', '#c45117', '#754ac2', '#d14373', '#377b9f', '#7a6530', '#354758'],
  contrast: [
    '#0072b2',
    '#d55e00',
    '#009e73',
    '#cc79a7',
    '#e69f00',
    '#56b4e9',
    '#675699',
    '#222222',
  ],
  gray: ['#131313', '#757575', '#494949', '#a8a8a8', '#2a2a2a', '#848484', '#595959', '#969696'],
}
export function defaults(): Style {
  return {
    kind: 'line',
    normalize: false,
    smoothing: 1,
    grouped: false,
    interval: 'sd',
    summary: 'last',
    epoch: 0,
    title: '',
    xlabel: '',
    ylabel: '',
    palette: [...palettes.classic],
    legend: 'top',
    grid: true,
    markers: false,
    width: 7,
    height: 4.3,
    font_family: 'auto',
    font_size: 10,
    line_width: 1.8,
    dpi: 300,
  }
}
