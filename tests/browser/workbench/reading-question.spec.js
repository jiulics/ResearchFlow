import { expect, test } from './research-fixtures.js'

const press = (page, name) => page.getByRole('button', { name, exact: true }).click()

test('turn a PDF selection into a report with a link back to its original paragraph', async ({
  page,
  reader,
}, info) => {
  const heading = reader.locator('.rf-text span').filter({ hasText: 'Introduction' })
  await heading.selectText()
  await heading.dispatchEvent('keyup', { key: 'Shift' })
  await press(page, '问答')
  const qa = page.getByRole('region', { name: '选段问答' })
  await expect(qa.getByLabel('勾选第 1 段')).toBeChecked()
  await expect(qa.getByLabel('勾选第 2 段')).not.toBeChecked()
  await expect(qa.getByRole('button', { name: '根据选段回答' })).toBeDisabled()
  await qa.getByRole('button', { name: '定位' }).first().click()
  await expect(reader.locator('.is-target')).toBeVisible()
  const result = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url().endsWith('/api/assistant'),
  )
  await press(page, '保存摘录')
  const record = await (await result).json()
  expect(record.evidence.map((e) => e.text)).toEqual(['Introduction'])
  expect(record.evidence[0].path).toContain('paragraph=1')
  await expect(qa.getByText('摘录已保存')).toBeVisible()
  await page.screenshot({ path: info.outputPath('excerpt.png') })
  await qa.getByRole('link', { name: /在助手中/ }).click()
  await press(page, '转为可编辑报告')
  await expect(page.getByLabel('Markdown 正文')).toHaveValue(/Introduction/)
  const source = page.locator('details').filter({ hasText: '第 1 段' }).last()
  await source.locator('summary').click()
  await source.getByRole('link', { name: /打开来源/ }).click()
  await expect(reader.locator('.is-target')).toBeVisible()
  expect((await page.request.delete('/api/assistant/' + record.id)).ok()).toBe(true)
})

test('a delayed paragraph list cannot restore the old selection on a new page', async ({
  page,
  reader: sheet,
}, info) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await expect(sheet).toBeVisible()
  let release
  const blocked = new Promise((resolve) => {
    release = resolve
  })
  await page.route('**/paragraphs/1', async (route) => {
    await blocked
    await route.continue()
  })
  const loading = page.waitForRequest('**/paragraphs/1')
  await press(page, '问答')
  await loading
  await page.getByLabel('下一页').click()
  const qa = page.getByRole('region', { name: '选段问答' })
  await expect(qa).toContainText('Evidence')
  release()
  await qa.getByLabel('勾选第 2 段').check()
  await expect(qa).toContainText('已选 1 / 8 段')
  await expect(qa).not.toContainText('Introduction')
  await page.screenshot({ path: info.outputPath('narrow.png') })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  await page.getByLabel('下一页').click()
  await expect(qa).toContainText('本地 OCR')
  await expect(qa.getByRole('checkbox')).toHaveCount(0)
})
