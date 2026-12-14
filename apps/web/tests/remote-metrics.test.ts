import { expect, it } from 'vitest'
import { createHash } from 'node:crypto'
import { merge, type Chunk, type Curve } from '../src/features/remote/metrics/curve'
import type { Job } from '../src/features/remote/types'

const hash = (raw: Uint8Array) => createHash('sha256').update(raw).digest('hex')
const text = Buffer.from('epoch,损失,"精度"\r\n0,"0.5\n",\r\n2,0.31,0.67\r\n')
function chunk(raw: Buffer, completed: number, start = 0, done = false): Chunk {
  return {
    status: 'ok',
    job: { state: done ? 'succeeded' : 'running' } as Job,
    cursor: raw.length,
    size: raw.length,
    stamp: hash(raw),
    file_id: 'a',
    block: raw.subarray(start).toString('base64'),
    receipt: {
      length: completed,
      sha256: hash(raw.subarray(0, completed)),
      file_id: 'a',
      signature: 'receipt',
      observed_at: '2026-12-01T00:00:00Z',
    },
    reset_reason: start ? null : 'initial',
  }
}

it('retains pending split UTF-8 and quoted multiline cells through incremental checks', async () => {
  let curve: Curve | undefined
  const ends = [0, text.indexOf('0,"'), text.indexOf('2,0.3'), text.length]
  for (let n = 1; n <= text.length; n++) {
    const completed = ends.filter((v) => v <= n).at(-1)!
    curve = await merge(curve, chunk(text.subarray(0, n), completed, n - 1))
    expect(curve.receipt.length).toBe(completed)
  }
  expect(curve?.csv.rows).toEqual([
    { epoch: 0, line: 2, values: { 损失: 0.5, 精度: null } },
    { epoch: 2, line: 4, values: { 损失: 0.31, 精度: 0.67 } },
  ])
  const noUpdate = await merge(curve, chunk(text, text.length, text.length))
  expect(noUpdate.csv).toBe(curve?.csv)
  expect(await noUpdate.data.text()).toBe(text.toString())
})

it('never accepts a mismatched digest, byte count, or a broken append', async () => {
  const base = await merge(undefined, chunk(text, text.length))
  const frame = chunk(text, text.length, text.length)
  for (const changed of [
    { stamp: 'bad' },
    { cursor: 2 },
    { file_id: 'b' },
    { receipt: { ...frame.receipt, sha256: 'bad' } },
  ]) {
    await expect(merge(base, { ...frame, ...changed })).rejects.toThrow()
  }
  const duplicate = Buffer.concat([text, Buffer.from('0,1,2\n')])
  await expect(merge(base, chunk(duplicate, duplicate.length, text.length))).rejects.toThrow('重复')
  expect(base.csv.rows.length).toEqual(2)
  expect(await base.data.text()).toBe(text.toString())
})

it('resets a replacement completely and preserves bytes without a terminal newline', async () => {
  const base = await merge(undefined, chunk(text, text.length))
  const raw = Buffer.from('epoch,loss\n8,0.1')
  const frame = chunk(raw, raw.indexOf('8,'))
  const next = await merge(base, { ...frame, reset_reason: 'rewritten' })
  expect(next.csv.rows).toEqual([])
  const last = await merge(next, chunk(raw, raw.length, raw.length, true))
  expect(last.csv.rows[0].values.loss).toBe(0.1)
  expect(await last.data.text()).toBe(raw.toString())
  const extension = Buffer.concat([raw, Buffer.from('8\n')])
  const checked = await merge(last, chunk(extension, extension.length, raw.length, true))
  expect(checked.csv.rows[0].values.loss).toBe(0.18)
})
