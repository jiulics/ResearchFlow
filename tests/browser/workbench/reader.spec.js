import { readFile } from 'node:fs/promises'
import { test, expect } from './research-fixtures.js'

test('page selection, highlight geometry and reading position survive a reload', async ({
  page,
  reader,
}) => {
  await page.getByLabel('下一页').click()
  const heading = reader.locator('.rf-text span').filter({ hasText: 'Evidence' })
  await expect(heading).toBeVisible()
  await heading.selectText()
  await heading.dispatchEvent('keyup', { key: 'Shift' })
  await page.getByRole('button', { name: '高亮' }).click()
  await expect(reader.locator('i')).toBeVisible()
  await page.reload()
  await expect(page.getByLabel('页码')).toHaveValue('2')
  await expect(page.locator('.reader-side .rf-card blockquote')).toHaveText('Evidence')
  await expect(reader.locator('i')).toBeVisible()
  await page.getByLabel('上一页').click()
  await expect(reader.locator('.rf-text')).toContainText('Introduction')
  await expect(reader.locator('i')).toHaveCount(0)
})

test('crop a real rendered PDF region and download a PNG', async ({ page, reader }) => {
  await page.getByRole('button', { name: '截图', exact: true }).click()
  const { x, y } = await reader.boundingBox()
  const pending = page.waitForEvent('download')
  await page.mouse.move(x + 20, y + 30)
  await page.mouse.down()
  await page.mouse.move(x + 260, y + 150, { steps: 8 })
  await page.mouse.up()
  const image = await pending
  expect(image.suggestedFilename()).toMatch(/page-1\.png$/)
  const bytes = await readFile(await image.path())
  expect(bytes.subarray(0, 8).toString('hex')).toBe('89504e470d0a1a0a')
  expect(Math.abs(bytes.readUInt32BE(16) - 240)).toBeLessThan(2)
  expect(Math.abs(bytes.readUInt32BE(20) - 120)).toBeLessThan(2)
})

test('local OCR recognizes a scan and persists the text across reloads', async ({
  page,
  reader,
}) => {
  test.setTimeout(120_000)
  const external = []
  page.on('request', (request) => {
    const url = new URL(request.url())
    if (/^https?:$/.test(url.protocol) && url.hostname !== '127.0.0.1') external.push(url.origin)
  })
  await page.getByLabel('下一页').click()
  await page.getByLabel('下一页').click()
  await expect(page.getByLabel('页码')).toHaveValue('3')
  await expect(reader.locator('.rf-text span')).toHaveCount(0)
  const text = page.locator('.reader-side .rf-text-body')
  const showText = page.getByRole('button', { name: '文字', exact: true })
  await showText.click()
  await expect(text).toContainText('扫描页')
  await page.getByRole('button', { name: /本地 OCR/ }).click()
  await expect(page.locator('.reader-side [role=status]').last()).toContainText('已保存', {
    timeout: 90_000,
  })
  await expect(text).toContainText(/RESEARCH|SYNTHETIC|REPORT/i)
  const recognized = await text.innerText()
  await page.reload()
  await expect(page.getByLabel('页码')).toHaveValue('3')
  await showText.click()
  await expect(text).toHaveText(recognized)
  expect(external).toEqual([])
})
