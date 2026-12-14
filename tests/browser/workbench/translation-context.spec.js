import { test, expect, button } from './translation-fixtures.js'

test('project, glossary contents and model select independent drafts', async ({
  page,
  translation,
}) => {
  const { open, paper, model, field } = translation
  const ids = []
  try {
    for (const name of ['项目一', '项目二']) {
      const record = await page.request.post('/api/projects', {
        data: { name, paper_ids: [paper.id] },
      })
      expect(record.ok()).toBe(true)
      ids.push(String((await record.json()).id))
    }
    await open()
    await expect(field).toHaveValue(/Introduction/)
    const original = await field.inputValue()
    await field.fill('通用草稿')
    await page.locator('summary').filter({ hasText: '项目术语' }).click()
    const picker = page.getByLabel('项目术语库')
    await picker.selectOption(ids[0])
    await expect(field).toHaveValue(original)
    await field.fill('仅限项目一')
    await picker.selectOption(ids[1])
    await expect(field).toHaveValue(original)
    await field.fill('仅限项目二')
    await picker.selectOption(ids[0])
    await expect(field).toHaveValue('仅限项目一')
    const glossary = page.getByPlaceholder(/precision/)
    await glossary.fill('Introduction = 前言')
    await button(page, '保存项目术语').click()
    await expect(field).toHaveValue(original)
    await field.fill('新版术语草稿')
    await glossary.fill('')
    await button(page, '保存项目术语').click()
    await expect(field).toHaveValue('仅限项目一')
    await picker.selectOption(ids[1])
    await expect(field).toHaveValue('仅限项目二')
    const update = async (config) => {
      expect((await page.request.put('/api/model', { data: config })).ok()).toBe(true)
      await page.reload()
      await button(page, '对照翻译').click()
    }
    await update({ ...model, model: 'synthetic-2' })
    await expect(field).toHaveValue(original)
    await field.fill('模型二的通用草稿')
    await update(model)
    await expect(field).toHaveValue('通用草稿')
  } finally {
    for (const id of ids) {
      await page.request.delete('/api/projects/' + id)
      await page.request.delete('/api/projects/' + id + '?permanent=true')
    }
  }
})

test('sample drafts are disposable and restoring a library clears previous drafts', async ({
  page,
  translation,
}) => {
  const { open, field } = translation
  await open()
  await field.fill('工作库草稿')
  await page.goto('/#/overview', { waitUntil: 'domcontentloaded' })
  await page.getByRole('link', { name: '体验完整项目' }).click()
  await button(page, '打开临时工作区').click()
  await page.getByRole('link', { name: '从论文开始' }).click()
  const sample = page.locator('.passage.active').getByRole('textbox')
  await expect(sample).toHaveValue(/相同的验证集划分/)
  await sample.fill('示例临时修改')
  await page.reload()
  await expect(sample).toHaveValue('示例临时修改')
  page.once('dialog', (d) => d.accept())
  await button(page, '退出示例').click()
  await expect(button(page, '打开临时工作区')).toBeVisible()
  await open()
  await expect(field).toHaveValue('工作库草稿')
  const backup = await page.request.post('/api/backups')
  expect(backup.ok()).toBe(true)
  const { name } = await backup.json()
  await page.goto('/#/settings')
  const restore = page.locator('.backup-item').filter({ hasText: name })
  page.once('dialog', (d) => d.accept())
  await button(restore, '恢复').click()
  await expect(page.locator('.recovery code')).toHaveText(/^restore-/)
  await open()
  await expect(field).toHaveValue(/Introduction/)
  await expect(button(page, '丢弃草稿')).toHaveCount(0)
})

test('translation requests wait for the existing page corrections before offering refresh', async ({
  page,
  translation,
}) => {
  const { open, path, field } = translation
  const match = (url) => url.pathname === path + '/translations'
  let resume
  const gate = new Promise((resolve) => {
    resume = resolve
  })
  await page.route(match, async (route) => {
    await gate
    await route.continue()
  })
  const pending = page.waitForRequest((request) => match(new URL(request.url())))
  try {
    await open()
    await pending
    await expect(page.getByText(/synthetic · http/)).toBeVisible()
    await expect(button(page, '翻译本页')).toBeDisabled()
  } finally {
    resume()
  }
  await expect(field).toHaveValue(/Introduction/)
  await expect(button(page, '重译本页')).toBeEnabled()
})
