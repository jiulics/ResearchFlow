import { expect, test } from '@playwright/test'

const sampled_at = '2026-01-01T00:00:00Z'
const reading = {
  sampled_at,
  state: 'observed',
  process_state: 'S',
  cpu: 136.2,
  threads: 5,
  rss: 3 * 2 ** 20,
  gpus: [{ uuid: 'GPU-synthetic', used_mib: 544 }],
  log_status: 'ok',
}
const sample = {
  sampled_at,
  cpu: 7,
  gpus: [],
  memory: { used: 4, total: 12 },
  disk: { used: 2, total: 21 },
  network_seconds: 0.258,
  network: [
    { name: 'eth0', rx_bytes_per_second: 1024, tx_bytes_per_second: 0 },
    { name: 'bridge7', rx_bytes_per_second: null, tx_bytes_per_second: 2097152 },
  ],
}
const target = { name: '合成进程', pid: 305, log_path: '/work/train 日志.log' }
const attached = { id: 7, server_id: 1, created_at: sampled_at, ...target, latest: reading }
const position = { file_id: 'a'.repeat(64), stamp: 'b'.repeat(64), cursor: 7 }
const heading = '接入外部训练 · 只读'

async function install(page) {
  const calls = { attach: [], follow: [], removed: 0 }
  let record
  await page.route('**/api/servers**', async (route) => {
    const request = route.request()
    const url = new URL(request.url()).pathname
    const ok = (json) => route.fulfill({ json })
    if (url === '/api/servers') {
      const profile = { name: 'Loopback', username: 'research', host: '127.0.0.1', port: 22 }
      return ok([
        { ...profile, id: 1 },
        { ...profile, name: 'Second', id: 2 },
      ])
    }
    if (url.endsWith('/sample')) return ok(sample)
    if (url.endsWith('/watches/7/samples')) return ok([record.latest])
    if (url.endsWith('/samples') || url.endsWith('/jobs')) return ok([])
    if (url.endsWith('/watches') && request.method() === 'GET') return ok(record ? [record] : [])
    if (url === '/api/servers/1/watches' && request.method() === 'POST') {
      calls.attach.push(request.postDataJSON())
      record = attached
      return ok({ watch: record, chunk: { ...position, log: 'step 0\n', reset_reason: 'initial' } })
    }
    if (url.endsWith('/watches/7') && request.method() === 'DELETE') {
      record = undefined
      calls.removed++
      return route.fulfill({ status: 204 })
    }
    if (url !== '/api/servers/1/watches/7/follow')
      throw new Error('Unexpected remote action ' + url)
    calls.follow.push(request.postDataJSON())
    switch (calls.follow.length) {
      case 1:
        record = { ...attached, latest: { sampled_at, state: 'disconnected' } }
        return route.fulfill({ status: 502, json: { detail: '合成断线' } })
      case 2:
        record = attached
        return ok({
          watch: record,
          chunk: { ...position, log: 'step 1\n', cursor: 14, more: true },
        })
      case 3:
        return ok({ watch: record, chunk: { ...position, log: '换新', reset_reason: 'rotated' } })
      default:
        record = { ...attached, latest: { sampled_at, state: 'changed' } }
        return ok({ watch: record, chunk: null })
    }
  })
  await page.clock.install()
  await page.goto('/#/servers')
  return calls
}

async function attach(page) {
  await page.getByText(heading).click()
  await page.getByLabel('观察名称').fill(target.name)
  await page.getByLabel('进程号 PID').fill(String(target.pid))
  await page.getByLabel('日志绝对路径').fill(target.log_path)
  await page.getByRole('button', { name: '核对并接入' }).click()
  await expect(page.getByLabel('外部训练日志')).toHaveText('step 0')
}

test('外部 PID 只读跟踪，断线续读后识别轮转和进程身份变化', async ({ page }) => {
  const calls = await install(page)
  await attach(page)
  expect(calls.attach).toEqual([{ ...target, confirmed: 'read-only' }])
  const panel = page.locator('.watch')
  await expect(panel).toContainText('136.2%')
  await expect(panel).toContainText('3.0 MiB')
  await expect(panel).toContainText('GPU-synthetic · 进程显存 544 MiB')
  await expect(panel.getByRole('button', { name: /停止|重试/ })).toHaveCount(0)
  const output = page.getByLabel('外部训练日志')
  await page.getByLabel('每 10 秒跟踪此进程').check()
  await page.clock.fastForward(10001)
  await expect(panel).toContainText('连接中断，等待核对')
  await expect(output).toHaveText('step 0')
  await page.clock.fastForward(10001)
  await expect(output).toHaveText('step 0\nstep 1')
  await page.clock.fastForward(1001)
  await expect(output).toHaveText('换新')
  await expect(panel).toContainText('日志已轮转')
  await page.clock.fastForward(10001)
  await expect(panel).toContainText('主机或进程身份已变')
  await expect(page.getByLabel('每 10 秒跟踪此进程')).toHaveCount(0)
  await page.clock.fastForward(20000)
  const resume = { pid: 305, ...position }
  expect(calls.follow).toEqual([resume, resume, { ...resume, cursor: 14 }, resume])
  page.once('dialog', (dialog) => dialog.accept())
  await page.getByRole('button', { name: '移除观察' }).click()
  await expect(page.getByLabel('观察名称')).toBeVisible()
  expect(calls.removed).toBe(1)
})

test('手机查看网卡及本地观察历史，收起面板与切换服务器停止跟踪', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const calls = await install(page)
  await page.getByRole('button', { name: '读取指标' }).click()
  await expect(page.locator('.network')).toContainText('接收 1.00 KiB/s')
  await expect(page.locator('.network')).toContainText('发送 0.0 B/s')
  await page.getByLabel('采样网卡').selectOption('bridge7')
  await expect(page.locator('.network')).toContainText('接收 —')
  await expect(page.locator('.network')).toContainText('发送 2.00 MiB/s')
  await page.getByText('网卡速率历史', { exact: false }).click()
  await attach(page)
  await page.getByText('观察历史', { exact: false }).click()
  const workspace = page.locator('.remote-workspace')
  expect(await workspace.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
  await page.getByLabel('每 10 秒跟踪此进程').check()
  await page.getByText(heading).click()
  await expect(page.getByLabel('每 10 秒跟踪此进程')).not.toBeChecked()
  await page.clock.fastForward(20000)
  await page.reload()
  await page.getByText(heading).click()
  await expect(page.getByText('核对状态与日志', { exact: true })).toBeVisible()
  await expect(page.getByLabel('外部训练日志')).toHaveCount(0)
  await page.getByLabel('每 10 秒跟踪此进程').check()
  await page.getByLabel('当前服务器').selectOption('2')
  await page.clock.fastForward(20000)
  expect(calls.follow).toEqual([])
})
