import { readFile } from 'node:fs/promises'
import { expect } from '@playwright/test'

const button = (page, name) => page.getByRole('button', { name, exact: true })
const count = (page, n) => expect(page.locator('.paper-export small')).toHaveText(n + ' 篇文献')

export async function selectAcrossPages(page, request, records) {
  const marker = await request.post('/api/tags', { data: { name: 'Checked' } })
  expect(marker.status()).toBe(201)
  const { id } = await marker.json()
  await page.reload({ waitUntil: 'domcontentloaded' })
  await count(page, 1200)
  await button(page, '批量标签').click()
  await button(page, '全选结果').click()
  const batch = page.locator('.batch-tags')
  await expect(batch).toContainText('已选 1200 篇')
  const pager = page.locator('.paper-pager').first()
  const checkbox = page.locator('.paper-list input[type=checkbox]').first()
  await pager.getByText('下一页').click()
  await expect(pager).toContainText('第 2 / 24 页')
  await expect(checkbox).toBeChecked()
  const excluded = await page.locator('[data-paper-id] .reference-title').first().textContent()
  await checkbox.uncheck()
  await pager.getByText('上一页').click()
  await expect(pager).toContainText('第 1 / 24 页')
  await expect(checkbox).toBeChecked()
  await expect(batch).toContainText('已选 1199 篇')
  await page.getByLabel('批量选择标签').selectOption(String(id))
  page.once('dialog', (d) => d.accept())
  await button(page, '添加标签').click()
  await expect(batch).toContainText('已更新 1199 篇文献')
  await page.locator('#paper-search').fill('Checked')
  await count(page, 1199)

  await page.getByLabel('书目格式').selectOption('json')
  const response = page.waitForResponse(
    (r) => new URL(r.url()).pathname === '/api/bibliography/export',
  )
  const download = page.waitForEvent('download')
  await button(page, '导出书目').click()
  const data = JSON.parse(await readFile(await (await download).path(), 'utf8'))
  expect((await response).request().method()).toBe('POST')
  expect(data.map((item) => item.DOI).sort()).toEqual(
    records
      .filter((item) => item.title !== excluded)
      .map((item) => item.DOI)
      .sort(),
  )
  expect(data.every((item) => item.keyword.split(', ').includes('Checked'))).toBe(true)
}

export async function verifyLatestSearch(page) {
  const path = '**/api/papers/search'
  const search = page.locator('#paper-search')
  const stale = 'visual cohort-03'
  let release
  const held = new Promise((resolve) => {
    release = resolve
  })
  await page.route(path, async (route) => {
    if (route.request().postDataJSON().filters.search === stale) await held
    await route.continue()
  })
  const matches = (r) =>
    new URL(r.url()).pathname === '/api/papers/search' && r.postDataJSON().filters.search === stale
  const started = page.waitForRequest(matches)
  const finished = page.waitForResponse((r) => matches(r.request()))
  try {
    await button(page, '批量标签').click()
    await page.locator('.paper-list input[type=checkbox]').first().check()
    await expect(page.locator('.batch-tags')).toContainText('已选 1 篇')
    await search.fill(stale)
    await started
    await expect(button(page, '全选结果')).toBeDisabled()
    await search.fill('Even Triad')
    await count(page, 200)
    await expect(page.locator('.batch-tags')).toContainText('已选 0 篇')
  } finally {
    release()
    await (await finished).finished()
    await page.unroute(path)
  }
  await button(page, '结束选择').click()
  await count(page, 200)
  await expect(page.locator('[data-paper-id]')).toHaveCount(50)
}

export async function openOutsideFirstPage(page) {
  await page.goto('/#/library?paper=1', { waitUntil: 'domcontentloaded' })
  const dialog = page.getByRole('dialog', { name: '文献详情' })
  await expect(dialog).toContainText('Synthetic study 0000')
  await dialog.getByText('笔记', { exact: true }).click()
  await expect(dialog).toContainText('手工笔记 0000')
  await dialog.getByLabel('关闭').click()
  await expect(page.locator('[data-paper-id="1"]')).toHaveCount(0)
  await page.locator('#paper-search').fill('archive/0000')
  await count(page, 1)
  await page.getByLabel('编辑文献').click()
  await expect(page.getByLabel('摘要')).toHaveValue(/^Synthetic visual/)
  await button(page, '取消').click()
}

export async function verifyFilteredImport(page) {
  await page.locator('#paper-search').fill('')
  await count(page, 1200)
  await page.locator('#paper-filters').click()
  const dialog = page.getByRole('dialog')
  for (const tag of ['Even', 'Triad'])
    await dialog.getByRole('checkbox', { name: tag, exact: true }).check()
  await button(page, '查看 200 篇').click()
  await count(page, 200)
  await page.locator('#new-paper').click()
  await expect(
    dialog.locator('.relation-picker').filter({ hasText: '标签' }).locator('summary'),
  ).toContainText('标签 · 2')
  await button(page, '取消').click()
  await page.locator('#import-papers').click()
  await dialog.getByText('导入标签 · 2').click()
  for (const tag of ['Even', 'Triad'])
    await expect(dialog.getByRole('checkbox', { name: tag, exact: true })).toBeChecked()
  const title = 'Manual and source tags'
  await page.locator('[name=papers]').setInputFiles({
    name: 'one.json',
    mimeType: 'application/json',
    buffer: Buffer.from(JSON.stringify([{ title, keyword: '源标签' }])),
  })
  await button(page, '开始导入').click()
  await count(page, 201)
  const first = page.locator('[data-paper-id]').first()
  await expect(first).toContainText(title)
  await expect(first).toContainText('源标签')
}

export async function verifyMergeAcrossPages(page, request) {
  const copy = await request.post('/api/papers', {
    data: { title: 'Synthetic study 0000', notes: 'Second record' },
  })
  expect(copy.status()).toBe(201)
  const other = await copy.json()
  await page.locator('[data-view=all]').click()
  await count(page, 1202)
  await expect(page.locator('[data-paper-id="1"]')).toHaveCount(0)
  await button(page, '查找相似文献').click()
  const dialog = page.getByRole('dialog', { name: '相似文献' })
  const original = dialog.locator('article').filter({ hasText: '#1 ·' })
  await expect(original).toContainText('手工笔记 0000')
  page.once('dialog', (d) => d.accept())
  await original.getByText('保留此条并合并').click()
  await expect(dialog.getByRole('status')).toContainText('已合并')
  await count(page, 1201)
  await dialog.getByLabel('关闭').click()
  await page.locator('[data-view=trash]').click()
  await count(page, 1)
  const archived = page.locator('[data-paper-id="' + other.id + '"]')
  await archived.getByText('撤销合并').click()
  await count(page, 0)
  await page.locator('[data-view=all]').click()
  await count(page, 1202)
}
