export type Run = {
  id: number
  name: string
  filename: string
  sha256: string
  dataset: string | null
  seed: number | null
  evaluation: string | null
  created_at: string
  row_count: number
  metrics: string[]
}

export type Row = { epoch: number; line: number; values: Record<string, number | null> }
export type Detail = Run & { rows: Row[] }
export type TimeUnit = 's' | 'ms' | 'min' | 'h'
export type Budget = { seconds: number; units: TimeUnit[] }
export type Source = {
  filename: string
  sha256: string
  epoch: number
  line: number | null
  column: number | null
  metric: string
  value: number | null
  raw_header: string
  raw_row: string
  raw_value: string
}
