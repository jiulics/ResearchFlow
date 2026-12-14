import { test, expect, button } from './translation-fixtures.js'

test('two windows can reconcile a stale edit without replacing the first save', async ({
  page,
  translation,
}, info) => {
  const { url, field, open } = translation
  await open()
  await field.fill('左窗口尚未提交的内容')
  const other = await page.context().newPage()
  try {
    await other.goto(url, { waitUntil: 'domcontentloaded' })
    await button(other, '对照翻译').click()
    const right = other.getByLabel('校订译文')
    await expect(right).toHaveValue(/Introduction/)
    await right.fill('右窗口先保存')
    await button(other, '保存校订').click()
    await expect(other.getByText('已保存校订')).toBeVisible()
  } finally {
    await other.close()
  }
  await button(page, '保存校订').click()
  await expect(page.getByRole('alert')).toContainText('译文或翻译设置已更新')
  await expect(field).toHaveValue('左窗口尚未提交的内容')
  await button(page, '刷新并核对').click()
  await expect(field).toHaveValue('右窗口先保存')
  await expect(page.getByLabel('待核对的旧草稿')).toHaveValue('左窗口尚未提交的内容')
  await expect(button(page, '保存校订')).toBeDisabled()
  await page.screenshot({ path: info.outputPath('review-latest.png') })
  await page.setViewportSize({ width: 390, height: 844 })
  await button(page, '用草稿继续校订').scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath('review-narrow.png') })
  await expect(field).not.toBeEditable()
  await button(page, '用草稿继续校订').click()
  await expect(field).toHaveValue('左窗口尚未提交的内容')
  await field.fill('合并两个窗口的修改')
  await button(page, '保存校订').click()
  await expect(page.getByText('已保存校订')).toBeVisible()
  await page.reload()
  await button(page, '对照翻译').click()
  await expect(field).toHaveValue('合并两个窗口的修改')
  await expect(button(page, '丢弃草稿')).toHaveCount(0)
})

test('an OCR replacement quarantines the old source and preserves a readable draft', async ({
  page,
  translation,
}) => {
  const { path, field, open, seed } = translation
  await open()
  await field.fill('旧原文的校订')
  expect(
    (await page.request.put(path + '/pages/1', { data: { body: 'Replacement OCR text' } })).ok(),
  ).toBe(true)
  await button(page, '文字').click()
  await button(page, '对照翻译').click()
  const previous = page.getByLabel('待核对的旧草稿')
  await expect(previous).toHaveValue('旧原文的校订')
  await expect(field).not.toBeEditable()
  await expect(button(page, '用草稿继续校订')).toHaveCount(0)
  await expect(page.getByText(/识别原文已更新/)).toBeVisible()
  await seed(1)
  await page.reload()
  await button(page, '对照翻译').click()
  await expect(field).toHaveValue(/Replacement OCR text/)
  await expect(previous).toHaveValue('旧原文的校订')
  await expect(button(page, '用草稿继续校订')).toHaveCount(0)
  page.once('dialog', (dialog) => dialog.accept())
  await button(page, '丢弃草稿').click()
  await expect(field).toBeEditable()
})

test('a completed save cannot clear edits made on the next page', async ({ page, translation }) => {
  const { path, field, open, seed } = translation
  await seed(2)
  await open()
  await field.fill('第一页校订')
  let resume
  const gate = new Promise((resolve) => {
    resume = resolve
  })
  const target = path + '/translations/1'
  await page.route('**' + target, async (route) => {
    await gate
    await route.continue()
  })
  const submitted = page.waitForRequest((r) => r.url().endsWith(target) && r.method() === 'PUT')
  const saved = page.waitForResponse(
    (r) => r.url().endsWith(target) && r.request().method() === 'PUT',
  )
  try {
    await button(page, '保存校订').click()
    await submitted
    await page.getByLabel('下一页').click()
    await expect(field).toHaveValue(/Evidence/)
    await expect(field).toBeEditable()
    await field.fill('第二页暂存')
  } finally {
    resume()
  }
  expect((await saved).ok()).toBe(true)
  await expect(field).toHaveValue('第二页暂存')
  await page.getByLabel('上一页').click()
  await expect(field).toHaveValue('第一页校订')
  await page.getByLabel('下一页').click()
  await expect(field).toHaveValue('第二页暂存')
  await expect(page.getByText('已保存校订')).toHaveCount(0)
})
