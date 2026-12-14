import { test, expect } from '@playwright/test'
import { createHash } from 'node:crypto'

const path = 'runs/detect/trial-a/results.csv'
const stamp = 'd'.repeat(64)

function sample(job) {
  const csv = Buffer.from('epoch,loss\n1,0.6\n')
  const sha256 = createHash('sha256').update(csv).digest('hex')
  const receipt = {
    file_id: stamp,
    sha256,
    length: csv.length,
    observed_at: '2026-10-01T10:03:00Z',
    signature: stamp,
  }
  return {
    status: 'ok',
    reset_reason: 'initial',
    job,
    receipt,
    file_id: stamp,
    stamp: sha256,
    size: csv.length,
    cursor: csv.length,
    block: csv.toString('base64'),
  }
}

async function open(page, offlineAt = 2) {
  const jobs = ['alpha', 'beta'].map((id) => ({
    id,
    name: id,
    state: 'running',
    files: {},
    events: [],
    argv: [],
  }))
  const calls = []
  const profiles = [1, 2].map((id) => ({
    id,
    name: 'Server ' + id,
    username: 'demo',
    host: 'example.invalid',
    port: 22,
  }))
  await page.route('**/api/servers**', (route) => {
    const request = route.request()
    const url = new URL(request.url()).pathname
    const reply = (json) => route.fulfill({ json })
    if (url === '/api/servers') return reply(profiles)
    if (url.endsWith('/jobs')) return reply(jobs)
    if (url.endsWith('/samples') || url.endsWith('/watches')) return reply([])
    const [, server, , id, action] = url.split('/').slice(2)
    const data = request.postDataJSON()
    calls.push([server, id, action, data])
    const job = jobs.find((j) => j.id === id)
    if (action === 'metrics') {
      if (data.path === path) return reply(sample(job))
      return reply({ job, status: 'missing' })
    }
    if (action !== 'follow') throw new Error('Unexpected action ' + url)
    if (calls.length === offlineAt)
      return route.fulfill({ status: 502, json: { detail: '合成断线' } })
    const log = server + id[0] + '-log\n'
    return reply({ job, log, cursor: data.cursor + log.length, stamp, more: false, reset: false })
  })
  await page.goto('/#/servers', { waitUntil: 'domcontentloaded' })
  return calls
}

test('切换任务和服务器按各自断点续读，重开曲线只恢复已核对路径，不自动连接', async ({ page }) => {
  const calls = await open(page)
  const first = page.locator('#job-alpha')
  const second = page.locator('#job-beta')
  const output = page.getByLabel('训练日志', { exact: true })
  const server = page.getByLabel('当前服务器')
  const read = (row) => row.getByText('读取日志').click()
  const chart = page.getByRole('dialog', { name: '远程训练曲线' })
  const field = chart.getByLabel('指标 CSV 相对路径')
  const show = (row) => row.getByText('查看指标曲线').click()
  const close = () => chart.getByLabel('关闭训练曲线').click()

  await read(first)
  await expect(output).toHaveText('1a-log')
  await read(first)
  await expect(first).toContainText('上次读取未完成')
  await read(second)
  await expect(output).toHaveText('1b-log')
  await read(first)
  await expect(output).toHaveText('1a-log\n1a-log')
  await show(first)
  await field.fill(path)
  await chart.getByText('读取并跟踪').click()
  await expect(chart.locator('#live-count')).toHaveText('1')
  await field.fill('missing.csv')
  await chart.getByText('读取并跟踪').click()
  await expect(chart.getByRole('alert')).toContainText('尚未找到')
  await close()
  await show(second)
  await expect(field).toHaveValue('results.csv')
  await close()
  await server.selectOption('2')
  await show(first)
  await expect(field).toHaveValue('results.csv')
  await close()
  await read(first)
  await expect(output).toHaveText('2a-log')
  await page.goto('/#/overview')
  await expect(first).toHaveCount(0)
  await page.goBack()
  await expect(server).toHaveValue('1')
  await show(first)
  await expect(field).toHaveValue(path)
  await close()
  await read(first)
  await expect(output).toHaveText('1a-log\n1a-log\n1a-log')
  const zero = { cursor: 0, stamp: '' }
  expect(calls).toEqual([
    ['1', 'alpha', 'follow', zero],
    ['1', 'alpha', 'follow', { cursor: 7, stamp }],
    ['1', 'beta', 'follow', zero],
    ['1', 'alpha', 'follow', { cursor: 7, stamp }],
    ['1', 'alpha', 'metrics', { path }],
    ['1', 'alpha', 'metrics', { path: 'missing.csv' }],
    ['2', 'alpha', 'follow', zero],
    ['1', 'alpha', 'follow', { cursor: 14, stamp }],
  ])
  const stored = await page.evaluate(() => JSON.stringify([localStorage, sessionStorage]))
  expect(stored).not.toMatch(/1a-log|trial-a|d{64}/)
  await page.reload()
  await read(first)
  await expect(output).toHaveText('1a-log')
  expect(calls.at(-1)).toEqual(['1', 'alpha', 'follow', zero])
})

test('离开服务器页后迟到的旧日志不会覆盖新页面的断点', async ({ page }) => {
  const calls = await open(page, 0)
  const endpoint = '**/api/servers/1/jobs/alpha/follow'
  const read = () => page.locator('#job-alpha').getByText('读取日志').click()
  let resume
  const wait = new Promise((resolve) => {
    resume = resolve
  })
  await page.route(
    endpoint,
    async (route) => {
      await wait
      const job = { id: 'alpha', name: 'alpha', state: 'running', files: {}, events: [], argv: [] }
      await route.fulfill({
        json: { job, log: 'old', cursor: 3, stamp, more: false, reset: false },
      })
    },
    { times: 1 },
  )
  const first = page.waitForRequest(endpoint)
  await read()
  await first
  await page.goto('/#/overview')
  await expect(page.locator('#job-alpha')).toHaveCount(0)
  await page.goBack()
  await read()
  const output = page.getByLabel('训练日志', { exact: true })
  await expect(output).toHaveText('1a-log')
  const late = page.waitForResponse(endpoint)
  resume()
  await (await late).finished()
  await read()
  await expect.poll(() => calls.at(-1)?.[3].cursor).toBe(7)
  await expect(output).toHaveText('1a-log\n1a-log')
})
