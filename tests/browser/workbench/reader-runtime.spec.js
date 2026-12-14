import { expect, test } from './research-fixtures.js'

// Exercise the packaged reader on engines that predate these optional built-ins.
const earlierRuntime =
  [
    'delete Map.prototype.getOrInsertComputed',
    'delete Uint8Array.prototype.toHex',
    'delete Uint8Array.prototype.toBase64',
    'delete Uint8Array.fromBase64',
    'delete Promise.try',
  ].join(';\n') + ';\n'

test('the reader and the PDF worker support earlier WebView2 runtimes', async ({ page, paper }) => {
  let workers = 0
  await page.route('**/assets/pdf.worker*.mjs', async (route) => {
    const response = await route.fetch()
    expect(response.headers()['content-type']).toContain('javascript')
    workers++
    await route.fulfill({ response, body: earlierRuntime + (await response.text()) })
  })
  await page.addInitScript({ content: earlierRuntime })
  await page.goto('/?runtime=compat#/reader/' + paper.id + '?page=2')
  await expect(page.getByRole('img', { name: 'PDF 第 2 页' })).toBeVisible({ timeout: 9000 })
  await expect(page.locator('.pdf-sheet .rf-text')).toContainText('Evidence')
  expect(workers).toBeGreaterThan(0)
})
