import { expect, test } from '@playwright/test'

function reading(gpus, minute) {
  return {
    gpus,
    cpu: 10,
    sampled_at: '2026-10-01T10:0' + minute + ':00Z',
    memory: { used: 8192, total: 65536 },
    disk: { used: 10, total: 100 },
    network: [],
  }
}

async function setup(page) {
  const card = { index: '0', name: 'Synthetic A', util: 30, used: 2734, total: 8192, free: 5458 }
  const other = {
    ...card,
    index: '1',
    name: 'Synthetic B',
    temperature_c: null,
    power_w: null,
    power_limit_w: null,
  }
  const history = [
    reading([card], 0),
    reading([{ ...card, temperature_c: 62, power_w: 97 }], 1),
    reading([{ ...card, name: 'Synthetic X', temperature_c: 99, power_w: 160 }], 2),
    reading([{ ...card, temperature_c: null, power_w: 0 }], 3),
    reading([{ ...card, temperature_c: 42, power_w: 112.35, power_limit_w: 230 }, other], 4),
  ]
  const calls = []
  await page.route('**/api/servers**', async (route) => {
    const req = route.request()
    const path = new URL(req.url()).pathname
    if (req.method() !== 'GET') calls.push(path)
    const ok = (json) => route.fulfill({ json })
    if (path === '/api/servers')
      return ok([{ id: 1, name: '合成训练', username: 'demo', host: '127.0.0.1', port: 22 }])
    if (path.endsWith('/samples')) return ok(history)
    if (path.endsWith('/jobs') || path.endsWith('/watches')) return ok([])
    throw new Error('Unexpected remote action')
  })
  await page.goto('/#/servers')
  return calls
}

for (const width of [1440, 390]) {
  test('查看 GPU 温度、功耗和历史缺口，宽度 ' + width, async ({ page }, info) => {
    await page.setViewportSize({ width, height: 970 })
    const calls = await setup(page)
    const card = page.getByRole('region', { name: 'GPU 0 资源' })
    await expect(card).toContainText('温度 42 °C')
    await expect(card).toContainText('功耗 112.35 W')
    await expect(card).toContainText('功率上限 230 W')
    await card.locator('summary').click()
    await expect(card).toContainText('最低 42 · 最高 62 · 2 / 5 次有读数')
    await expect(card).toContainText('最低 0 · 最高 112.35 · 3 / 5 次有读数')
    const temp = card.getByRole('img', { name: 'GPU 0 历史温度' })
    await expect(temp.locator('circle')).toHaveCount(2)
    const power = card.getByRole('img', { name: 'GPU 0 历史功耗' })
    await expect(power.locator('circle')).toHaveCount(1)
    expect(await power.locator('path').last().getAttribute('d')).not.toMatch(/NaN|Infinity/)
    await card.screenshot({ path: info.outputPath('gpu-' + width + '.png') })
    const unknown = page.getByRole('region', { name: 'GPU 1 资源' })
    await expect(unknown).toContainText('功耗 未采集')
    await unknown.locator('summary').click()
    await expect(unknown.getByText('暂无读数')).toHaveCount(2)
    expect((await unknown.boundingBox()).width).toBeLessThanOrEqual(width)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      width,
    )
    expect(calls).toEqual([])
  })
}
