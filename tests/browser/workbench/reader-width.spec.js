import { test, expect } from './research-fixtures.js'

const button = (page, name) => page.getByRole('button', { name, exact: true })

async function fits(page, count = 1) {
  await expect(page.locator('.paper-scroll canvas[role=img]')).toHaveCount(count)
  await expect
    .poll(() =>
      page.locator('.paper-scroll').evaluate((el) => {
        const sheets = el.querySelectorAll('.pdf-sheet')
        const style = getComputedStyle(el)
        const space =
          el.clientWidth - parseFloat(style.paddingInlineStart) - parseFloat(style.paddingInlineEnd)
        const occupied = [...sheets].reduce(
          (sum, item) => sum + item.getBoundingClientRect().width,
          0,
        )
        return Math.abs(space - occupied - (sheets.length === 2 ? 12 : 0))
      }),
    )
    .toBeLessThan(1.5)
}

test('fit a paper on a phone, resize and return from manual zoom without losing the selection', async ({
  page,
  paper,
}, info) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await paper.row.getByRole('link', { name: '阅读' }).click()
  const fit = button(page, '适合宽度')
  await expect(fit).toHaveAttribute('aria-pressed', 'true')
  await fits(page)
  const title = page.locator('.rf-text span').filter({ hasText: 'Introduction' })
  await title.selectText()
  await title.dispatchEvent('keyup', { key: 'Shift' })
  await button(page, '高亮').click()
  await expect(page.locator('.pdf-sheet i')).toHaveCount(1)
  await button(page, '放大').click()
  await expect(fit).toHaveAttribute('aria-pressed', 'false')
  await expect
    .poll(() => page.locator('.paper-scroll').evaluate((el) => el.scrollWidth > el.clientWidth))
    .toBe(true)
  await fit.click()
  await fits(page)
  await page.setViewportSize({ width: 320, height: 740 })
  await fits(page)
  await expect(page.locator('.pdf-sheet i')).toBeVisible()
  await expect(title).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
  await page.screenshot({ path: info.outputPath('phone-fit.png') })
})

test('two-page spreads fit the viewport and keep their annotations on a layout change', async ({
  page,
  reader,
}, info) => {
  await expect(reader).toBeVisible()
  const mode = page.getByLabel('阅读模式')
  await mode.selectOption('双页')
  await fits(page, 2)
  await page.setViewportSize({ width: 1160, height: 800 })
  await fits(page, 2)
  const second = page.locator('[data-sheet="2"] .rf-text span').filter({ hasText: 'Evidence' })
  await second.click()
  await second.selectText()
  await second.dispatchEvent('keyup', { key: 'Shift' })
  await button(page, '高亮').click()
  await expect(page.locator('[data-sheet="2"] i')).toHaveCount(1)
  await page.screenshot({ path: info.outputPath('spread-fit.png') })
  await mode.selectOption('单页')
  await fits(page)
  await expect(page.getByLabel('页码')).toHaveValue('2')
  await expect(page.locator('[data-sheet="2"] i')).toHaveCount(1)
  await page.getByLabel('页码').fill('77')
  await page.getByLabel('页码').press('Enter')
  await expect(page.getByLabel('页码')).toHaveValue('2')
})
