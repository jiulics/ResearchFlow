import { test as base, expect, paperFile } from './research-fixtures.js'

const test = base.extend({
  pair: async ({ page, title }, use) => {
    const records = []
    try {
      for (const name of ['orchard', 'baseline']) {
        const file = paperFile(title + ' ' + name, name)
        const res = await page.request.post('/api/papers/import', { multipart: { file } })
        expect(res.ok()).toBe(true)
        records.push(await res.json())
      }
      await page.goto('/#/library', { waitUntil: 'domcontentloaded' })
      await page.getByPlaceholder('搜索标题、作者、DOI、标签或文件名').fill(title)
      await expect(page.locator('[data-paper-id]')).toHaveCount(2)
      await page.getByRole('link', { name: '全文检索' }).click()
      await expect(page.locator('.text-cache')).toContainText('2 篇 PDF')
      await use(records)
    } finally {
      for (const { id } of records) {
        await page.request.delete('/api/papers/' + id)
        await page.request.delete('/api/papers/' + id + '?permanent=true')
      }
    }
  },
})

const button = (page, name) => page.getByRole('button', { name, exact: true })

test('extract filtered PDFs, search English phrases and return to the highlighted source page', async ({
  page,
  pair,
  title,
}, info) => {
  const cache = page.locator('.text-cache')
  await expect(cache).toContainText('0 / 6 页')
  await page.getByLabel('查找论文正文').fill('evidence')
  await button(page, '提取并检索').click()
  await expect(cache).toContainText('6 / 6 页')
  await expect(page.locator('.text-library')).toContainText('本轮提取完成')
  await expect(cache).toContainText('2 页无文字')
  const entries = page.locator('.text-match')
  await expect(entries).toHaveCount(2)
  await expect(entries.first().locator('mark')).toHaveText('Evidence')
  await page.screenshot({ path: info.outputPath('fulltext.png') })
  await entries.filter({ hasText: 'orchard' }).click()
  await expect(page).toHaveURL(
    new RegExp(
      '/reader/' + pair[0].id + '\\?version=' + pair[0].version_id + '&page=2&find=evidence',
    ),
  )
  await expect(page.getByRole('img', { name: 'PDF 第 2 页' })).toBeVisible()
  await expect(page.locator('.pdf-sheet .is-target')).toBeVisible()
  await expect(page.getByPlaceholder('搜索全文')).toHaveValue('evidence')
  await page.goBack()
  await expect(entries).toHaveCount(2)
  await expect(page.getByLabel('查找论文正文')).toHaveValue('evidence')
  await page.getByRole('link', { name: '返回文献中心' }).click()
  await expect(page.getByPlaceholder('搜索标题、作者、DOI、标签或文件名')).toHaveValue(title)
})

test('pause after one PDF, continue on a phone, and include OCR corrections', async ({
  page,
  pair,
}, info) => {
  await page.setViewportSize({ width: 390, height: 844 })
  let release
  const pending = new Promise((resolve) => {
    release = resolve
  })
  let batches = 0
  await page.route('**/api/papers/fulltext/cache', async (route) => {
    if (++batches === 1) await pending
    await route.continue()
  })
  const start = page.waitForRequest('**/api/papers/fulltext/cache')
  await button(page, '提取正文').click()
  await start
  await button(page, '暂停提取').click()
  release()
  await expect(page.getByRole('status').filter({ hasText: '已暂停' })).toBeVisible()
  await expect(page.locator('.text-cache')).toContainText('3 / 6 页')
  expect(batches).toBe(1)
  await button(page, '提取正文').click()
  await expect(page.locator('.text-cache')).toContainText('6 / 6 页')
  expect(batches).toBe(2)
  const paper = pair[0]
  const updated = await page.request.put(
    '/api/reading/' + paper.id + '/' + paper.version_id + '/pages/3',
    { data: { body: '测试识别文本，训练 统计。' } },
  )
  expect(updated.ok()).toBe(true)
  await page.getByLabel('查找论文正文').fill('训练统计')
  await button(page, '检索正文').click()
  const result = page.locator('.text-match')
  await expect(result).toHaveCount(1)
  await expect(result).toContainText('第 3 页 · OCR')
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  await page.screenshot({ path: info.outputPath('ocr.png') })
  await result.click()
  await expect(page.getByLabel('页码')).toHaveValue('3')
  await expect(page.locator('.reader-side')).toContainText('已定位到页面')
  await expect(page.locator('.pdf-sheet .is-target')).toHaveCount(0)
})
