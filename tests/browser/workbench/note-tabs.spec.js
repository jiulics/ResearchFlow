import { test, expect, paperFile } from './research-fixtures.js'

const draft = (page) => page.getByLabel('批注草稿')
const add = (page) => page.getByRole('button', { name: '添加批注', exact: true })
async function choose(page, name) {
  const span = page.locator('.rf-text span').filter({ hasText: name })
  await span.selectText()
  await span.dispatchEvent('keyup', { key: 'Shift' })
}

test('同篇论文在两个窗口各自暂存，切换另一篇和返回后保留自己的草稿', async ({
  page,
  reader,
  paper,
  title,
}) => {
  await expect(reader.locator('.rf-text')).toContainText('Introduction')
  const original = page.url()
  await choose(page, 'Introduction')
  await draft(page).fill('窗口一的草稿')
  const other = await page.context().newPage()
  const upload = await page.request.post('/api/papers/import', {
    multipart: { file: paperFile(title + ' Other', 'sibling') },
  })
  expect(upload.ok()).toBe(true)
  const sibling = await upload.json()
  try {
    await other.goto(original)
    await expect(draft(other)).toHaveValue('')
    await draft(other).fill('第二个窗口')
    await page.goto('/#/reader/' + sibling.id)
    await expect(reader.locator('.rf-text')).toContainText('sibling')
    await expect(draft(page)).toHaveValue('')
    await draft(page).fill('另一篇论文')
    await other.reload()
    await expect(draft(other)).toHaveValue('第二个窗口')
    await add(other).click()
    await expect(other.locator('[data-mark]')).toContainText('第二个窗口')
    await page.goto(original)
    await expect(draft(page)).toHaveValue('窗口一的草稿')
    await expect(page.locator('.mark-index blockquote')).toHaveText('Introduction')
    await add(page).click()
    await expect(page.locator('[data-mark]')).toHaveCount(2)
    const rows = await (await page.request.get('/api/papers/' + paper.id + '/annotations')).json()
    expect(rows.map((r) => [r.text, r.quote])).toEqual([
      ['第二个窗口', ''],
      ['窗口一的草稿', 'Introduction'],
    ])
    await page.goto('/#/reader/' + sibling.id)
    await expect(draft(page)).toHaveValue('另一篇论文')
  } finally {
    await other.close()
    await page.request.delete('/api/papers/' + sibling.id)
    await page.request.delete('/api/papers/' + sibling.id + '?permanent=true')
  }
})

test('翻页后旧批注延迟写入不会清空新选区和草稿', async ({ page, reader, paper }) => {
  const target = '/api/papers/' + paper.id + '/annotations'
  let release
  const hold = new Promise((resolve) => {
    release = resolve
  })
  await page.route(
    '**' + target,
    async (route) => {
      await hold
      await route.continue()
    },
    { times: 1 },
  )
  await choose(page, 'Introduction')
  await draft(page).fill('第 1 页')
  const posting = page.waitForRequest('**' + target)
  const response = page.waitForResponse('**' + target)
  try {
    await add(page).click()
    await posting
    await expect(draft(page)).not.toBeEditable()
    await page.getByLabel('下一页').click()
    await expect(reader.locator('.rf-text')).toContainText('Evidence')
    await choose(page, 'Evidence')
    await draft(page).fill('第 2 页')
  } finally {
    release()
  }
  expect((await response).ok()).toBe(true)
  await expect(page.getByText('待保存批注')).toHaveCount(0)
  await expect(draft(page)).toHaveValue('第 2 页')
  await expect(page.locator('.mark-index blockquote')).toHaveText('Evidence')
  await add(page).click()
  await expect(page.locator('[data-mark]')).toContainText('第 2 页')
  const rows = await (await page.request.get(target)).json()
  expect(rows.map((r) => [r.page, r.text, r.quote])).toEqual([
    [1, '第 1 页', 'Introduction'],
    [2, '第 2 页', 'Evidence'],
  ])
})

test('较早页面列表延迟返回不会覆盖已保存的批注', async ({ page, paper }) => {
  let release
  const gate = new Promise((resolve) => {
    release = resolve
  })
  const target = '**/api/papers/' + paper.id + '/annotations?version_id=*'
  let received
  const snapshot = new Promise((resolve) => {
    received = resolve
  })
  await page.route(
    target,
    async (route) => {
      const stale = await route.fetch()
      received()
      await gate
      await route.fulfill({ response: stale })
    },
    { times: 1 },
  )
  try {
    await page.goto('/#/reader/' + paper.id)
    await snapshot
    await page.getByPlaceholder(/记录阅读想法/).fill('刚刚保存的批注')
    await add(page).click()
    await expect(page.locator('[data-mark]')).toContainText('刚刚保存的批注')
  } finally {
    release()
  }
  await page.waitForLoadState('networkidle')
  await expect(page.locator('[data-mark]')).toContainText('刚刚保存的批注')
})
