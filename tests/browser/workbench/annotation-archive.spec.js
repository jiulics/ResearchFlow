import { test, expect, paperFile } from './research-fixtures.js'

const button = (scope, name) => scope.getByRole('button', { name, exact: true })
const entries = (page) => page.locator('[data-annotation-id]')
const mark = (page, id) => page.locator('[data-annotation-id="' + id + '"]')
const tagName = (title) => '方法待核 ' + title.slice(-8)

async function post(page, path, body) {
  const response = await page.request.post('/api/' + path, body)
  expect(response.ok()).toBe(true)
  return response.json()
}

test('reader creates a colored label and a copied note returns to an immutable PDF selection', async ({
  page,
  paper,
  title,
}) => {
  const v1 = (await (await page.request.get('/api/papers/' + paper.id)).json()).version_id
  await paper.row.getByRole('link', { name: '阅读' }).click()
  await button(page, '下一页').click()
  const heading = page.locator('.rf-text span').filter({ hasText: 'Evidence' })
  await heading.selectText()
  await heading.dispatchEvent('keyup', { key: 'Shift' })
  await button(page, '高亮').click()
  const entry = page.locator('[data-mark]')
  const key = Number(await entry.getAttribute('data-mark'))
  await entry.locator('summary').click()
  await button(entry, '新建标签').click()
  await entry.getByLabel('标签名称').fill(tagName(title))
  await entry.getByLabel('标签颜色').fill('#009580')
  await button(entry, '创建').click()
  await expect(button(entry, tagName(title))).toHaveAttribute('aria-pressed', 'true')
  await expect(entry.locator('.annotation-chip i')).toHaveCSS(
    'background-color',
    'rgb(0, 149, 128)',
  )
  await button(entry, tagName(title)).click()
  await expect(button(entry, tagName(title))).toHaveAttribute('aria-pressed', 'false')
  await button(entry, tagName(title)).click()
  await expect(button(entry, tagName(title))).toHaveAttribute('aria-pressed', 'true')
  const saved = await page.locator('.pdf-sheet i').getAttribute('style')
  const next = await post(page, 'papers/' + paper.id + '/versions', {
    multipart: { file: paperFile(title, 'v2') },
  })
  await page.goto('/#/reader/' + paper.id + '?version=' + next.version_id)
  await page.getByText('引用其他版本的批注').click()
  await page.getByLabel('来源版本').selectOption(String(v1))
  await button(page, '复制到第 1 页').click()
  await expect(entry).toContainText('Evidence')
  await expect(entry.locator('.annotation-chip')).toHaveText(tagName(title))
  await expect(page.locator('.pdf-sheet i')).toHaveCount(0)
  expect((await page.request.delete('/api/annotations/' + key)).ok()).toBe(true)
  await entry.getByRole('link', { name: /原始出处/ }).click()
  await expect(page.getByLabel('页码', { exact: true })).toHaveValue('2')
  await expect(page.locator('.rf-text')).toContainText('example v1')
  const target = page.locator('.pdf-sheet i.is-target')
  await expect(target).toBeInViewport()
  const snapshot = await target.getAttribute('style')
  for (const style of ['top', 'left', 'width', 'height']) {
    const value = new RegExp(style + ': [^;]+').exec(saved)[0]
    expect(snapshot).toContain(value)
  }
  await expect(entry).toHaveCount(0)
})

test('batch label two papers, search by label and reopen an earlier revision', async ({
  page,
  paper,
  title,
}) => {
  const other = await post(page, 'papers/import', {
    multipart: { file: paperFile(title + ' 另一篇', 'B') },
  })
  const tag = await post(page, 'tags', { data: { name: tagName(title), color: '#009580' } })
  try {
    const payload = {
      page: 2,
      quote: 'Evidence',
      text: '复核原文与图表',
      rects: [[0.07, 0.08, 0.24, 0.05]],
    }
    const early = await post(page, 'papers/' + paper.id + '/annotations', { data: payload })
    await post(page, 'papers/' + other.id + '/annotations', {
      data: { ...payload, kind: 'underline' },
    })
    await post(page, 'papers/' + paper.id + '/versions', {
      multipart: { file: paperFile(title, 'v2') },
    })
    await post(page, 'papers/' + paper.id + '/annotations', {
      data: { text: '新版本批注', kind: 'note' },
    })
    await page.locator('.page-heading').getByRole('link', { name: '批注总览' }).click()
    await expect(entries(page)).toHaveCount(3)
    const query = page.getByLabel('搜索全部批注')
    await query.fill('evidence 复核')
    await button(page, '查找').click()
    await expect(entries(page)).toHaveCount(2)
    await page.getByLabel('全选本页').check()
    await page.getByLabel('选择批注标签').selectOption(String(tag.id))
    await button(page, '添加标签').click()
    await expect(page.locator('.annotation-batch')).toContainText('已为 2 条批注添加')
    await expect(page.locator('.annotation-chip')).toHaveCount(2)
    await query.fill(tagName(title))
    await button(page, '查找').click()
    await button(page, tagName(title)).click()
    await expect(entries(page)).toHaveCount(2)
    await expect(mark(page, early.id)).toContainText('历史版本')
    await mark(page, early.id).getByRole('link', { name: '定位原文' }).click()
    await expect(page.locator('.rf-text')).toContainText('example v1')
    await expect(page.getByLabel('页码', { exact: true })).toHaveValue('2')
    await expect(page.locator('.pdf-sheet i.is-target')).toHaveAttribute(
      'data-annotation',
      String(early.id),
    )
    await expect(page.locator('.mark-entry.target')).toContainText('复核原文')
    await page.reload()
    await expect(page.locator('.pdf-sheet i.is-target')).toBeInViewport()
    await page.goBack()
    await expect(query).toHaveValue(tagName(title))
    await expect(entries(page)).toHaveCount(2)
    await page.setViewportSize({ width: 390, height: 844 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
    await page.getByLabel('全选本页').check()
    await page.getByLabel('选择批注标签').selectOption(String(tag.id))
    await button(page, '移除标签').click()
    await expect(entries(page)).toHaveCount(0)
    await button(page, '清除筛选').click()
    await button(page, '未加标签').click()
    await expect(entries(page)).toHaveCount(3)
  } finally {
    await page.request.delete('/api/tags/' + tag.id)
    await page.request.delete('/api/papers/' + other.id)
    await page.request.delete('/api/papers/' + other.id + '?permanent=true')
  }
})
test('selection survives paging and the pinned batch controls stay below the workspace tabs', async ({
  page,
  paper,
  title,
}) => {
  const tag = await post(page, 'tags', { data: { name: tagName(title) } })
  try {
    const ids = []
    for (let n = 0; n < 31; n++) {
      const saved = await post(page, 'papers/' + paper.id + '/annotations', {
        data: { text: '校对 ' + n },
      })
      ids.push(saved.id)
    }
    await page.goto('/#/annotations?q=' + encodeURIComponent(title))
    await expect(entries(page)).toHaveCount(30)
    await mark(page, ids.at(-1)).getByRole('checkbox').check()
    const next = button(page, '下一页')
    await next.scrollIntoViewIfNeeded()
    const toolbar = page.locator('.annotation-batch')
    const tabs = await page.locator('.tab-strip').boundingBox()
    expect((await toolbar.boundingBox()).y).toBeGreaterThanOrEqual(tabs.y + tabs.height)
    await next.click()
    await expect(entries(page)).toHaveCount(1)
    await mark(page, ids[0]).getByRole('checkbox').check()
    await expect(toolbar).toContainText('已选 2 条')
    await page.getByLabel('选择批注标签').selectOption(String(tag.id))
    await button(page, '添加标签').click()
    await expect(toolbar).toContainText('已为 2 条批注添加')
    await button(page, tagName(title)).click()
    await expect(entries(page)).toHaveCount(2)
    await expect(mark(page, ids[0])).toBeVisible()
    await expect(mark(page, ids.at(-1))).toBeVisible()
  } finally {
    await page.request.delete('/api/tags/' + tag.id)
  }
})
