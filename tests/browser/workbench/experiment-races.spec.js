import { test as base, expect } from '@playwright/test'
import { csv } from './fixtures.js'

const endpoint = '/api/experiment-details'
const button = (page, name) => page.getByRole('button', { name, exact: true })
const field = (page, name) => page.getByLabel(name, { exact: true })

const test = base.extend({
  runs: async ({ page, request }, use) => {
    const ids = []
    const errors = []
    page.on('pageerror', (error) => errors.push(error.message))
    try {
      for (const [name, score, loss] of [
        ['Run A', 0.1, 0.93],
        ['Run B', 0.7, 0.27],
      ]) {
        const result = await request.post('/api/runs', {
          multipart: { name, file: csv('epoch,score,loss\n1,' + score + ',' + loss + '\n') },
        })
        expect(result.status()).toBe(201)
        ids.push((await result.json()).id)
      }
      await page.goto('/#/archive', { waitUntil: 'domcontentloaded' })
      await button(page, 'Run A').click()
      await expect(page.locator('form h2')).toHaveText('Run A')
      await use(ids)
    } finally {
      for (const id of ids) expect((await request.delete('/api/runs/' + id)).status()).toBe(204)
      expect(errors).toEqual([])
    }
  },
})

// Hold a single response after the real server has processed the request.
async function hold(page, url, fail = false) {
  let release, signal
  const pending = new Promise((resolve) => (release = resolve))
  const started = new Promise((resolve) => (signal = resolve))
  await page.route(
    '**' + url,
    async (route) => {
      const response = fail ? null : await route.fetch()
      signal()
      await pending
      if (response) await route.fulfill({ response })
      else await route.fulfill({ status: 503, json: { detail: '本次保存未完成' } })
    },
    { times: 1 },
  )
  async function finish() {
    const response = page.waitForResponse((r) => new URL(r.url()).pathname === url)
    release()
    await (await response).finished()
    await page.evaluate(
      () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))),
    )
  }
  return { started, finish, release }
}

test('a late score ranking never populates the loss column', async ({ page, runs }) => {
  expect(runs).toHaveLength(2)
  const metric = field(page, '排名指标')
  const rank = button(page, '生成排名')
  const old = await hold(page, endpoint + '/ranking')
  try {
    await metric.selectOption('score')
    await rank.click()
    await old.started
    await metric.selectOption('loss')
    await rank.click()
    const best = page.locator('table summary').first()
    await expect(best).toHaveText('0.93')
    await old.finish()
    await expect(best).toHaveText('0.93')
    await field(page, '指标方向').selectOption('min')
    await expect(best).toHaveCount(0)
  } finally {
    old.release()
  }
})

test('save receipts preserve drafts on other runs', async ({ page, runs, request }) => {
  const notes = field(page, '实验备注')
  const tags = page.getByPlaceholder('逗号分隔')
  const params = field(page, '超参数 JSON')
  const save = button(page, '保存配置')
  const old = await hold(page, endpoint + '/' + runs[0])
  try {
    await notes.fill('Saved A')
    await save.click()
    await old.started
    await button(page, 'Run B').click()
    await notes.fill('Draft B')
    await tags.fill('trial, two')
    await params.fill('{"batch":16}')
    await old.finish()
    await expect(notes).toHaveValue('Draft B')
    await expect(tags).toHaveValue('trial, two')
    await expect(params).toHaveValue('{"batch":16}')
    await expect(page.getByText('配置已保存', { exact: true })).toBeHidden()
    await button(page, 'Run A').click()
    await expect(notes).toHaveValue('Saved A')
    await button(page, 'Run B').click()
    await expect(notes).toHaveValue('Draft B')
    await save.click()
    await expect(page.getByText('配置已保存', { exact: true })).toBeVisible()
    const stored = await (await request.get(endpoint)).json()
    expect(stored[runs[0]].notes).toBe('Saved A')
    expect(stored[runs[1]]).toMatchObject({
      notes: 'Draft B',
      labels: ['trial', 'two'],
      parameters: { batch: 16 },
    })
  } finally {
    old.release()
  }
})

test('cleared seeds use null and fold zero survives', async ({ page, runs, request }) => {
  const inputs = ['链路种子', '交叉验证折次', '重采样种子'].map((label) => field(page, label))
  for (const input of inputs) {
    await input.fill('7')
    await input.fill('')
  }
  await expect(page.getByText('未保存', { exact: true })).toBeHidden()
  const sent = page.waitForRequest((r) => r.url().endsWith(endpoint + '/' + runs[0]))
  await button(page, '保存配置').click()
  expect((await sent).postDataJSON()).toMatchObject({
    link_seed: null,
    fold: null,
    resampling_seed: null,
  })
  await expect(page.getByText('配置已保存', { exact: true })).toBeVisible()
  await inputs[1].fill('0')
  await button(page, '保存配置').click()
  await expect(page.getByText('配置已保存', { exact: true })).toBeVisible()
  expect((await (await request.get(endpoint)).json())[runs[0]].fold).toBe(0)
})

test('save failures and newer edits remain attached to their own run', async ({ page, runs }) => {
  const notes = field(page, '实验备注')
  const save = button(page, '保存配置')
  const old = await hold(page, endpoint + '/' + runs[0], true)
  try {
    await notes.fill('First attempt')
    await save.click()
    await old.started
    await button(page, 'Run B').click()
    await old.finish()
    await expect(page.getByText('本次保存未完成')).toBeHidden()
    await button(page, 'Run A').click()
    await expect(page.getByText('本次保存未完成')).toBeVisible()
    await expect(notes).toHaveValue('First attempt')
  } finally {
    old.release()
  }
  const retry = await hold(page, endpoint + '/' + runs[0])
  try {
    await save.click()
    await retry.started
    await notes.fill('Second edit')
    await retry.finish()
    await expect(notes).toHaveValue('Second edit')
    await expect(page.getByText('配置已保存', { exact: true })).toBeHidden()
    await save.click()
    await expect(page.getByText('配置已保存', { exact: true })).toBeVisible()
  } finally {
    retry.release()
  }
})

test('archiving a run invalidates stale rankings', async ({ page, runs }) => {
  const old = await hold(page, endpoint + '/ranking')
  try {
    await button(page, '生成排名').click()
    await old.started
    await field(page, '归档此实验').check()
    await button(page, '保存配置').click()
    await expect(page.locator('form h2')).toHaveText('Run B')
    await old.finish()
    await expect(page.locator('table summary')).toHaveCount(0)
    await button(page, '查看已归档实验').click()
    await expect(page.locator('form h2')).toHaveText('Run A')
    await expect(field(page, '归档此实验')).toBeChecked()
    expect((await (await page.request.get(endpoint)).json())[runs[0]].archived).toBe(true)
  } finally {
    old.release()
  }
})
