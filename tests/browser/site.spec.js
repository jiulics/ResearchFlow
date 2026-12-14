import { test, expect } from '@playwright/test'
import { createHash } from 'node:crypto'
import { readFile } from 'node:fs/promises'

for (const width of [320, 390, 768, 1024, 1440]) {
  test(`public demo shows verifiable CSV records at ${width}px`, async ({ page }) => {
    const errors = []
    page.on('pageerror', e => errors.push(e.message))
    await page.setViewportSize({ width, height: 844 })
    await page.goto('/')
    await expect(page.locator('h1')).toContainText('原始记录')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width)
    await expect(page.locator('a.github')).toHaveAttribute('href', 'https://github.com/jiulics/ResearchFlow')
    await page.getByRole('button', { name: '体验示例' }).click()
    await expect(page.locator('#example')).toBeVisible()
    for (const [index, run] of ['augment', 'baseline'].entries()) {
      await page.locator(`[data-run="${index}"]`).click()
      await page.getByLabel('切换指标').selectOption(String(index))
      const epoch = page.locator('#epoch')
      await epoch.press('Home')
      await epoch.press('ArrowRight')
      await expect(epoch).toHaveValue('2')
      await page.getByRole('button', { name: '查看来源' }).click()
      await expect(page.locator('#source')).toBeVisible()
      await expect(page.locator('#origin')).toContainText(new RegExp(run, 'i'))
      const pending = page.waitForEvent('download')
      await page.locator('#save').click()
      const bytes = await readFile(await (await pending).path())
      const fixture = await readFile(new URL(`../../examples/${run}/results.csv`, import.meta.url))
      expect(bytes.equals(fixture)).toBe(true)
      const lines = bytes.toString('utf8').trimEnd().split(/\r?\n/)
      expect(lines).toHaveLength(101)
      await expect(page.locator('#hash')).toHaveText(createHash('sha256').update(bytes).digest('hex'))
      await expect(page.locator('#line')).toContainText(lines[2])
      await expect(page.locator('#column')).toContainText(lines[0].split(',')[index + 1])
      await page.keyboard.press('Escape')
      await expect(page.locator('#source')).toBeHidden()
    }
    await page.keyboard.press('Escape')
    await expect(page.locator('#example')).toBeHidden()
    expect(errors).toEqual([])
  })
}
