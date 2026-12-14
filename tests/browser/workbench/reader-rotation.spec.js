import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { test as base, expect, submitEditor } from './research-fixtures.js'

const button = (target, name) => target.getByRole('button', { name, exact: true })
const test = base.extend({
  journal: async ({ page, title }, use) => {
    const cwd = fileURLToPath(new URL('../../../apps/api/', import.meta.url))
    const args = ['run', '--locked', '--no-sync', 'python', 'tests/reading_fixture.py', title]
    const file = {
      name: 'journal.pdf',
      mimeType: 'application/pdf',
      buffer: execFileSync('uv', args, { cwd, windowsHide: true }),
    }
    await page.goto('/#/library')
    await page.locator('#import-papers').click()
    await page.locator('[name=papers]').setInputFiles(file)
    await submitEditor(page)
    const row = page.locator('[data-paper-id]').filter({ hasText: title })
    const id = Number(await row.getAttribute('data-paper-id'))
    await row.getByRole('link', { name: '阅读' }).click()
    await expect(page.locator('.pdf-sheet .rf-text')).toContainText('Left opening P1')
    await use(id)
  },
})

// Check the real pixels inside a text or highlight box, independent of DOM alignment.
async function ink(region) {
  return region.evaluate((element) => {
    const surface = element.closest('.pdf-sheet').querySelector('canvas')
    const area = element.getBoundingClientRect()
    const sheet = surface.getBoundingClientRect()
    const x = surface.width / sheet.width,
      y = surface.height / sheet.height
    const pixels = surface
      .getContext('2d')
      .getImageData(
        Math.floor((area.left - sheet.left) * x),
        Math.floor((area.top - sheet.top) * y),
        Math.ceil(area.width * x),
        Math.ceil(area.height * y),
      ).data
    let dark = 0
    for (let index = 0; index < pixels.length; index += 4) {
      if (pixels[index + 3] > 150 && pixels[index] < 125 && pixels[index + 1] < 125) dark++
    }
    return (dark * 4) / pixels.length
  })
}

test('rotated and counter-rotated pages align rendered formulae with selections and saved marks', async ({
  page,
  journal,
}) => {
  const input = page.getByLabel('页码', { exact: true })
  for (const pageNumber of [2, 3, 4, 5]) {
    await input.fill(String(pageNumber))
    await input.press('Enter')
    const sheet = page.locator('[data-sheet="' + pageNumber + '"] .pdf-sheet')
    const formula = sheet.locator('.rf-text span').filter({ hasText: 'Result $E=mc^2$ (3).' })
    await expect(formula).toBeVisible()
    expect(
      await ink(formula),
      'text layer projects onto ink on page ' + pageNumber,
    ).toBeGreaterThan(0.025)
    await formula.selectText()
    await formula.dispatchEvent('keyup', { key: 'Shift' })
    await button(page, '高亮').click()
    const mark = sheet.locator('i').first()
    await expect(mark).toBeVisible()
    expect(await ink(mark)).toBeGreaterThan(0.025)
    await button(page, '放大').click()
    await expect(formula).toBeVisible()
    expect(await ink(mark)).toBeGreaterThan(0.025)
    await button(page, '缩小').click()
  }
  const saved = await (await page.request.get('/api/papers/' + journal + '/annotations')).json()
  expect(saved.map((entry) => entry.page)).toEqual([2, 3, 4, 5])
  await page.reload()
  await expect(page.locator('.rf-text')).toContainText('Left opening P5')
  expect(await ink(page.locator('.pdf-sheet i').first())).toBeGreaterThan(0.025)
})

test('search a wrapped passage in a long journal, then navigate an OCR hit without inventing boxes', async ({
  page,
  journal,
}) => {
  await page.getByLabel('阅读模式').selectOption('连续')
  await button(page, '搜索').click()
  const search = page.getByPlaceholder('搜索全文')
  await search.fill('folded validation split P79')
  await button(page, '查找').click()
  await page.getByRole('button', { name: /P\.79 / }).click()
  const sheet = page.locator('[data-sheet="79"] .pdf-sheet')
  const marks = sheet.locator('.is-target')
  await expect(marks).toHaveCount(2)
  await expect(marks.first()).toBeInViewport()
  await expect(sheet.locator('.rf-text')).toContainText('Folded validation')
  expect(await ink(marks.first())).toBeGreaterThan(0.025)
  await expect(page.getByLabel('页码', { exact: true })).toHaveValue('79')
  expect(await page.locator('.pdf-sheet').count()).toBeLessThan(10)
  await button(page, '放大').click()
  await expect(marks.first()).toBeInViewport()
  const info = await (await page.request.get('/api/papers/' + journal)).json()
  const endpoint = '/api/reading/' + journal + '/' + info.version_id + '/pages/6'
  const saved = await page.request.put(endpoint, { data: { body: '图像中的合成\n数据' } })
  expect(saved.ok()).toBe(true)
  await search.fill('合成数据')
  await button(page, '查找').click()
  await page.getByRole('button', { name: /P\.6 / }).click()
  await expect(page.getByLabel('页码', { exact: true })).toHaveValue('6')
  await expect(page.locator('[data-sheet="6"] .pdf-sheet')).toBeInViewport()
  await expect(page.locator('.pdf-sheet .is-target')).toHaveCount(0)
  await expect(page.locator('.reader-side')).toContainText('OCR 文字')
  expect(await (await page.request.get('/api/papers/' + journal + '/annotations')).json()).toEqual(
    [],
  )
})

test('local OCR reads a cropped scan far from the document origin', async ({ page, journal }) => {
  test.setTimeout(120000)
  const input = page.getByLabel('页码', { exact: true })
  await input.fill('6')
  await input.press('Enter')
  await button(page, '文字').click()
  await expect(page.locator('.reader-side .rf-text-body')).toContainText('扫描页')
  await button(page, '本地 OCR · 中英文').click()
  const status = page.locator('.reader-side [role=status]').last()
  await expect(status).toContainText(/已保存|没有识别到文字/, { timeout: 90000 })
  await expect(page.locator('.reader-side .rf-text-body')).toContainText(/SYNTHETIC/i)
  await button(page, '搜索').click()
  await page.getByPlaceholder('搜索全文').fill('synthetic data')
  await button(page, '查找').click()
  await page.getByRole('button', { name: /P\.6 / }).click()
  await expect(page.locator('.reader-side')).toContainText('OCR 文字')
  expect(await (await page.request.get('/api/papers/' + journal + '/annotations')).json()).toEqual(
    [],
  )
})

test('move between matching paragraphs on opposite sides of one sheet', async ({
  page,
  journal,
}) => {
  await button(page, '搜索').click()
  await page.getByPlaceholder('搜索全文').fill('opening P1')
  await button(page, '查找').click()
  await page.getByRole('button', { name: /P\.1 / }).click()
  const mark = page.locator('.pdf-sheet .is-target')
  await expect(mark).toHaveCount(1)
  const left = await mark.boundingBox()
  await button(page, '下一段').click()
  await expect(mark).toHaveAttribute('data-annotation', '-5')
  const right = await mark.boundingBox()
  expect(right.x - left.x).toBeGreaterThan(200)
  expect(await ink(mark)).toBeGreaterThan(0.025)
  await button(page, '上一段').click()
  await expect(mark).toHaveAttribute('data-annotation', '-2')
  await expect(button(page, '上一段')).toBeDisabled()
  expect(await (await page.request.get('/api/papers/' + journal + '/annotations')).json()).toEqual(
    [],
  )
})
