import { exampleId } from './workspaceMode'

type ValidationMessage = { msg: string }

export class HttpError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export async function request(path: string, options?: RequestInit): Promise<Response> {
  const headers = new Headers(options?.headers)
  if (exampleId) headers.set('X-ResearchFlow-Example', exampleId)
  const response = await fetch('/api' + path, { ...options, headers, cache: 'no-store' }).catch(
    () => {
      throw new Error('无法连接本地服务，请检查服务是否已启动。')
    },
  )
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}))
    if (Array.isArray(detail))
      throw new HttpError(
        response.status,
        detail.map((item: ValidationMessage) => item.msg).join('。'),
      )
    throw new HttpError(
      response.status,
      typeof detail === 'string'
        ? detail
        : `本地服务返回错误（${response.status}），请刷新后重试。`,
    )
  }
  return response
}

export async function json<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await request(path, options)
  return response.json()
}

export function errorText(error: unknown) {
  return error instanceof Error ? error.message : '请求未完成，请重试。'
}
