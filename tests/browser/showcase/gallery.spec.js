import { expect, test } from '@playwright/test'

test('capture the three product views from the built-in offline project', async ({
  page,
}, info) => {
  await page.setViewportSize({ width: 1360, height: 1040 })
  const capture = async (name) => {
    await page.mouse.move(1, 1)
    await page.evaluate(() => document.fonts.ready)
    await page.screenshot({ path: info.outputPath(name + '.png'), animations: 'disabled' })
  }
  await page.goto('/#/tour', { waitUntil: 'domcontentloaded' })
  await page.getByRole('button', { name: '打开临时工作区' }).click()
  const bar = page.locator('.example-bar')
  const next = (name) => bar.getByRole('link', { name }).click()

  await page.getByRole('link', { name: '从论文开始' }).click({ timeout: 15000 })
  await expect(page.locator('.pdf-sheet .is-target')).toBeVisible({ timeout: 15000 })
  await expect(page.locator('.passage.active textarea')).toHaveValue(/相同的验证集划分/)
  // Align the previous translation with the top so that both passages are legible.
  await page.locator('.passage.active').evaluate((current) => {
    const panel = current.closest('.reader-side')
    const previous = current.previousElementSibling
    if (panel && previous) {
      panel.scrollTop +=
        previous.getBoundingClientRect().top - panel.getBoundingClientRect().top - 8
    }
  })
  await capture('reading')
  await next('阅读笔记')
  await expect(page.getByLabel('Markdown 正文')).toHaveValue(/训练种子/)
  await next('实验对比')
  await expect(page.locator('#epoch')).toHaveValue('74')
  await expect(page.locator('.chart-panel svg').first()).toBeVisible()
  await expect(page.locator('[data-source-id]').filter({ hasText: '0.7030' })).toBeVisible()
  await capture('results')
  await next('科研绘图')
  await page.getByRole('button', { name: '打开此版本' }).click()
  await expect(page.locator('#plot-preview')).toBeVisible({ timeout: 15_000 })
  await next('核对差值')
  await expect(page.locator('.comparison strong')).toHaveText('0.1166')
  await next('导出报告')
  await expect(page.getByLabel('Markdown 正文')).toHaveValue(/0.1166/)
  await page.getByRole('button', { name: '预览', exact: true }).click()
  const preview = page.locator('.rf-preview')
  await expect(preview.locator('table tbody tr')).toHaveCount(2)
  await preview.locator('img').evaluate((image) => image.decode())
  await capture('report')
})
