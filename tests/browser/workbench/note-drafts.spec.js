import { test, expect, paperFile } from './research-fixtures.js'

const draft = (page) => page.getByPlaceholder(/记录阅读想法/)
const save = (page) => page.getByRole('button', { name: '添加批注', exact: true })
const current = (page) => page.locator('.reader-side [data-mark]')
const select = async (page, title) => {
  const heading = page.locator('.rf-text span').filter({ hasText: title })
  await heading.selectText()
  await heading.dispatchEvent('keyup', { key: 'Shift' })
}

test('批注草稿随页和原文选区保存，刷新或切换版本后可以继续', async ({
  page,
  reader,
  paper,
  title,
}) => {
  const api = '/api/papers/' + paper.id
  const original = await (await page.request.get(api)).json()
  await select(page, 'Introduction')
  await draft(page).fill('核对研究背景')
  await page.getByLabel('下一页').click()
  await expect(reader.locator('.rf-text')).toContainText('Evidence')
  await expect(draft(page)).toHaveValue('')
  await select(page, 'Evidence')
  await draft(page).fill('复核证据来源')
  await page.reload()
  await expect(draft(page)).toHaveValue('复核证据来源')
  const upload = await page.request.post(api + '/versions', {
    multipart: { file: paperFile(title, 'v2') },
  })
  expect(upload.ok()).toBe(true)
  const base = '/#/reader/' + paper.id
  await page.goto(
    base + '?page=1&version=' + (await (await page.request.get(api)).json()).version_id,
  )
  await expect(reader.locator('.rf-text')).toContainText('example v2')
  await expect(draft(page)).toHaveValue('')
  await page.goto(base + '?page=1&version=' + original.version_id)
  await expect(draft(page)).toHaveValue('核对研究背景')
  await expect(page.locator('.reader-side blockquote')).toHaveText('Introduction')
  await save(page).click()
  await expect(current(page)).toContainText('核对研究背景')
  await expect(reader.locator('i[data-annotation]')).toHaveCount(1)
  await page.getByLabel('下一页').click()
  await expect(draft(page)).toHaveValue('复核证据来源')
  await save(page).click()
  await expect(current(page)).toContainText('复核证据来源')
  const rows = await (
    await page.request.get(api + '/annotations?version_id=' + original.version_id)
  ).json()
  expect(rows.map((row) => [row.page, row.quote, row.version_id])).toEqual([
    [1, 'Introduction', original.version_id],
    [2, 'Evidence', original.version_id],
  ])
  expect(await (await page.request.get(api + '/annotations')).json()).toEqual([])
})

test('保存失败保留带摘录的草稿，再次提交只产生一条记录', async ({ page, reader, paper }) => {
  await select(page, 'Introduction')
  await draft(page).fill('失败不能清空')
  const target = '/api/papers/' + paper.id + '/annotations'
  await page.route(
    '**' + target,
    (route) => route.fulfill({ status: 503, json: { detail: '模拟中断' } }),
    { times: 1 },
  )
  const failed = page.waitForResponse((r) => r.status() === 503)
  await save(page).click()
  await failed
  await expect(draft(page)).toHaveValue('失败不能清空')
  await expect(page.getByRole('alert')).toContainText('模拟中断')
  await save(page).click()
  await expect(current(page)).toContainText('失败不能清空')
  await expect(reader.locator('i[data-annotation]')).toHaveCount(1)
  await page.reload()
  await expect(draft(page)).toHaveValue('')
  expect(await (await page.request.get(target)).json()).toHaveLength(1)
})

test('双页模式从右页键盘选取原文时批注保留右页坐标', async ({ page, reader, paper }) => {
  await expect(reader.locator('.rf-text')).toContainText('Introduction')
  await page.getByLabel('阅读模式').selectOption('双页')
  await expect(page.locator('[data-sheet="2"] .rf-text')).toContainText('Evidence')
  await select(page, 'Evidence')
  await draft(page).fill('右页标记')
  await save(page).click()
  await expect(current(page)).toContainText('右页标记')
  const rows = await (await page.request.get('/api/papers/' + paper.id + '/annotations')).json()
  expect(rows.map((row) => [row.page, row.quote])).toEqual([[2, 'Evidence']])
  await expect(page.locator('[data-sheet="2"] i[data-annotation]')).toHaveCount(1)
})

test('更换选区需明确确认，暂存空间不足时提醒保留草稿', async ({ page, reader, paper }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.evaluate(() => {
    const set = Storage.prototype.setItem
    Storage.prototype.setItem = function (key, value) {
      if (key.includes('rf.draft.annotation.'))
        throw new DOMException('synthetic', 'QuotaExceededError')
      set.call(this, key, value)
    }
  })
  await select(page, 'Introduction')
  await draft(page).fill('选区核对')
  await expect(page.getByRole('alert')).toContainText('暂存空间不足')
  await select(page, 'example v1')
  const quote = page.locator('.mark-index blockquote')
  await expect(quote).toHaveText('Introduction')
  await page.getByRole('button', { name: '改用当前选区' }).click()
  await expect(quote).toContainText('example v1')
  const area = page.locator('.reader-side')
  expect(await area.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
  page.once('dialog', (dialog) => dialog.dismiss())
  await page.locator('.reader-head').getByText('文献中心').click()
  await expect(draft(page)).toHaveValue('选区核对')
  await save(page).click()
  await expect(current(page)).toContainText('选区核对')
  await expect(reader.locator('i[data-annotation]')).toHaveCount(1)
  const rows = await (await page.request.get('/api/papers/' + paper.id + '/annotations')).json()
  expect(rows[0].quote).toContain('example v1')
})
