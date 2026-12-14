import { json, request } from '../../api/http'

export type Template = 'python' | 'yolo'
export type ParameterKey =
  'epochs' | 'batch_size' | 'learning_rate' | 'weight_decay' | 'seed' | 'image_size'
export type Parameter = {
  key: ParameterKey
  label: string
  minimum: number
  maximum: number
  step: number | null
  value: number
}
export type Destination = { model: string; url: string; etag: string }
type Result = { template: Template; parameters: Parameter[] }

const path = '/servers/training-draft'

export async function previewDestination(): Promise<Destination> {
  const response = await request(path)
  return { ...(await response.json()), etag: response.headers.get('ETag') ?? '' }
}

export function suggest(template: Template, goal: string, etag: string) {
  return json<Result>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'If-Match': etag },
    body: JSON.stringify({ template, goal }),
  })
}
