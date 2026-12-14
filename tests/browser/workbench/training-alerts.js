import { expect } from '@playwright/test'

function task(id, name) {
  return {
    id,
    name,
    state: 'running',
    template: 'python',
    directory: '/work/ResearchFlow/jobs/' + id,
    created_at: '2026-01-01T00:00:00Z',
    files: {},
    results: [],
    events: [],
    argv: [],
  }
}

export async function launch(page, transitions = {}) {
  const calls = []
  const jobs = [task('alpha', '合成拟合 A'), task('beta', '合成拟合 B')]
  const profile = { id: 2, name: '临时回环机', username: 'synthetic', host: '127.0.0.1', port: 22 }
  let removed = false
  await page.clock.install()
  await page.route('**/api/servers**', async (route) => {
    const request = route.request()
    const url = new URL(request.url()).pathname
    if (url === '/api/servers') return route.fulfill({ json: removed ? [] : [profile] })
    if (url === '/api/servers/2' && request.method() === 'DELETE') {
      removed = true
      return route.fulfill({ status: 204 })
    }
    if (url.endsWith('/jobs')) return route.fulfill({ json: jobs })
    if (url.endsWith('/watches') || url.endsWith('/samples')) return route.fulfill({ json: [] })
    const match = /^\/api\/servers\/2\/jobs\/(alpha|beta)\/(refresh|follow|metrics)$/.exec(url)
    if (!match || request.method() !== 'POST') throw new Error('Unexpected action ' + url)
    const [, id, action] = match
    const key = id + '/' + action
    calls.push(key)
    const record = jobs.find((job) => job.id === id)
    const next = transitions[key]?.shift()
    if (next === 'offline') return route.fulfill({ status: 502, json: { detail: '合成断线' } })
    const state = await next
    if (state) record.state = state
    const job = { ...record }
    if (action === 'refresh') {
      expect(request.postDataJSON()).toEqual({})
      return route.fulfill({ json: job })
    }
    if (action === 'metrics') return route.fulfill({ json: { status: 'missing', job } })
    const cursor = request.postDataJSON().cursor + 1
    return route.fulfill({
      json: { job, log: String(cursor), cursor, stamp: 'a'.repeat(64), more: false, reset: false },
    })
  })
  await page.goto('/#/servers')
  const row = (id) => page.locator('#job-' + id)
  const option = (id) => row(id).getByRole('checkbox', { name: '训练结束提醒' })
  const header = page.locator('.training-reminders')
  const list = page.getByRole('dialog', { name: '本窗口训练提醒' })
  const open = () => page.getByRole('button', { name: /查看训练提醒/ }).click()
  const advance = (seconds) => page.clock.fastForward(seconds * 1000 + 1)
  await expect(option('alpha')).toBeVisible()
  return { calls, row, option, header, list, open, advance }
}
