import { createHash } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import { expect, test } from './research-fixtures.js'

const button = (scope, name) => scope.getByRole('button', { name, exact: typeof name === 'string' })
const historyDialog = (page) => page.getByRole('dialog', { name: '版本历史' })

async function create(page, title, kind, paper) {
  await page.goto(kind === '报告' ? '/#/reports' : '/#/knowledge')
  await button(page, '新建' + kind).click()
  await page.getByPlaceholder('文档标题').fill(title)
  await page.getByLabel('Markdown 正文').fill('## Results\n\nFirst version')
  if (paper) {
    await page.locator('summary').filter({ hasText: '关联文献' }).click()
    await page.getByRole('checkbox', { name: title, exact: true }).check()
  }
  const pending = page.waitForResponse(
    (response) => response.url().endsWith('/api/documents') && response.status() === 201,
  )
  await button(page, '保存' + kind).click()
  const result = await (await pending).json()
  await expect(button(page, /版本历史.*v1/)).toBeVisible()
  return result
}

async function exportRevision(page, format) {
  const view = historyDialog(page)
  await view.getByLabel('历史版本导出格式').selectOption(format)
  const pending = page.waitForEvent('download')
  await button(view, '导出此版本').click()
  const file = await pending
  expect(file.suggestedFilename()).toContain('-v1.' + format)
  return readFile(await file.path())
}

test('preview a report, verify its archive and recover an older revision as a new one', async ({
  page,
  title,
  paper,
}) => {
  const first = await create(page, title, '报告', paper)
  const path = '/api/documents/' + first.id
  const body = page.getByLabel('Markdown 正文')
  await body.fill('Second version')
  await button(page, '保存报告').click()
  await button(page, /版本历史.*v2/).click()
  const view = historyDialog(page)
  await expect(view.locator('article')).toHaveText('Second version')
  const restore = button(view, '恢复为新版本')
  await expect(restore).toBeDisabled()
  await button(view, /^v1/).click()
  await expect(view.locator('article')).toContainText('First version')
  await view.locator('summary').filter({ hasText: '资料快照' }).click()
  await expect(view.getByText('文献 · ' + title)).toBeVisible()
  const archive = await exportRevision(page, 'json')
  const hash = createHash('sha256').update(archive).digest('hex')
  await expect(view.getByText('SHA-256 ' + hash, { exact: true })).toBeVisible()
  expect(JSON.parse(archive).sources.papers[0].id).toEqual(paper.id)
  const markdown = await exportRevision(page, 'md')
  expect(markdown.toString()).toContain('First version')
  expect((await (await page.request.get(path)).json()).body).toBe('Second version')
  page.once('dialog', (dialog) => dialog.accept())
  await restore.click()
  await expect(view).toBeHidden()
  await expect(body).toHaveValue(first.body)
  await page.reload()
  await expect(body).toHaveValue(first.body)
  await button(page, /版本历史.*v3/).click()
  await expect(button(view, /^v3/)).toContainText('来自 v1')
  await button(view, /^v2/).click()
  await expect(view.locator('article')).toHaveText('Second version')
  await page.keyboard.press('Escape')
  await expect(view).toBeHidden()
})

test('stale note input survives a reload and can be saved as an independent copy', async ({
  page,
  title,
}) => {
  const note = await create(page, title, '笔记')
  const path = '/api/documents/' + note.id
  const body = page.getByLabel('Markdown 正文')
  await body.fill('Unpublished work')
  const response = await page.request.put(path, { data: { ...note, body: 'Separate window' } })
  expect(response.ok()).toBe(true)
  await button(page, '保存笔记').click()
  await expect(button(page, '另存为副本')).toBeVisible()
  await page.reload()
  await expect(body).toHaveValue('Unpublished work')
  await button(page, '另存为副本').click()
  await expect(page.getByPlaceholder('文档标题')).toHaveValue(title + '（副本）')
  await expect(body).toHaveValue('Unpublished work')
  expect((await (await page.request.get(path)).json()).body).toBe('Separate window')
})

test('narrow history preserves unsaved text and keeps controls in the dialog', async ({
  page,
  title,
}) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await create(page, title, '报告')
  const body = page.getByLabel('Markdown 正文')
  await body.fill('Second version')
  await button(page, '保存报告').click()
  await expect(button(page, /版本历史.*v2/)).toBeVisible()
  await body.fill('Still editing')
  await button(page, /版本历史.*v2/).click()
  const view = historyDialog(page)
  await button(view, /^v1/).click()
  await expect(view.locator('article')).toContainText('First version')
  await expect(button(view, '恢复为新版本')).toBeDisabled()
  await expect(button(view, '导出此版本')).toBeEnabled()
  expect(
    await view.evaluate((d) => d.scrollWidth <= d.clientWidth && d.scrollHeight <= d.clientHeight),
  ).toBe(true)
  await button(view, '关闭版本历史').click()
  await expect(body).toHaveValue('Still editing')
})

test('a library merge preserves the original citation and the note being typed', async ({
  page,
  title,
  paper,
}) => {
  const note = await create(page, title, '笔记', paper)
  const path = '/api/documents/' + note.id + '/versions/'
  const entry = await page.request.post('/api/papers', { data: { title: title + '。' } })
  const keep = await entry.json()
  const data = { keep_id: keep.id, source_id: paper.id, confirmed: true }
  const merge = await page.request.post('/api/papers/merge', { data })
  try {
    expect(merge.ok()).toBe(true)
    const body = page.getByLabel('Markdown 正文')
    await body.fill('Rechecking citation')
    await button(page, '保存笔记').click()
    await expect(button(page, '另存为副本')).toBeVisible()
    await expect(body).toHaveValue('Rechecking citation')
    expect((await (await page.request.get(path + '1')).json()).document.papers).toEqual([paper.id])
    expect((await (await page.request.get(path + '2')).json()).document.papers).toEqual([keep.id])
  } finally {
    if (merge.ok()) await page.request.post('/api/papers/' + paper.id + '/restore')
    await page.request.delete('/api/papers/' + keep.id)
    await page.request.delete('/api/papers/' + keep.id + '?permanent=true')
  }
})
