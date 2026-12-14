import { readFile } from 'node:fs/promises'
import { randomUUID } from 'node:crypto'
import { test, expect } from '@playwright/test'

test('combine paper filters and preserve the same result set in collections, export and bulk tags', async ({
  page,
  request,
}) => {
  const suffix = randomUUID().slice(0, 8)
  const created = []
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  async function create(kind, data) {
    const response = await request.post('/api/' + kind, { data })
    expect(response.status()).toBe(201)
    const { id } = await response.json()
    created.push([kind, id])
    return id
  }
  const locator = (s) => page.locator(s)
  const button = (name) => page.getByRole('button', { name, exact: true })
  const dialog = page.getByRole('dialog')
  const name = 'Review ' + suffix
  try {
    const project = await create('projects', { name: 'Vision ' + suffix })
    const folder = await create('folders', { name: 'Methods ' + suffix })
    const child = await create('folders', { name: 'Papers ' + suffix, parent_id: folder })
    const tags = []
    for (const text of ['first', 'second', 'checked'])
      tags.push(await create('tags', { name: text + suffix }))
    const values = {
      authors: ['Sam Lin', 'Li'],
      year: 2021,
      project_ids: [project],
      folder_ids: [child],
      tag_ids: tags.slice(0, 2),
      status: 'reading',
      notes: 'visual evaluation',
    }
    async function seed(i, override = {}) {
      return create('papers', { ...values, title: suffix + ' Doc ' + i, ...override })
    }
    const accepted = []
    for (let i = 0; i < 50; i++) accepted.push(await seed(i, { year: i === 0 ? 2023 : 2021 }))
    const excluded = [
      { authors: ['Lee'] },
      { year: 2020 },
      { year: 2024 },
      { year: null },
      { status: 'read' },
      { project_ids: [] },
      { folder_ids: [] },
      { tag_ids: [tags[0]] },
      { tag_ids: [tags[1]] },
      { notes: '' },
    ]
    for (const [i, override] of excluded.entries()) await seed('Excluded ' + i, override)

    await page.goto('/#/library')
    await locator('#paper-search').fill(suffix + ' visual')
    await page.getByLabel('排序').selectOption('year')
    await locator('#paper-filters').click()
    await dialog.getByLabel('作者').fill('lIN')
    await dialog.getByLabel('起始年份').fill('2021')
    await dialog.getByLabel('结束年份').fill('2020')
    await dialog.getByLabel('阅读状态').selectOption('reading')
    await dialog.getByLabel('所属项目').selectOption(String(project))
    await dialog.getByLabel('文献文件夹').selectOption(String(folder))
    for (const tag of ['second', 'first'])
      await dialog.getByRole('checkbox', { name: tag + suffix }).check()
    await button('应用筛选').click()
    await expect(dialog.getByRole('alert')).toContainText('起始年份')
    await dialog.getByLabel('结束年份').fill('2023')
    await button('查看 50 篇').click()
    await expect(locator('.paper-export')).toContainText('50 篇文献')
    await expect(locator('[data-paper-id]').first()).toContainText(suffix + ' Doc 0')
    await button('保存当前筛选').click()
    await dialog.getByLabel('智能收藏夹名称').fill(name)
    const saving = page.waitForResponse(
      (r) => r.url().endsWith('/papers/collections') && r.request().method() === 'POST',
    )
    await dialog.locator('button[type=submit]').click()
    const saved = await (await saving).json()
    created.push(['papers/collections', saved.id])
    expect(saved.filters.tags).toEqual(tags.slice(0, 2))
    await button('清空条件').click()
    accepted.push(await seed(50))
    // The saved collection can arrive before the linked folders, projects and tags.
    let resumeTags
    const delayed = new Promise((resolve) => {
      resumeTags = resolve
    })
    await page.route('**/api/tags', async (route) => {
      await delayed
      await route.continue()
    })
    try {
      await page.reload()
      await expect(button(name)).toBeDisabled()
    } finally {
      resumeTags()
    }
    await expect(button(name)).toBeEnabled()
    await page.unroute('**/api/tags')
    await button(name).click()
    await expect(button(name)).toHaveAttribute('aria-pressed', 'true')
    await expect(locator('#paper-search')).toHaveValue(suffix + ' visual')
    await expect(page.getByLabel('排序')).toHaveValue('year')
    await expect(locator('.paper-export')).toContainText('51 篇文献')
    await expect(locator('[data-paper-id]')).toHaveCount(50)
    await page.getByLabel('书目格式').selectOption('json')
    const file = page.waitForEvent('download')
    await button('导出书目').click()
    const bibliography = JSON.parse(await readFile(await (await file).path(), 'utf8'))
    expect(bibliography.map((p) => p.title).sort()).toEqual(
      accepted.map((_, i) => suffix + ' Doc ' + i).sort(),
    )
    await button('批量标签').click()
    await button('全选结果').click()
    await expect(locator('.batch-tags')).toContainText('已选 51 篇')
    await page.getByLabel('批量选择标签').selectOption(String(tags[2]))
    page.once('dialog', (d) => d.accept())
    await button('添加标签').click()
    await expect(locator('.batch-tags')).toContainText('已更新 51 篇文献')
    const changed = await (await request.get('/api/papers?tag_id=' + tags[2])).json()
    expect(changed.map((p) => p.id).sort()).toEqual(accepted.sort())
    await button('移除筛选 # second' + suffix).click()
    await expect(locator('.paper-export')).toContainText('52 篇文献')
    await expect(button(name)).toHaveAttribute('aria-pressed', 'false')
    await page.setViewportSize({ width: 390, height: 820 })
    await locator('#paper-filters').click()
    await expect(dialog.getByLabel('作者')).toHaveValue('lIN')
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBe(0)
    expect(errors).toEqual([])
  } finally {
    for (const [kind, id] of created.reverse()) {
      const url = '/api/' + kind + '/' + id
      await request.delete(url)
      if (['projects', 'papers'].includes(kind)) await request.delete(url + '?permanent=true')
    }
  }
})
