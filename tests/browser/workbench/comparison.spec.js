import { test, expect, metric } from './fixtures.js'

test('switch metrics and restore the comparison on reload', async ({ page, app, pair }) => {
  await expect(app.chart.locator('svg').first()).toBeVisible()
  await expect(app.warning).toBeHidden()
  await app.metric.selectOption('metrics/precision(B)')
  await expect(app.reading(pair.baseline)).toContainText('0.7290')
  await expect(app.reading(pair.augment)).toContainText('0.8204')
  await page.reload()
  await expect(app.metric).toHaveValue('metrics/precision(B)')
  await expect(app.epoch).toHaveValue('74')
  await expect(app.reading(pair.baseline)).toContainText('0.7290')
  await app.metric.selectOption(metric)
  await expect(app.reading(pair.baseline)).toContainText('0.5916')
  await expect(app.reading(pair.augment)).toContainText('0.7030')
})

test('pick an epoch directly on the plot and verify both readings', async ({ app, pair }) => {
  await expect(app.chart.locator('svg').first()).toBeVisible()
  await app.chart.click()
  await expect(app.epoch).not.toHaveValue('74')
  const picked = Number(await app.epoch.inputValue())
  expect(picked).toBeGreaterThan(1)
  expect(picked).toBeLessThan(100)
  for (const run of [pair.baseline, pair.augment]) {
    await expect(app.reading(run)).toContainText(run.lines[picked].split(',')[1])
  }
})

test('distinguish missing cells, absent epochs and numeric zeros', async ({
  page,
  app,
  sparse,
}) => {
  await expect(app.warning).toBeVisible()
  await app.selectEpoch(50)
  await expect(app.reading(sparse)).toContainText('未记录')
  await expect(app.reading(sparse)).toBeDisabled()
  await app.selectEpoch(74)
  await expect(app.reading(sparse)).toContainText('缺失')
  await app.reading(sparse).click()
  await expect(app.source.locator('#source-line')).toHaveText('第 4 行')
  await expect(app.source.locator('#source-row')).toContainText('74,')
  await expect(app.source.locator('#source-value')).toContainText('空单元格')
  await page.keyboard.press('Escape')
  await app.selectEpoch(0)
  await expect(app.reading(sparse)).toContainText('0.0000')
})
