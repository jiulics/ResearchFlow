import { readFile } from 'node:fs/promises'
import { test, expect } from './fixtures.js'

const endpoint = '/api/plots/styles'

test('命名样式更改出版外观并保持实验统计设置，导出的 SVG 与预览相同', async ({
  page,
  pair,
  request,
}) => {
  expect(pair.augment.id).not.toBe(pair.baseline.id)
  const button = (name) => page.getByRole('button', { name, exact: true })
  const styles = page.getByRole('region', { name: '出版样式' })
  const name = styles.getByLabel('样式名称')
  const selected = styles.getByLabel('已存出版样式')
  const font = page.getByLabel('中英文字体组合')
  const created = new Set()
  page.on('response', (res) => {
    if (res.url().endsWith(endpoint) && res.status() === 201)
      created.add(res.json().then((entry) => entry.id))
  })

  try {
    await page.goto('/#/plots')
    await button('单栏 · 3.5 in').click()
    await font.selectOption('serif')
    await name.fill('Narrow')
    await button('保存当前样式').click()
    await expect(styles).toContainText('已保存「Narrow」')
    await page.reload()
    await expect(selected.locator('option:checked')).toHaveText('Narrow')
    await button('双栏 · 7 in').click()
    await button('柱状图').click()
    await page.locator('#plot-summary').selectOption('mean')
    await page.locator('#plot-grouped').check()
    await page.locator('[data-interval="sem"]').click()
    await page.locator('#plot-normalize').check()
    await page.locator('#plot-smoothing').fill('3')
    await page.locator('[name="plot-title"]').fill('Keep this title')
    await button('应用样式').click()
    await expect(styles).toContainText('已应用「Narrow」')
    await expect(font).toHaveValue('serif')
    await expect(button('柱状图')).toHaveAttribute('aria-pressed', 'true')
    await expect(page.locator('#plot-summary')).toHaveValue('mean')
    await expect(page.locator('#plot-grouped')).toBeChecked()
    await expect(page.locator('#plot-normalize')).toBeChecked()
    await expect(page.locator('#plot-smoothing')).toHaveValue('3')
    await expect(page.locator('[name="plot-title"]')).toHaveValue('Keep this title')
    await expect(page.locator('.figure-metadata')).toContainText('1050 × 780 px', {
      timeout: 15000,
    })
    await expect(page.locator('.figure-metadata')).toContainText('均值标准误')
    await expect(page.locator('#plot-fonts')).toContainText(
      /Times New Roman|Liberation Serif|DejaVu Serif/,
    )
    const preview = await page.locator('#plot-preview').getAttribute('src')
    const download = page.waitForEvent('download')
    await page.locator('#plot-export').click()
    const svg = await readFile(await (await download).path())
    expect(svg.equals(Buffer.from(preview.split(',')[1], 'base64'))).toBeTruthy()

    await button('演示 · 8 in').click()
    await name.fill('Slides')
    await button('另存新样式').click()
    await expect(selected.locator('option')).toHaveCount(2)
    await name.fill('Talk')
    await button('重命名').click()
    await expect(selected.locator('option:checked')).toHaveText('Talk')
    await font.selectOption('sans')
    page.once('dialog', (dialog) => dialog.accept())
    await button('更新外观').click()
    await expect(styles.locator('.preset-card')).toContainText('无衬线')
    await page.setViewportSize({ width: 390, height: 844 })
    expect(await styles.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
    page.once('dialog', (dialog) => dialog.accept())
    await button('删除样式').click()
    await expect(selected.locator('option')).toHaveCount(1)
    await expect(selected.locator('option:checked')).toHaveText('Narrow')
  } finally {
    for (const id of await Promise.all(created)) {
      const response = await request.delete(endpoint + '/' + id)
      expect([204, 404]).toContain(response.status())
    }
  }
})
