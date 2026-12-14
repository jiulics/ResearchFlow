import type { Run } from '../types/experiment'

export function comparisonWarning(runs: Run[]) {
  if (runs.length < 2) return ''
  const warnings: string[] = []
  for (const [key, title] of [
    ['dataset', '数据集'],
    ['evaluation', '评估设置'],
  ] as const) {
    const [a, b] = runs.map((run) => run[key])
    if (!a || !b) warnings.push(title + '未填全')
    else if (a !== b) warnings.push(title + '不一致')
  }
  if (runs[0].sha256 === runs[1].sha256) warnings.push('文件内容相同')
  return warnings.join('、')
}

export function displayValue(value: number | null | undefined) {
  if (value === undefined) return '未记录'
  if (value === null) return '缺失'
  return Number(value.toFixed(4)) === value ? value.toFixed(4) : String(value)
}
