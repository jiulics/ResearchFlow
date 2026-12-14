import type { Evidence } from '../knowledge/types'

type Observation = {
  name: string
  sha256: string
  metric: string
  epoch: number | null
  value: number | null
  column: number | null
  line: number | null
}
type Comparison = {
  left: number
  right: number
  delta: string | null
  notes: string[]
}
type Review = {
  references: number[]
  warnings: string[]
  figures: number
}
export type Analysis = {
  id: number
  project_id: number | null
  question: string
  answer: string
  evidence: (Evidence & { reading?: Observation })[]
  model: string
  details: {
    comparisons?: Comparison[]
    checks?: Review
    generated?: boolean
    metric?: string
  }
}
