import { readFile } from 'node:fs/promises'
import { test, expect, createProject } from './research-fixtures.js'

test('link a note to its project and paper, reopen and export Markdown', async ({
  page,
  title,
  paper,
}) => {
  const project = 'Project ' + title
  await createProject(page, project)
  await page.goto('/#/knowledge')
  const heading = 'Notes ' + title
  const body = '## Synthetic evidence\n\nFollow up on **page 2**.'
  const editor = page.getByLabel('Markdown 正文')
  await page.getByLabel('所属项目').selectOption({ label: project })
  await page.getByPlaceholder('文档标题').fill(heading)
  await editor.fill(body)
  await page.locator('summary').filter({ hasText: '关联文献' }).click()
  await page.getByRole('checkbox', { name: title, exact: true }).check()
  await page.getByRole('button', { name: '插入参考文献' }).click()
  await page.getByRole('button', { name: '保存笔记' }).click()
  await expect(page.getByText('已保存', { exact: true })).toBeVisible()
  const notes = await (await page.request.get('/api/documents?kind=note')).json()
  const record = notes.find((item) => item.title === heading)
  expect(record.papers).toEqual([paper.id])
  expect(record.body).toContain(body)
  await page.goto('/#/knowledge?id=' + record.id)
  await page.reload()
  await expect(page.getByPlaceholder('文档标题')).toHaveValue(heading)
  await expect(editor).toHaveValue(record.body)
  await page.getByRole('button', { name: '预览', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Synthetic evidence' })).toBeVisible()
  const pending = page.waitForEvent('download')
  await page.getByRole('button', { name: '保存并导出' }).click()
  const bytes = await readFile(await (await pending).path())
  expect(bytes.toString('utf8')).toContain('Synthetic Author')
  expect(bytes.toString('utf8')).toContain(title)
})
