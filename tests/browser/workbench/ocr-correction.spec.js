import { test, expect, button } from './translation-fixtures.js'

const panel = (page) => page.getByRole('region', { name: '本页文字' })
const draft = (page) => panel(page).getByLabel('文字草稿')
const saved = (page) => panel(page).locator('.rf-text-body')
const action = (page, name) => button(panel(page), name).click()

async function decide(page, name, accept) {
  page.once('dialog', (dialog) => (accept ? dialog.accept() : dialog.dismiss()))
  await action(page, name)
}

async function open(page, number = 1) {
  const input = page.getByLabel('页码', { exact: true })
  await input.fill(String(number))
  await input.press('Enter')
  await button(page, '文字').click()
  await expect(panel(page)).toContainText('第 ' + number + ' 页')
}

async function endpoint(page, paper, number = 1) {
  const info = await (await page.request.get('/api/papers/' + paper.id)).json()
  return '/api/reading/' + info.id + '/' + info.version_id + '/pages/' + number
}

test('type, restore and undo a blank scan at 390px', async ({ page, reader, paper }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const target = await endpoint(page, paper, 3)
  await open(page, 3)
  await expect(reader.locator('.rf-text span')).toHaveCount(0)
  await action(page, '录入文字')
  const entry = '手录扫描原文\n合成曲线 mAP50-95'
  await draft(page).fill(entry)
  await page.getByLabel('上一页').click()
  await expect(saved(page)).toContainText('Evidence')
  const position = async () =>
    (await (await page.request.get('/api/papers/' + paper.id)).json()).page
  await expect.poll(position).toBe(2)
  await page.reload()
  await expect(page.getByLabel('页码', { exact: true })).toHaveValue('2')
  await button(page, '文字').click()
  await action(page, '第 3 页')
  await expect(draft(page)).toHaveValue(entry)
  await expect.poll(position).toBe(3)
  await page.reload()
  await button(page, '文字').click()
  await expect(draft(page)).toHaveValue(entry)
  await action(page, '保存文字')
  await expect(saved(page)).toHaveText(entry)
  expect(await panel(page).evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
  expect(await (await page.request.get(target)).json()).toEqual({ body: entry, ocr: 1 })
  await button(page, '搜索').click()
  await page.getByPlaceholder('搜索全文').fill('手录扫描原文')
  await button(page, '查找').click()
  await expect(page.getByRole('button', { name: /P\.3 / })).toBeVisible()
  await button(page, '文字').click()
  await decide(page, '恢复 PDF 文字层', false)
  await expect(saved(page)).toHaveText(entry)
  await decide(page, '恢复 PDF 文字层', true)
  await expect(saved(page)).toContainText('扫描页')
  expect(await (await page.request.get(target)).json()).toEqual({ body: '', ocr: 0 })
  await decide(page, '撤销上次修改', true)
  await expect(saved(page)).toHaveText(entry)
  await expect(button(page, '撤销上次修改')).toHaveCount(0)
})

test('resolve stale edits before saving or restoring', async ({ page, reader, paper }) => {
  await open(page)
  const target = await endpoint(page, paper)
  await expect(saved(page)).toContainText('Introduction')
  await action(page, '校订文字')
  await draft(page).fill('本窗口草稿')
  const second = await page.request.put(target, { data: { body: '另一个窗口先保存的文字' } })
  expect(second.ok()).toBe(true)
  await action(page, '保存文字')
  await expect(panel(page).getByRole('alert')).toContainText('草稿已保留')
  await expect(panel(page).getByLabel('最新文字')).toHaveValue('另一个窗口先保存的文字')
  await expect(draft(page)).toHaveValue('本窗口草稿')
  await expect(draft(page)).not.toBeEditable()
  await expect(button(page, '保存文字')).toBeDisabled()
  await action(page, '用草稿继续校订')
  await draft(page).fill('合并两个窗口的内容')
  await action(page, '保存文字')
  await expect(saved(page)).toHaveText('合并两个窗口的内容')
  expect((await page.request.put(target, { data: { body: '保存后又有新内容' } })).ok()).toBe(true)
  await decide(page, '恢复 PDF 文字层', true)
  await expect(saved(page)).toHaveText('保存后又有新内容')
  await expect(panel(page).getByRole('alert')).toContainText('本页文字已更新')
  await expect(button(page, '撤销上次修改')).toHaveCount(0)
  await decide(page, '恢复 PDF 文字层', true)
  await expect(saved(page)).toContainText('Introduction')
  await expect(reader.locator('.rf-text')).toContainText('Introduction')
})

test('late OCR preserves a different page draft', async ({ page, reader, paper }) => {
  test.setTimeout(120000)
  const target = await endpoint(page, paper, 3)
  await open(page, 3)
  await expect(reader.locator('.rf-text span')).toHaveCount(0)
  let release
  const gate = new Promise((resolve) => {
    release = resolve
  })
  await page.route('**' + target, async (route) => {
    await gate
    await route.continue()
  })
  const written = page.waitForResponse(
    (response) => response.url().endsWith(target) && response.request().method() === 'PUT',
    { timeout: 90000 },
  )
  try {
    await action(page, '本地 OCR · 中英文')
    await page.getByLabel('上一页').click()
    await action(page, '校订文字')
    await draft(page).fill('第二页暂存的新内容')
  } finally {
    release()
  }
  const response = await written
  expect(response.ok()).toBe(true)
  expect(response.request().postDataJSON().expected_revision).toMatch(/^[a-f0-9]{64}$/)
  await expect(draft(page)).toHaveValue('第二页暂存的新内容')
  await page.getByLabel('下一页').click()
  await expect(saved(page)).toContainText(/SYNTHETIC|RESEARCH/i)
  await action(page, '第 2 页')
  await expect(draft(page)).toHaveValue('第二页暂存的新内容')
})

test('source edits keep old translation drafts', async ({ page, translation }) => {
  await translation.open()
  await expect(translation.field).toHaveValue(/Introduction/)
  await translation.field.fill('原翻译中的手工修改')
  await button(page, '文字').click()
  await action(page, '校订文字')
  await draft(page).fill('Corrected synthetic introduction')
  await action(page, '保存文字')
  await expect(saved(page)).toHaveText('Corrected synthetic introduction')
  await button(page, '对照翻译').click()
  await expect(page.getByLabel('待核对的旧草稿')).toHaveValue('原翻译中的手工修改')
  await expect(page.getByText(/识别原文已更新/)).toBeVisible()
  await expect(translation.field).not.toBeEditable()
  await button(page, '问答').click()
  await expect(page.getByRole('region', { name: '选段问答' })).toContainText(
    'Corrected synthetic introduction',
  )
})

test('rescanning a corrected page only drafts text', async ({ page, reader, paper }) => {
  test.setTimeout(120000)
  const target = await endpoint(page, paper, 3)
  const original = '已经逐字核对的内容'
  expect((await page.request.put(target, { data: { body: original } })).ok()).toBe(true)
  await open(page, 3)
  await expect(reader.locator('.rf-text span')).toHaveCount(0)
  await expect(saved(page)).toHaveText(original)
  await action(page, '本地 OCR · 中英文')
  await expect(draft(page)).toHaveValue(/SYNTHETIC|RESEARCH/i, { timeout: 90000 })
  expect((await (await page.request.get(target)).json()).body).toBe(original)
  await panel(page).getByText('对照已保存文字').click()
  await expect(panel(page).getByLabel('已保存文字')).toHaveValue(original)
  await decide(page, '丢弃草稿', false)
  await expect(draft(page)).toHaveValue(/SYNTHETIC|RESEARCH/i)
  await action(page, '保存文字')
  await expect(saved(page)).toContainText(/SYNTHETIC|RESEARCH/i)
  await decide(page, '撤销上次修改', true)
  await expect(saved(page)).toHaveText(original)
})

test('batch OCR keeps a draft across pages', async ({ page, reader, paper }) => {
  test.setTimeout(120000)
  const target = await endpoint(page, paper, 3)
  await open(page, 3)
  await expect(saved(page)).toContainText('扫描页')
  await panel(page).getByText('批量识别扫描页').click()
  await page.route(
    '**' + target + '?editing=true',
    async (route) => {
      await expect(button(page, '本地 OCR · 中英文')).toBeDisabled()
      await action(page, '录入文字')
      await draft(page).fill('识别过程中手工录入')
      await page.getByLabel('上一页').click()
      await route.continue()
    },
    { times: 1 },
  )
  await action(page, '开始识别')
  await expect(panel(page)).toContainText('识别完成', { timeout: 90000 })
  await expect(reader.locator('.rf-text')).toContainText('Evidence')
  await action(page, '第 3 页')
  await expect(draft(page)).toHaveValue('识别过程中手工录入')
  expect((await (await page.request.get(target)).json()).body).toBe('')
})
