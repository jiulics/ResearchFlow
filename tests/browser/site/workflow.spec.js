import { expect, test } from '@playwright/test'

for (const width of [320, 390, 768, 1024, 1440]) {
  test('browse real screenshots and switch language at ' + width + 'px', async ({ page }, info) => {
    await page.setViewportSize({ width, height: 960 })
    await page.goto('/#workflow')
    const section = page.locator('#workflow')
    // A short font line box reproduces what Chromium uses on Linux.
    const style = await page.addStyleTag({ content: '.sample-files a { line-height: 1.1 }' })
    for (const [title, file] of [
      ['双语论文', 'bilingual'],
      ['实验简报', 'example'],
    ]) {
      const group = section.getByRole('group', { name: title })
      for (const [label, ext] of [
        ['PDF', 'pdf'],
        ['Word', 'docx'],
      ]) {
        const link = group.getByRole('link', { name: '下载' + title + ' ' + label })
        await expect(link).toHaveAttribute(
          'href',
          'https://github.com/jiulics/ResearchFlow/releases/download/v0.4.0/ResearchFlow-' +
            file +
            '.' +
            ext,
        )
        const box = await link.boundingBox()
        expect(box.height).toBeGreaterThanOrEqual(44)
        expect(box.width).toBeGreaterThanOrEqual(44)
      }
    }
    await style.evaluate((node) => node.remove())
    const image = section.locator('img')
    const caption = section.locator('figcaption')
    const check = async (name, filename, marker) => {
      const control = section.getByRole('button', { name })
      await control.click()
      await expect(control).toHaveAttribute('aria-pressed', 'true')
      await expect(section.locator('[aria-pressed="true"]')).toHaveCount(1)
      await expect(caption).toContainText(marker)
      const url = new URL('./assets/workbench/' + filename + '.png', page.url()).href
      await expect(image).toHaveAttribute('src', url)
      await expect(section.locator('#product-view a')).toHaveJSProperty('href', url)
      await image.scrollIntoViewIfNeeded()
      await image.evaluate((item) => item.decode())
      expect(await image.evaluate((item) => item.naturalWidth)).toBe(1360)
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
        width,
      )
      const box = await control.boundingBox()
      expect(box.width).toBeGreaterThan(44)
      expect(box.x + box.width).toBeLessThanOrEqual(width)
    }
    await check('双语阅读', 'reading', '第 6 段')
    await check('实验对比', 'results', '第 74 轮')
    if ([390, 1440].includes(width))
      await section.screenshot({ path: info.outputPath('cn-' + width + '.png') })
    await check('撰写报告', 'report', '0.1166')
    await page.locator('#language').click()
    await expect(caption).toContainText('Epoch 100')
    await expect(section.getByRole('link', { name: 'Download sample report as PDF' })).toBeVisible()
    await expect(
      section.getByRole('link', { name: 'Download bilingual paper as Word' }),
    ).toBeVisible()
    await expect(image).toHaveAttribute('alt', /a paper reference/)
    await check('Check training results', 'results', 'Epoch 74')
    if ([320, 1024].includes(width))
      await section.screenshot({ path: info.outputPath('en-' + width + '.png') })
    await check('Organize your research', 'reading', 'Paragraph 6')
    await page.locator('#language').click()
    await expect(caption).toContainText('第 6 段')
  })
}
