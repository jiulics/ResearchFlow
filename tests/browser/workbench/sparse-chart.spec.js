import { test, expect, csv } from './fixtures.js'

function sparseLog() {
  const records = Array.from({ length: 1500 }, (_, i) =>
    [i * 2, i === 20 ? '' : i % 9, (i / 100).toFixed(2)].join(','),
  )
  return csv('epoch,loss,time\n' + records.join('\n') + '\n')
}

async function visiblePoints(chart) {
  const layer = chart.locator('canvas').first()
  await expect(layer).toBeVisible()
  await expect
    .poll(() =>
      layer.evaluate((canvas) => {
        const { data } = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height)
        let blue = 0
        for (let i = 0; i < data.length; i += 4) {
          if (data[i + 3] > 40 && data[i + 2] > data[i] + 60) blue++
        }
        return blue
      }),
    )
    .toBeGreaterThan(500)
}

test('稀疏记录成批绘制，光标与耗时仍对应实际原始行', async ({ page, app }) => {
  const run = await app.importRun('Sparse', sparseLog(), {})
  await visiblePoints(app.chart)
  await expect(app.chart.locator('svg path')).toHaveCount(0)
  await app.selectEpoch(40)
  await expect(app.reading(run)).toContainText('缺失')
  await expect(app.chart.locator('.chart-marker')).toHaveCount(0)
  await app.selectEpoch(26)
  await expect(app.reading(run)).toContainText('4.0000')
  await expect(app.chart.locator('.chart-marker')).toHaveCount(1)
  const start = await app.chart.locator('.chart-cursor').boundingBox()
  await app.chart.click()
  const changed = await app.chart.locator('.chart-cursor').boundingBox()
  expect(changed.x).toBeGreaterThan(start.x + 40)
  expect(Number(await app.epoch.inputValue()) % 2).toBe(0)
  await page.getByRole('button', { name: '按耗时' }).click()
  await page.getByLabel('Sparse 的时间单位').selectOption('min')
  const budget = page.locator('#budget-seconds')
  await budget.fill('7.8')
  await budget.press('Enter')
  await expect(app.reading(run)).toContainText('实测 7.8 秒 · Epoch 26')
  await app.reading(run).click()
  await expect(app.source.locator('#source-line')).toHaveText('第 15 行')
  await expect(app.source.locator('#source-row')).toHaveText('26,4,0.13')
  await page.keyboard.press('Escape')
  await page.setViewportSize({ width: 390, height: 844 })
  await expect(app.chart.locator('.chart-marker')).toBeVisible()
  await expect
    .poll(async () => {
      const box = await app.chart.boundingBox()
      const dot = await app.chart.locator('.chart-marker').boundingBox()
      return (
        dot.x > box.x && dot.x < box.x + box.width && dot.y > box.y && dot.y < box.y + box.height
      )
    })
    .toBe(true)
})

test('实时曲线也显示孤立点，并能在换文件时切回短曲线', async ({ page }) => {
  await page.goto('/#/experiments')
  await page.locator('#open-live').click()
  await page.locator('#live-file').setInputFiles(sparseLog())
  const curve = page.locator('#live-chart')
  await visiblePoints(curve)
  await expect(page.locator('#live-count')).toHaveText('1500')
  await page.locator('#live-file').setInputFiles(csv('epoch,loss\n0,2\n1,1\n'))
  await expect(curve.locator('svg')).toBeVisible()
  await expect(curve.locator('canvas')).toHaveCount(0)
  await expect(page.locator('#live-count')).toHaveText('2')
})
