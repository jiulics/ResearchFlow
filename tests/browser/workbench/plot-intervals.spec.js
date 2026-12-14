import { readFile } from 'node:fs/promises'
import { test, expect, csv, metadata } from './fixtures.js'

test('group independent CSV runs, restore legacy presets and export a sized figure', async ({
  page,
  app,
}) => {
  for (const [seed, score] of [
    [1, 2],
    [2, 4],
  ]) {
    await app.importRun('Training ' + seed, csv(`epoch,score\n1,0\n2,1\n3,${score}\n`), {
      ...metadata,
      seed: String(seed),
    })
  }
  await page.goto('/#/plots')
  const interval = page.locator('.plot-interval')
  const select = (mode) => page.locator(`[data-interval="${mode}"]`).click()
  const button = (name) => page.getByRole('button', { name, exact: true })
  await page.locator('#plot-grouped').check()
  await page.locator('#plot-combine').click()
  await expect(interval).toHaveText('1.414214', { timeout: 15000 })
  await button('存为模板').click()
  await page.evaluate(() => {
    const key = 'researchflow.plot-style.v1'
    const style = JSON.parse(localStorage.getItem(key))
    delete style.interval
    localStorage.setItem(key, JSON.stringify(style))
  })
  await select('sem')
  await expect(interval).toHaveText('1')
  await button('套用模板').click()
  await expect(interval).toHaveText('1.414214')
  await select('ci95')
  await expect(interval).toHaveText('[-9.706205, 15.7062]')
  await button('柱状图').click()
  await button('单栏 · 3.5 in').click()
  await expect(page.locator('.figure-metadata')).toContainText('1050 × 780 px')
  await expect(interval).toHaveText('[-9.706205, 15.7062]')
  await page.locator('#plot-format').selectOption('png')
  const pending = page.waitForEvent('download')
  await page.locator('#plot-export').click()
  const png = await readFile(await (await pending).path())
  expect([png.readUInt32BE(16), png.readUInt32BE(20)]).toEqual([1050, 780])
  await button('双栏 · 7 in').click()
  await expect(page.locator('.figure-metadata')).toContainText('2100 × 1290 px')
  await button('方形 · 3.5 in').click()
  await expect(page.locator('.figure-metadata')).toContainText('1050 × 1050 px')
  await button('演示 · 8 in').click()
  await expect(page.locator('.figure-metadata')).toContainText('2400 × 1350 px')
})

test('a repeated training seed does not create a confidence interval', async ({ page, pair }) => {
  expect(pair.augment.id).not.toBe(pair.baseline.id)
  await page.goto('/#/plots')
  await page.locator('#plot-grouped').check()
  await page.locator('#plot-combine').click()
  await page.locator('[data-interval=ci95]').click()
  await expect(page.locator('.plot-interval')).toHaveText('—', { timeout: 15000 })
  await expect(page.locator('.plot-view .notice')).toContainText('训练种子重复')
})
