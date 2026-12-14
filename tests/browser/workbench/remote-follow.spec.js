import { test, expect } from '@playwright/test'

const digest = 'a'.repeat(64)
const job = {
  id: '1234567890',
  name: '合成拟合',
  template: 'python',
  state: 'submitted',
  created_at: '2026-01-01T00:00:00Z',
  directory: '/work/ResearchFlow/jobs/1234567890',
  argv: ['python3', '-u', 'fit.py'],
  files: { 'fit.py': digest },
  results: [{ run_id: 3, relative_path: 'results.csv', sha256: digest }],
  events: [],
  context: { code_sha256: digest, git_commit: 'a500a11', environment: { system: 'Linux' } },
}

async function installPeer(page) {
  const calls = []
  let state = job.state
  await page.route('**/api/servers**', async (route) => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    if (path === '/api/servers') {
      const profile = { id: 1, name: 'Loopback', username: 'research', host: '127.0.0.1', port: 22 }
      return route.fulfill({ json: [profile] })
    }
    if (path.endsWith('/samples')) return route.fulfill({ json: [] })
    if (path.endsWith('/jobs') && request.method() === 'GET')
      return route.fulfill({ json: [{ ...job, state }] })
    if (path.endsWith('/verify')) {
      const report = { changed: ['fit.py'], matches: [], missing: [], redirected: [] }
      return route.fulfill({ json: report })
    }
    if (!path.endsWith('/follow')) throw new Error('Unexpected action ' + path)
    calls.push(request.postDataJSON())
    if (calls.length === 2) {
      state = 'unknown'
      return route.fulfill({ status: 502, json: { detail: '测试连接中断' } })
    }
    const initial = calls.length === 1
    state = initial ? 'running' : 'succeeded'
    return route.fulfill({
      json: {
        job: { ...job, state },
        reset: initial,
        cursor: initial ? 8 : 16,
        stamp: digest,
        more: false,
        log: initial ? 'epoch 0\n' : 'epoch 1\n',
      },
    })
  })
  return calls
}

test('跟踪训练在重连后续读日志，结束后停止轮询', async ({ page }) => {
  const calls = await installPeer(page)
  await page.clock.install()
  await page.goto('/#/servers')
  await page.getByRole('button', { name: '读取日志' }).click()
  const output = page.getByLabel('训练日志', { exact: true })
  await expect(output).toHaveText('epoch 0')
  await page.getByLabel('每 10 秒跟踪状态与日志').check()
  await page.clock.fastForward(10001)
  await expect(page.getByText('保留上次进度，等待重新连接。')).toBeVisible()
  await expect(output).toHaveText('epoch 0')
  await page.clock.fastForward(10001)
  await expect(page.getByText('合成拟合 · 待核对 → 已完成')).toBeVisible()
  await expect(output).toHaveText('epoch 0\nepoch 1')
  await expect(page.getByLabel('每 10 秒跟踪状态与日志')).toHaveCount(0)
  await page.clock.fastForward(30001)
  expect(calls).toEqual([
    { cursor: 0, stamp: '' },
    { cursor: 8, stamp: digest },
    { cursor: 8, stamp: digest },
  ])
})

test('核对远端提交快照并查看回传来源', async ({ page }) => {
  await installPeer(page)
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/#/servers')
  await page.getByText('参数与状态记录', { exact: false }).click()
  await expect(page.getByText('填写的 Git 提交号 a500a11')).toBeVisible()
  await expect(page.getByText('代码快照 SHA-256 ' + digest)).toBeVisible()
  await page.getByRole('button', { name: '核对远端代码' }).click()
  await expect(page.getByText('已修改 · fit.py')).toBeVisible()
  await expect(page.getByRole('link', { name: '实验 #3' })).toHaveAttribute(
    'href',
    /experiments\?run=3/,
  )
  const workspace = page.locator('.remote-workspace')
  expect(await workspace.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
})

test('项目链接定位已配置服务器的本地训练记录，打开时无 SSH 请求', async ({ page }) => {
  const requests = []
  const other = { ...job, id: '9876', name: 'Second synthetic fit' }
  await page.route('**/api/projects/search', (route) => {
    const server_id = route.request().postDataJSON().q === 'First' ? 1 : 2
    return route.fulfill({ json: { items: [{ ...other, kind: 'jobs', server_id }] } })
  })
  await page.route('**/api/servers**', async (route) => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    requests.push([request.method(), path])
    if (path === '/api/servers') {
      const profile = { username: 'demo', port: 22, host: '127.0.0.1' }
      return route.fulfill({
        json: [
          { ...profile, id: 1, name: 'First' },
          { ...profile, id: 2, name: 'Second' },
        ],
      })
    }
    return route.fulfill({ json: path.endsWith('/jobs') ? [job, other] : [] })
  })
  await page.goto('/#/servers?server=2&job=' + job.id)
  await expect(page.getByLabel('当前服务器')).toHaveValue('2')
  const selected = page.locator('article.job[aria-current="true"]')
  await expect(selected).toContainText(job.name)
  await expect(selected).toBeInViewport()
  expect(requests).toEqual([
    ['GET', '/api/servers'],
    ['GET', '/api/servers/2/jobs'],
    ['GET', '/api/servers/2/samples'],
  ])
  for (const [query, id] of [
    ['Second', '2'],
    ['First', '1'],
  ]) {
    await page.keyboard.press('Control+k')
    await page.getByLabel('搜索工作区').fill(query)
    await page.getByRole('option', { name: new RegExp(other.name) }).click()
    await expect(page.getByLabel('当前服务器')).toHaveValue(id)
    await expect(selected).toContainText(other.name)
    await expect(selected).toBeInViewport()
  }
  expect(requests.every(([method]) => method === 'GET')).toBe(true)
})
