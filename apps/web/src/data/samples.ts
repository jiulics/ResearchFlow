import augment from '../../../../examples/augment/results.csv?raw'
import baseline from '../../../../examples/baseline/results.csv?raw'
import type { Run } from '../types/experiment'

export const exampleSelection = { metric: 'metrics/mAP50-95(B)', epoch: 74 }

export const samples = [
  {
    name: 'Augment',
    csv: augment,
    hash: '343342fab0069f28e966612159da86a9383e77e46bd1ac82cbbc8dc756423caf',
  },
  {
    name: 'Baseline',
    csv: baseline,
    hash: '6d14f28c113c91336c421ac046c544f3da4fa6f6964ace540d5fb076d16bf4cb',
  },
]

export const isSample = (run: Run) =>
  samples.some((sample) => sample.hash === run.sha256.toLowerCase())

export function sampleData(sample: (typeof samples)[number]) {
  const form = new FormData()
  form.append('name', sample.name)
  form.append('dataset', 'Orchard-demo')
  form.append('seed', '42')
  form.append('evaluation', '验证集 · 目标检测 · 输入尺寸 640 × 640')
  form.append('file', new File([sample.csv], 'results.csv', { type: 'text/csv' }))
  return form
}

export function containsAllSamples(runs: Run[]) {
  return samples.every((sample) =>
    runs.some((run) => run.sha256 === sample.hash && run.name === sample.name),
  )
}
