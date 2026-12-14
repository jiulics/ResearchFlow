import { test, expect, csv, metadata } from './fixtures.js'

test('show why folds do not form a confidence interval and retain those conditions in the saved chart', async ({
  app,
  page,
}, info) => {
  for (const [seed, fold, epoch, value] of [
    [42, 0, 4, 1],
    [46, 1, 7, 3],
  ]) {
    const run = await app.importRun(
      'Trial ' + seed,
      csv('epoch,score\n1,0\n' + epoch + ',' + value + '\n'),
      {
        ...metadata,
        seed: String(seed),
      },
    )
    const saved = await page.request.put('/api/experiment-details/' + run.id, {
      data: { fold, link_seed: 0, resampling_seed: 12 },
    })
    expect(saved.ok()).toBe(true)
  }
  await page.goto('/#/plots')
  await page.getByRole('button', { name: '柱状图', exact: true }).click()
  await page.locator('#plot-grouped').check()
  await page.locator('#plot-combine').click()
  await page.locator('[data-interval=ci95]').click()
  const line = page.locator('.plot-table tbody tr')
  await expect(line).toHaveCount(1, { timeout: 15000 })
  await expect(line.locator('.plot-interval')).toHaveText('—')
  await expect(line.locator('td').nth(1)).toHaveText('4 – 7')
  await expect(line.locator('td').nth(3)).toHaveText('2')
  const conditions = page.locator('.plot-conditions')
  await conditions.getByText('核对统计样本').click()
  await expect(conditions.locator('section p').first()).toBeVisible()
  await expect(conditions).toContainText('交叉验证')
  const member = conditions.locator('article').filter({ hasText: 'Trial 42' })
  await expect(member).toContainText('取值轮次 4')
  await expect(member).toContainText('训练种子42')
  await expect(member).toContainText('交叉验证折次0')
  await expect(member).toContainText('链路种子0')
  await expect(member).toContainText('重采样种子12')
  await page.setViewportSize({ width: 390, height: 860 })
  await conditions.scrollIntoViewIfNeeded()
  expect(await conditions.evaluate((node) => node.scrollWidth <= node.clientWidth + 1)).toBe(true)
  await page.screenshot({ path: info.outputPath('plot-conditions.png') })
  await page.locator('#plot-history').click()
  await page.locator('#plot-name').fill('不同折次')
  await page.locator('#plot-save').click()
  const detail = page.locator('.plot-history details').filter({ hasText: 'Trial 42' })
  await detail.locator('summary').click()
  await expect(detail).toContainText('组内取值轮次4 – 7')
  await expect(detail).toContainText('统计说明')
  await expect(detail).toContainText('交叉验证折次0')
  await expect(detail).toContainText('训练种子42')
})
