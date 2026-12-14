import type { Parameter, ParameterKey, Template } from './trainingDraft'

const python = {
  epochs: '--epochs',
  batch_size: '--batch-size',
  learning_rate: '--lr',
  weight_decay: '--weight-decay',
  seed: '--seed',
}
const yolo = {
  epochs: 'epochs',
  batch_size: 'batch',
  learning_rate: 'lr0',
  weight_decay: 'weight_decay',
  seed: 'seed',
  image_size: 'imgsz',
}
const options: Record<Template, Partial<Record<ParameterKey, string>>> = { python, yolo }
const aliases: Record<string, string> = { '--batch': '--batch-size', '--learning-rate': '--lr' }

export function argumentName(template: Template, key: ParameterKey) {
  return options[template][key]
}

export function existingArguments(template: Template, manual: string) {
  const names = manual.split(/\r?\n/).map((line) => {
    const name = line.trim().split(/[\s=]/, 1)[0]
    if (template === 'yolo') return name
    const normalized = name.replaceAll('_', '-')
    return aliases[normalized] ?? normalized
  })
  return new Set(names)
}

export function validNumber(rule: Parameter, value: string) {
  const pattern = rule.step === null ? /^(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/ : /^\d+$/
  const number = Number(value)
  if (!pattern.test(value) || !Number.isFinite(number)) return false
  if (number < rule.minimum || number > rule.maximum) return false
  return rule.step === null || (Number.isSafeInteger(number) && number % rule.step === 0)
}

export type DraftRow = { rule: Parameter; selected: boolean; text: string }

export function formatRows(template: Template, manual: string, rows: DraftRow[]) {
  const occupied = existingArguments(template, manual)
  const lines: string[] = []
  for (const row of rows) {
    const name = argumentName(template, row.rule.key)
    if (!name || !row.selected || occupied.has(name)) continue
    if (!validNumber(row.rule, row.text)) return []
    const value = String(Number(row.text))
    if (template === 'python') lines.push(name, value)
    else lines.push(name + '=' + value)
    occupied.add(name)
  }
  return lines
}
