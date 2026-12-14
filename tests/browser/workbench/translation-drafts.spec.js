import { test, expect, button } from './translation-fixtures.js'
import { paperFile } from './research-fixtures.js'

test('unsaved changes follow their page and language, then restore or discard on reload', async ({
  page,
  translation,
}) => {
  const { seed, field, open, path } = translation
  await seed(2)
  await seed(1, '日文')
  await open()
  await expect(field).toHaveValue(/Introduction/)
  const original = await field.inputValue()
  await field.fill('第 1 页中文草稿')
  await page.getByLabel('下一页').click()
  await expect(field).toHaveValue(/Evidence/)
  await field.fill('第 2 页草稿')
  await page.getByLabel('上一页').click()
  await expect(field).toHaveValue('第 1 页中文草稿')
  const language = page.getByLabel('目标语言')
  await language.selectOption('日文')
  await expect(field).toHaveValue(original)
  await field.fill('日本語')
  await language.selectOption('中文')
  await expect(field).toHaveValue('第 1 页中文草稿')
  await page.reload()
  await button(page, '对照翻译').click()
  await expect(field).toHaveValue('第 1 页中文草稿')
  await expect(page.getByText('已恢复本页草稿')).toBeVisible()
  expect((await (await page.request.get(path + '/translations')).json())[0].translated).toBe(
    original,
  )
  page.once('dialog', (dialog) => dialog.accept())
  await button(page, '丢弃草稿').click()
  await expect(field).toHaveValue(original)
  await language.selectOption('日文')
  await expect(field).toHaveValue('日本語')
  await button(page, '保存校订').click()
  await expect(page.getByText('已保存校订')).toBeVisible()
  await language.selectOption('中文')
  await page.getByLabel('下一页').click()
  await expect(field).toHaveValue('第 2 页草稿')
})

test('paragraph corrections stay with their PDF version across navigation', async ({
  page,
  title,
  translation,
}) => {
  const { open, paper, seed, url } = translation
  await open()
  await button(page, '段落精读').click()
  const first = page.getByLabel('校订第 1 段')
  await first.fill('段落草稿')
  await page.goto('/#/library')
  const response = await page.request.post('/api/papers/' + paper.id + '/versions', {
    multipart: { file: paperFile(title, 'second') },
  })
  const second = (await response.json()).version_id
  await seed(1, '中文', '/api/reading/' + paper.id + '/' + second)
  await open('/#/reader/' + paper.id + '?version=' + second)
  await button(page, '段落精读').click()
  await expect(first).toHaveValue(/Introduction/)
  await open(url)
  await button(page, '段落精读').click()
  await expect(first).toHaveValue('段落草稿')
})

test('different papers with identical text retain independent edits and export only saved text', async ({
  page,
  translation,
  title,
}) => {
  const { open, field, path, seed } = translation
  await open()
  await expect(field).toHaveValue(/Introduction/)
  const previous = await field.inputValue()
  await field.fill(previous.replace('Introduction', '第一篇文献的校订'))
  await button(page, '段落精读').click()
  await expect(page.getByLabel('校订第 1 段')).toHaveValue(/第一篇文献的校订/)
  const exported = await page.request.get(path + '/export?format=txt')
  expect(await exported.text()).toContain(previous)
  const article = await page.request.post('/api/papers/import', {
    multipart: { file: paperFile(title + ' B') },
  })
  expect(article.status()).toBe(201)
  const { id, version_id } = await article.json()
  try {
    await seed(1, '中文', '/api/reading/' + id + '/' + version_id)
    const second = '/#/reader/' + id + '?version=' + version_id
    await open(second)
    await expect(field).toHaveValue(previous)
    await field.fill('第二篇文献的校订')
    await open()
    await expect(field).toHaveValue(/第一篇文献的校订/)
    await open(second)
    await expect(field).toHaveValue('第二篇文献的校订')
  } finally {
    await page.request.delete('/api/papers/' + id)
    await page.request.delete('/api/papers/' + id + '?permanent=true')
  }
})

test('a full browser cache preserves the active reader and permits a direct save', async ({
  page,
  translation,
}) => {
  const { open, field, seed } = translation
  await seed(2)
  await open()
  await page.evaluate(() => {
    const original = Storage.prototype.setItem
    Storage.prototype.setItem = function (key, value) {
      if (key.startsWith('rf.draft.translation.'))
        throw new DOMException('Full', 'QuotaExceededError')
      return original.call(this, key, value)
    }
  })
  await field.fill('手动保存草稿')
  const warning = page.getByText(/浏览器无法暂存/)
  await expect(warning).toBeVisible()
  await page.getByLabel('下一页').click()
  await expect(field).toHaveValue(/Evidence/)
  await page.getByLabel('上一页').click()
  await expect(field).toHaveValue('手动保存草稿')
  await expect(warning).toBeVisible()
  await button(page, '保存校订').click()
  await expect(page.getByText('已保存校订')).toBeVisible()
  await page.reload()
  await button(page, '对照翻译').click()
  await expect(field).toHaveValue('手动保存草稿')
})
