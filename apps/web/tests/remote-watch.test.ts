import { describe, expect, it } from 'vitest'
import { metric, rss, status, tail, type Chunk } from '../src/features/remote/external/types'

const part: Chunk = {
  file_id: 'a'.repeat(64),
  stamp: 'b'.repeat(64),
  cursor: 2,
  log: '20',
  more: false,
  reset_reason: null,
}

describe('External training observations', () => {
  it('keeps a bounded readable tail and drops the prior file on rotation', () => {
    expect(tail('step ', part)).toBe('step 20')
    expect(tail('stale', { ...part, reset_reason: 'rotated' })).toBe('20')
    const prefix = '🔎' + 'a'.repeat(65533)
    const log = tail(prefix, part)
    expect(log.length).toBe(65535)
    expect(log).toBe('a'.repeat(65533) + '20')
  })

  it('distinguishes unavailable measurements, zero and multiple active CPU cores', () => {
    const sample = { state: 'observed' as const, sampled_at: '2026-01-01T00:00:00Z' }
    expect(metric(null, '%')).toBe('—')
    expect(metric(0, '%')).toBe('0%')
    expect(metric(242, '%')).toBe('242%')
    expect(rss(sample)).toBe('—')
    expect(rss({ ...sample, rss: 0 })).toBe('0.0 MiB')
    expect(status({ ...sample, process_state: 'T' })).toContain('暂停')
  })

  it('does not infer a successful training result from a missing PID', () => {
    const sampled_at = '2026-01-01T00:00:00Z'
    expect(status({ sampled_at, state: 'absent' })).toContain('不可见')
    expect(status({ sampled_at, state: 'ended' })).toContain('退出结果未知')
    expect(status({ sampled_at, state: 'changed' })).toContain('身份已变')
  })
})
