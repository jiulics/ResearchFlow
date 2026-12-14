import { test, expect } from '@playwright/test'
import { readFile } from 'node:fs/promises'
import { exampleFile, sha256 } from '../shared/examples.js'

for (const width of [320, 390, 768, 1024, 1440]) {
  test(`switch languages and trace both reading notes offline at ${width}px`, async ({
    page,
    baseURL,
  }) => {
    const requests = []
    const errors = []
    page.on('pageerror', (e) => errors.push(e.message))
    page.on('request', (request) => {
      const url = new URL(request.url())
      if (url.origin !== baseURL || url.pathname.startsWith('/api/')) requests.push(url.href)
    })
    await page.setViewportSize({ width, height: 844 })
    await page.goto('/')
    const epoch = page.locator('#epoch')
    await epoch.press('Home')
    await page.getByRole('button', { name: 'Switch to English' }).click()
    await expect(page.locator('html')).toHaveAttribute('lang', 'en')
    await expect(page.locator('h1')).toContainText('Trace every result')
    await expect(page.locator('#source-line')).toHaveText('Row 2')
    await expect(page.locator('#copy')).toHaveText('Copy commands')
    await expect(page.locator('#workflow')).toContainText('require your own model')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width)
    if (width < 720) await page.getByRole('button', { name: 'Navigation menu' }).click()
    await page.getByRole('link', { name: 'Reading', exact: true }).click()
    await expect(page).toHaveURL(/\?lang=en#library$/)
    await expect(page.locator('.library-caption')).toContainText('synthetic')
    await page.locator('#bilingual').click()
    await expect(page.locator('#translation')).toBeHidden()
    await page.locator('#bilingual').click()
    await expect(page.locator('#translation')).toContainText('训练图像')
    for (const [index, name] of ['Augment', 'Baseline'].entries()) {
      const paper = page.locator(`[data-paper="${index}"]`)
      await paper.click()
      await expect(paper).toHaveAttribute('aria-pressed', 'true')
      await expect(page.locator('#page-number')).toHaveText('Page ' + [4, 6][index])
      await expect(page.locator('#linked-value')).toContainText(name)
      await page.locator('#linked-source').click()
      const csv = await readFile(exampleFile(name))
      const row = csv.toString('utf8').split(/\r?\n/)[74]
      await expect(page.locator('#origin')).toHaveText(name + '/results.csv')
      await expect(page.locator('#line')).toContainText(row)
      await expect(page.locator('#location')).toHaveText('Row 75 · Column 2 · Epoch 74')
      await expect(page.locator('#hash')).toHaveText(sha256(csv))
      await page.getByRole('button', { name: 'Close metric source' }).click()
    }
    await page.getByRole('button', { name: '切换到中文' }).click()
    await expect(page.locator('html')).toHaveAttribute('lang', 'zh-CN')
    await expect(page.locator('#page-number')).toHaveText('第 6 页')
    await expect(page.locator('#translation')).toContainText('训练种子')
    await expect(epoch).toHaveValue('1')
    await expect(page.locator('#source-line')).toHaveText('第 2 行')
    await expect(page.locator('#copy')).toHaveText('复制命令')
    expect(requests).toEqual([])
    expect(errors).toEqual([])
  })
}

test('a shared English link opens directly in English', async ({ page }) => {
  await page.goto('/?lang=en#library')
  await expect(page.locator('#library-title')).toContainText('reading note')
  await page.getByRole('button', { name: 'Try demo' }).click()
  await page.getByRole('button', { name: 'Trace Augment' }).click()
  await expect(page.locator('#source-title')).toHaveText('Metric source')
  await expect(page.locator('#save')).toHaveText('Download CSV')
  await expect(page.locator('#location')).toContainText('Row 75')
})
