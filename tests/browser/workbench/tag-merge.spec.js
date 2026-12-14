import { randomUUID } from 'node:crypto'
import { test, expect } from '@playwright/test'

async function fixture(page, request, run) {
  const suffix = randomUUID().slice(0, 8)
  const records = []
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  const button = (name) => page.getByRole('button', { name, exact: true })
  const dialog = page.getByRole('dialog', { name: '合并重复标签' })
  const source = dialog.getByRole('combobox', { name: '来源标签' })
  const target = dialog.getByRole('combobox', { name: '目标标签' })
  const table = dialog.getByRole('table', { name: '标签合并预览' })
  async function create(kind, data) {
    const response = await request.post('/api/' + kind, { data })
    expect(response.status()).toBe(201)
    const item = await response.json()
    records.push([kind, item.id])
    return item
  }
  try {
    const old = await create('tags', { name: '机器学习 ' + suffix })
    const keep = await create('tags', { name: 'ML ' + suffix, color: '#136b52' })
    await run({ old, keep, suffix, dialog, source, target, table, button, create })
    expect(errors).toEqual([])
  } finally {
    for (const [kind, id] of records.reverse()) {
      const url = '/api/' + kind + '/' + id
      await request.delete(url)
      if (kind === 'papers' || kind === 'projects') await request.delete(url + '?permanent=true')
    }
  }
}

test('review tag overlap, update the active collection and preserve a recycled paper', async ({
  page,
  request,
}) => {
  await fixture(
    page,
    request,
    async ({ old, keep, suffix, dialog, source, target, table, button, create }) => {
      const pair = [old.id, keep.id]
      const title = 'Synth ' + suffix
      const filters = { tags: pair, search: suffix, order: 'year', year_from: 2020 }
      const view = await create('papers/collections', { name: '交集 ' + suffix, filters })
      for (const [i, tag_ids] of [pair, [keep.id]].entries())
        await create('papers', { title: title + ' ' + i, year: 2025, tag_ids })
      const trash = await create('papers', { title: title + ' Trash', tag_ids: [old.id] })
      expect((await request.delete('/api/papers/' + trash.id)).ok()).toBe(true)
      const note = await create('documents', { kind: 'note', title, tags: [old.id] })

      await page.goto('/#/library')
      await button(view.name).click()
      await expect(page.locator('.paper-export')).toContainText('1 篇文献')
      await button('合并重复标签').click()
      await expect(button('确认合并')).toBeDisabled()
      await source.selectOption(String(old.id))
      await target.selectOption(String(keep.id))
      await expect(table.getByRole('row').filter({ hasText: '文献' }).locator('td')).toHaveText([
        '2',
        '2',
        '1',
        '3',
      ])
      await expect(dialog).toContainText('回收站资料（文献 1）')
      await expect(dialog).toContainText('同时要求这两个标签')
      await button('交换来源和目标').click()
      await expect(table.getByRole('row').filter({ hasText: '笔记' }).locator('td')).toHaveText([
        '0',
        '1',
        '0',
        '1',
      ])
      await button('取消').click()
      await expect(dialog).toBeHidden()
      await expect(button(old.name)).toBeVisible()
      await button('合并重复标签').click()
      await source.selectOption(String(old.id))
      await target.selectOption(String(keep.id))
      await button('确认合并').click()
      await expect(page.locator('.page-message')).toContainText(
        '已将「' + old.name + '」合并到「' + keep.name + '」',
      )
      await expect(button(old.name)).toHaveCount(0)
      await expect(button(keep.name)).toHaveAttribute('aria-pressed', 'true')
      await expect(button(view.name)).toHaveAttribute('aria-pressed', 'true')
      await expect(page.locator('#paper-search')).toHaveValue(suffix)
      await expect(page.getByLabel('排序')).toHaveValue('year')
      await expect(page.locator('.paper-export')).toContainText('2 篇文献')
      await button('清空条件').click()
      await button(view.name).click()
      await expect(page.locator('.paper-export')).toContainText('2 篇文献')
      await page.reload()
      await expect(button(keep.name)).toHaveAttribute('aria-pressed', 'true')
      const restored = await request.post('/api/papers/' + trash.id + '/restore')
      expect((await restored.json()).tag_ids).toEqual([keep.id])
      const latest = await request.get('/api/documents/' + note.id)
      expect((await latest.json()).tags).toEqual([keep.id])
    },
  )
})

test('mobile review invalidates stale results and requires a second confirmation', async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 390, height: 820 })
  await fixture(
    page,
    request,
    async ({ old, keep, suffix, dialog, source, target, table, button, create }) => {
      await page.goto('/#/library?tag=' + old.id)
      await button('合并重复标签').click()
      await expect(source).toHaveValue(String(old.id))
      await target.selectOption(String(keep.id))
      await expect(table).toBeVisible()
      await create('projects', { name: '新项目 ' + suffix, tag_ids: [old.id] })
      await button('确认合并').click()
      await expect(dialog.getByRole('alert')).toContainText('重新预览')
      await expect(button('确认合并')).toBeDisabled()
      await expect(table).toHaveCount(0)
      await button('重新预览').click()
      await expect(table.getByRole('row').filter({ hasText: '项目' }).locator('td')).toHaveText([
        '1',
        '0',
        '0',
        '1',
      ])
      expect(await dialog.evaluate((element) => element.scrollWidth - element.clientWidth)).toBe(0)
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBe(0)
      await page.setViewportSize({ width: 320, height: 570 })
      await expect(button('确认合并')).toBeInViewport({ ratio: 1 })
      await button('确认合并').click()
      await expect(dialog).toBeHidden()
      await expect(button(keep.name)).toHaveAttribute('aria-pressed', 'true')
    },
  )
})

test('late preview cannot overwrite a newly selected target', async ({ page, request }) => {
  await fixture(page, request, async ({ old, keep, suffix, dialog, target, button, create }) => {
    const latest = await create('tags', { name: '另一个目标 ' + suffix })
    const project = await create('projects', { name: '方向 ' + suffix, tag_ids: [old.id] })
    await page.goto('/#/library?tag=' + old.id)
    await button('合并重复标签').click()
    let resume
    const gate = new Promise((resolve) => {
      resume = resolve
    })
    const pattern = '**/api/tags/merge/preview'
    await page.route(
      pattern,
      async (route) => {
        const response = await route.fetch()
        await gate
        await route.fulfill({ response })
      },
      { times: 1 },
    )
    const waiting = page.waitForRequest(pattern)
    const late = page.waitForResponse(
      (r) => r.url().endsWith('/merge/preview') && r.request().postDataJSON().target_id === keep.id,
    )
    try {
      await target.selectOption(String(keep.id))
      await waiting
      await target.selectOption(String(latest.id))
      await expect(dialog.locator('.tag-impact')).toContainText(latest.name)
    } finally {
      resume()
      await late
    }
    await button('确认合并').click()
    await expect(dialog).toBeHidden()
    const result = await request.get('/api/projects/' + project.id)
    expect((await result.json()).tag_ids).toEqual([latest.id])
  })
})
