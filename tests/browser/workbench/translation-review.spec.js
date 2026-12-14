import { test, expect, button } from './translation-fixtures.js'
import { paperFile } from './research-fixtures.js'

async function review(page) {
  const panel = page.locator('details.translation-review')
  await panel.locator('summary').click()
  return panel
}

test('a saved scientific discrepancy links to the exact page and can be corrected', async ({
  page,
  translation: t,
}, info) => {
  const source = 'Measurements reached 4.8 GHz at 93.5% [12].'
  const original = await page.request.put(t.path + '/pages/2', { data: { body: source } })
  expect(original.ok()).toBeTruthy()
  await t.seed(2)
  const saved = await (await page.request.get(t.path + '/translations?editing=true')).json()
  const row = saved.find((r) => r.page === 2)
  const edited = await page.request.put(t.path + '/translations/2', {
    data: {
      fingerprint: row.fingerprint,
      expected_revision: row.revision,
      translated: '测量结果为 4.8 MHz，准确率 93.5%。',
    },
  })
  expect(edited.ok()).toBeTruthy()
  await t.open()
  const audit = await review(page)
  await expect(button(page, '标记差异 1')).toBeVisible()
  await button(page, '标记差异 1').click()
  const row2 = audit.getByRole('button', { name: /第 2 页/ })
  await expect(row2).toContainText('4.8 GHz')
  await page.screenshot({ path: info.outputPath('review.png') })
  await row2.click()
  await expect(t.field).toHaveValue(/4.8 MHz/)
  const diff = page.getByRole('region', { name: '本页标记差异' })
  for (const literal of ['4.8 GHz', '4.8 MHz', '[12]']) await expect(diff).toContainText(literal)
  await t.field.fill('测量结果为 4.8 GHz，准确率 93.5% [12]。')
  await expect(diff).toHaveCount(0)
  await button(page, '保存校订').click()
  await expect(page.getByText('已保存校订')).toBeVisible()
  await review(page)
  await expect(button(page, '标记差异 0')).toBeVisible()
})

test('fill only missing and stale translations, preserving prior edits after changing models', async ({
  page,
  translation: t,
}) => {
  await t.open()
  await t.field.fill('第一版校订')
  await button(page, '保存校订').click()
  await expect(page.getByText('已保存校订')).toBeVisible()
  await page.request.put('/api/model', { data: { ...t.model, model: 'new' } })
  await page.reload()
  await button(page, '对照翻译').click()
  const audit = await review(page)
  await expect(button(page, '未译 2')).toBeVisible()
  const request = page.waitForRequest(
    (r) => r.url().endsWith('/translate') && r.method() === 'POST',
  )
  await button(page, '逐段补译缺页').click()
  expect((await request).postDataJSON()).toMatchObject({
    fill_missing: true,
    paragraphs: true,
    all_pages: true,
    refresh: false,
  })
  await expect(button(page, '未译 1')).toBeVisible()
  await expect(t.field).toHaveValue('第一版校订')
  await button(page, '全部 3').click()
  await audit.getByRole('button', { name: /第 2 页/ }).click()
  await expect(t.field).toHaveValue(/Evidence/)
  await page.request.put(t.path + '/pages/1', { data: { body: 'Changed introduction.' } })
  await review(page)
  await expect(button(page, '原文更新 1')).toBeVisible()
  await button(page, '逐段补译缺页').click()
  await expect(button(page, '原文更新 0')).toBeVisible()
  await button(page, '全部 3').click()
  await audit.getByRole('button', { name: /第 1 页/ }).click()
  await expect(t.field).toHaveValue(/Changed introduction/)
  await review(page)
  await audit.getByRole('button', { name: /第 3 页.*识别或录入/ }).click()
  const textPanel = page.getByRole('region', { name: '本页文字' })
  await expect(textPanel).toContainText('第 3 页')
  await button(textPanel, '录入文字').click()
  await textPanel.getByLabel('文字草稿').fill('Third page in a scan.')
  await button(textPanel, '保存文字').click()
  await expect(textPanel.locator('.rf-text-body')).toContainText('Third page in a scan.')
  await button(page, '对照翻译').click()
  await review(page)
  await button(page, '逐段补译缺页').click()
  await expect(button(page, '未译 0')).toBeVisible()
  await expect(t.field).toHaveValue(/Third page in a scan/)
  await expect(page.getByText('已补译 1 页 · 保留 2 页')).toBeVisible()
})

test('flags swapped measurements by paragraph and selects the corresponding draft text', async ({
  page,
  translation: t,
}) => {
  const body = 'Band A at 4.8 GHz.\n\nBand B at 2.4 GHz.'
  const update = await page.request.put(t.path + '/pages/2', { data: { body } })
  expect(update.ok()).toBe(true)
  await t.seed(2)
  await t.open(t.url + '&page=2')
  await expect(t.field).toHaveValue(/4.8 GHz/)
  const second = '频段 B 的频率为 4.8 GHz。'
  await t.field.fill('频段 A 的频率为 2.4 GHz。\n\n' + second)
  const panel = page.getByRole('region', { name: '本页标记差异' })
  await expect(panel).toContainText('核对本页的 4 项差异')
  await panel.getByRole('button', { name: '第 2 段' }).first().click()
  const range = await t.field.evaluate((el) => el.value.slice(el.selectionStart, el.selectionEnd))
  expect(range).toBe(second)
  await button(page, '保存校订').click()
  await expect(page.getByText('已保存校订')).toBeVisible()
  const list = await review(page)
  await button(page, '标记差异 1').click()
  await expect(list.getByRole('button', { name: /第 2 页/ })).toContainText('第 1 段')
})

test('review of a longer paper paginates on mobile and resets when the language changes', async ({
  page,
  title,
  translation: t,
}, info) => {
  const file = paperFile(title + ' Long paper', 'review', 7)
  const paper = await page.request.post('/api/papers/import', { multipart: { file } })
  expect(paper.status()).toBe(201)
  const { id, version_id } = await paper.json()
  try {
    await t.seed(1, '英文', '/api/reading/' + id + '/' + version_id)
    await page.setViewportSize({ width: 390, height: 844 })
    await t.open('/#/reader/' + id + '?version=' + version_id)
    let panel = await review(page)
    await button(page, '未译 9').click()
    await button(page, '下一组核对页').click()
    await expect(panel.getByText('6–9 / 9')).toBeVisible()
    const last = panel.getByRole('button', { name: /第 9 页/ })
    await last.scrollIntoViewIfNeeded()
    await expect(last).toBeInViewport()
    await page.screenshot({ path: info.outputPath('mobile-review.png') })
    await last.click()
    await expect(page.getByRole('spinbutton').first()).toHaveValue('9')
    await page.getByLabel('目标语言').selectOption('英文')
    await expect(page.locator('details.translation-review summary')).toContainText('1 / 9')
    panel = await review(page)
    await expect(button(page, '未译 8')).toBeVisible()
    await expect(panel.getByText('1–5 / 9')).toBeVisible()
  } finally {
    await page.request.delete('/api/papers/' + id)
    await page.request.delete('/api/papers/' + id + '?permanent=true')
  }
})
