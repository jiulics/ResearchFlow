import { test, expect } from '@playwright/test'

async function launch(page, initial = 'running') {
  const job = {
    id: 'trial01',
    name: '合成任务',
    argv: ['python3', '-u', 'train.py'],
    state: initial,
    files: {},
    events: [],
  }
  const calls = []
  const steps = []
  await page.clock.install()
  await page.route('**/api/servers**', (route) => {
    const request = route.request()
    const url = new URL(request.url()).pathname
    const reply = (json) => route.fulfill({ json })
    if (url === '/api/servers')
      return reply([
        { id: 1, name: '合成主机', username: 'demo', host: 'example.invalid', port: 22 },
      ])
    if (url.endsWith('/jobs')) return reply([job])
    if (url.endsWith('/samples') || url.endsWith('/watches')) return reply([])
    const action = url.split('/').at(-1)
    calls.push([action, request.postDataJSON()])
    if (action === 'follow')
      return reply({ job, log: 'ok', cursor: 2, stamp: 'd'.repeat(64), more: true, reset: false })
    if (action === 'metrics') return reply({ job, status: 'changing' })
    const [state, status] = steps.shift() ?? []
    if (state) job.state = state
    if (status) return route.fulfill({ status, json: { detail: '需重新核对任务' } })
    return reply(job)
  })
  await page.goto('/#/servers', { waitUntil: 'domcontentloaded' })
  const row = page.locator('#job-trial01')
  await expect(row).toBeVisible()
  const button = (name) => row.getByRole('button', { name, exact: true })
  const advance = () => page.clock.fastForward(180001)
  return { calls, steps, row, button, advance }
}

async function confirm(page, button, accept = true) {
  let text
  page.once('dialog', async (dialog) => {
    text = dialog.message()
    if (accept) await dialog.accept()
    else await dialog.dismiss()
  })
  await button.click()
  return text
}

test('服务记录缺失暂停轮询，明确结束本地跟踪后仅允许手动读取和单独确认重试', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const { calls, steps, row, button, advance } = await launch(page)
  const state = row.locator('h3 .badge')
  const notice = page.locator('.training-reminders')
  const detach = button('结束本地跟踪')
  const stop = button('停止训练')
  const retry = button('重试')
  await row.getByLabel('训练结束提醒').check()
  await button('读取日志').click()
  await row.getByLabel('每 10 秒跟踪状态与日志').check()
  steps.push(['missing'])
  await button('刷新状态').click()
  await expect(state).toHaveText('服务记录缺失')
  await expect(notice).toContainText('服务记录缺失')
  await expect(row.getByLabel('每 10 秒跟踪状态与日志')).toHaveCount(0)
  await expect(stop).toHaveCount(0)
  await expect(retry).toHaveCount(0)
  await advance()
  const warning = await confirm(page, detach, false)
  expect(warning).toContain('不会停止远端进程')
  expect(warning).toContain('远端结果仍未知')
  expect(calls.map(([name]) => name)).toEqual(['follow', 'refresh'])
  steps.push(['detached'])
  await confirm(page, detach)
  await expect(state).toHaveText('已结束本地跟踪')
  await expect(detach).toHaveCount(0)
  await expect(stop).toHaveCount(0)
  await expect(row.getByLabel('训练结束提醒')).toHaveCount(0)
  await expect(notice).toHaveCount(0)
  await button('读取日志').click()
  await expect(row.getByLabel('每 10 秒跟踪状态与日志')).toHaveCount(0)
  await button('查看指标曲线').click()
  const chart = page.getByRole('dialog', { name: '远程训练曲线' })
  await chart.getByRole('button', { name: '单次读取' }).click()
  await expect(chart.getByRole('alert')).toContainText('稍后可再次读取')
  await advance()
  await chart.getByLabel('关闭训练曲线').click()
  expect(await confirm(page, retry, false)).toContain('原训练可能仍在运行')
  expect(calls[2]).toEqual(['detach', { confirmed: 'detach' }])
  expect(calls.map(([name]) => name)).toEqual(['follow', 'refresh', 'detach', 'follow', 'metrics'])
  await confirm(page, retry)
  await expect.poll(() => calls.at(-1)).toEqual(['retry', { confirmed: true }])
  expect(await row.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
})

test('断线与结束跟踪冲突后重新读取任务，恢复服务记录前不能停止或重试', async ({ page }) => {
  const { calls, steps, row, button, advance } = await launch(page, 'unknown')
  const state = row.locator('h3 .badge')
  const detach = button('结束本地跟踪')
  await expect(detach).toHaveCount(0)
  await expect(button('停止训练')).toHaveCount(0)
  await expect(button('重试')).toHaveCount(0)
  await advance()
  expect(calls).toEqual([])
  steps.push(['missing'], ['unknown', 502], ['missing'], ['running', 409])
  for (const next of ['待核对', '运行中']) {
    await button('刷新状态').click()
    await expect(state).toHaveText('服务记录缺失')
    await confirm(page, detach)
    await expect(state).toHaveText(next)
    await expect(page.getByRole('alert')).toContainText('需重新核对任务')
    await expect(detach).toHaveCount(0)
  }
  await expect(button('停止训练')).toBeVisible()
  await advance()
  expect(calls.map(([name]) => name)).toEqual(['refresh', 'detach', 'refresh', 'detach'])
})

test('提醒遇到服务记录缺失时暂停，手动核对发现原训练恢复后继续', async ({ page }) => {
  const { calls, steps, row, button, advance } = await launch(page)
  const notice = page.locator('.training-reminders')
  await row.getByLabel('训练结束提醒').check()
  steps.push(['missing'], ['running', 409], ['succeeded'])
  await advance()
  await expect(notice).toContainText('服务记录缺失')
  await advance()
  expect(calls).toHaveLength(1)
  await confirm(page, button('结束本地跟踪'))
  await expect(notice).toContainText('运行中')
  await advance()
  await expect(notice).toContainText('已完成')
  expect(calls.map(([name]) => name)).toEqual(['refresh', 'detach', 'refresh'])
})
