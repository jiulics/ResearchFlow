import { test, expect } from '@playwright/test'

const GiB = 2 ** 30
const sampled_at = '2026-10-01T10:00:00Z'
const reading = {
  sampled_at,
  cpu: 0,
  memory: { used: 4 * 2 ** 20, total: 16 * 2 ** 20 },
  disk: { used: 80 * GiB, total: 100 * GiB, free: 4 * GiB },
  gpus: [
    { index: '0', name: 'Synthetic A', util: 1, used: 7000, total: 8192, free: 820 },
    { index: '1', name: 'Synthetic B', util: 99, used: 1024, total: 8192, free: 7168 },
    { index: '2', name: 'Synthetic C', util: null, used: null, total: 8192, free: null },
    { index: '3', name: 'Synthetic D', util: null, used: 8192, total: 8192, free: 0 },
  ],
}
const old = {
  sampled_at: '2026-09-01T09:00:00Z',
  cpu: null,
  memory: { used: null, total: 4 },
  disk: { used: 10, total: 12 },
  gpus: [
    {
      index: '7',
      name: 'LegacyWithAnUnusuallyLongGpuNameForMobileView',
      util: 98,
      used: 250,
      total: 1024,
    },
  ],
}

async function setup(page) {
  const posts = []
  const saved = { 1: [], 2: [old] }
  const profile = { username: 'sample', host: '127.0.0.1', port: 22 }
  await page.clock.install({ time: new Date(sampled_at) })
  await page.route('**/api/servers**', async (route) => {
    const req = route.request()
    const path = new URL(req.url()).pathname
    const ok = (json) => route.fulfill({ json })
    if (path === '/api/servers')
      return ok([
        { ...profile, id: 1, name: '合成主机 A' },
        { ...profile, id: 2, name: '合成主机 B' },
      ])
    if (path.endsWith('/samples')) return ok(saved[path.split('/')[3]])
    if (path.endsWith('/watches') || path.endsWith('/jobs')) return ok([])
    if (req.method() !== 'POST' || path !== '/api/servers/1/sample')
      throw new Error('Unexpected action ' + path)
    posts.push(path)
    if (posts.length === 2) return route.fulfill({ status: 502, json: { detail: '合成 SSH 断线' } })
    const data =
      posts.length === 1 ? reading : { ...reading, sampled_at: '2026-10-01T10:01:31Z', cpu: null }
    saved[1].push(data)
    return ok(data)
  })
  await page.goto('/#/servers')
  const overview = page.getByRole('region', { name: '资源概览' })
  const dialog = page.getByRole('dialog', { name: '资源提醒设置' })
  const change = () => overview.getByRole('button', { name: '提醒设置' }).click()
  const host = (id) => page.getByLabel('当前服务器').selectOption(String(id))
  const read = () => page.getByRole('button', { name: '读取指标' }).click()
  await expect(overview).toBeVisible()
  return { overview, dialog, change, host, read, posts }
}

test('按服务器保存使用率、空间和显存下限，调整设置不访问远端', async ({ page }) => {
  const { overview, dialog, change, host, read, posts } = await setup(page)
  await change()
  await dialog.getByLabel('使用率达到').fill('95')
  await dialog.getByLabel('磁盘可用空间低于').fill('5')
  await dialog.getByLabel('单卡可用显存低于').fill('1024')
  await dialog.getByText('保存设置').click()
  expect(posts).toEqual([])
  await read()
  await expect(overview.locator('time')).toHaveAttribute('datetime', sampled_at)
  await expect(overview).toContainText('可用空间 4 GiB')
  const alerts = overview.getByRole('status')
  await expect(alerts).toContainText('GPU 1 使用率达到 95%')
  await expect(alerts).toContainText('磁盘可用空间低于 5 GiB')
  await expect(alerts).toContainText('GPU 0、GPU 3 可用显存低于 1024 MiB')
  const gpu = (id) => overview.getByRole('region', { name: 'GPU ' + id + ' 资源' })
  await expect(gpu(0)).toContainText('可用显存 820 MiB')
  await expect(gpu(0)).toContainText('余量不足')
  await expect(gpu(1)).not.toContainText('余量不足')
  await expect(gpu(2)).toContainText('可用显存 未采集')
  await expect(gpu(2).getByRole('progressbar')).toHaveCount(0)
  await expect(gpu(3)).toContainText('可用显存 0 MiB')
  await host(2)
  await expect(overview).toContainText('历史采样')
  await expect(overview).toContainText('可用空间 未采集')
  await expect(gpu(7)).toContainText('可用显存 未采集')
  await expect(alerts).toHaveText('GPU 7 使用率达到 90%')
  await change()
  await expect(dialog.getByLabel('单卡可用显存低于')).toHaveValue('')
  await dialog.getByLabel('使用率达到').fill('')
  await dialog.getByText('保存设置').click()
  await expect(alerts).toHaveCount(0)
  await page.reload()
  await expect(alerts).toContainText('低于 1024 MiB')
  await expect(overview).toContainText('历史采样')
  await host(2)
  await expect(gpu(7)).toBeVisible()
  await expect(alerts).toHaveCount(0)
  expect(posts).toEqual(['/api/servers/1/sample'])
})

test('窄屏显示过期和中断提示，保留上次时间与有效读数，再次采样后恢复', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const { overview, dialog, change, host, read, posts } = await setup(page)
  await read()
  await expect(overview).toContainText('采样于')
  await page.clock.fastForward(91000)
  await expect(overview).toContainText('上次采样，需刷新')
  await read()
  await expect(overview).toContainText('采样中断，显示上次记录')
  await expect(overview.locator('time')).toHaveAttribute('datetime', sampled_at)
  await expect(overview).toContainText('可用显存 820 MiB')
  await read()
  await expect(overview).toContainText('采样于')
  await expect(overview.locator('time')).toHaveAttribute('datetime', '2026-10-01T10:01:31Z')
  await expect(overview.getByRole('progressbar', { name: 'CPU' })).toHaveCount(0)
  await expect(overview.locator('.chart circle')).toHaveCount(1)
  await host(2)
  await expect(overview).toContainText('LegacyWithAnUnusuallyLongGpuNameForMobileView')
  expect(await overview.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
  await change()
  await expect(dialog).toBeVisible()
  expect(await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
  await dialog.getByText('恢复默认').click()
  await dialog.getByText('保存设置').click()
  expect(posts).toHaveLength(3)
})

test('按需开启定时采样，切换服务器后保持关闭', async ({ page }) => {
  const { overview, host, posts } = await setup(page)
  await page.clock.fastForward(60001)
  expect(posts).toEqual([])
  const automatic = page.getByLabel('每 30 秒采样')
  await automatic.check()
  await expect(overview).toContainText('采样于')
  await page.clock.fastForward(30001)
  await expect(overview).toContainText('采样中断')
  await host(2)
  await expect(overview).toContainText('历史采样')
  await expect(automatic).not.toBeChecked()
  await page.clock.fastForward(120001)
  await host(1)
  await expect(automatic).not.toBeChecked()
  await expect(overview).toContainText('历史采样')
  expect(posts).toEqual(['/api/servers/1/sample', '/api/servers/1/sample'])
})
