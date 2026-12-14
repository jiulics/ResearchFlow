import { mkdir, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { expect, test, paperFile, submitEditor } from './research-fixtures.js'

test('same filenames in two selected subdirectories stay distinct until the user chooses', async ({
  page,
  title,
}, info) => {
  const directory = info.outputPath(title)
  for (const name of ['first', 'second']) {
    await mkdir(join(directory, name), { recursive: true })
    await writeFile(join(directory, name, 'article.pdf'), paperFile('Untitled', name).buffer)
  }
  const ris = ['TY  - JOUR', 'TI  - ' + title, 'L1  - first/article.pdf', 'ER  - ', ''].join('\n')
  await writeFile(join(directory, 'export.ris'), ris)
  await page.goto('/#/library')
  await page.locator('#import-papers').click()
  await page.getByRole('button', { name: '导入目录', exact: true }).click()
  await page.locator('[name=directory]').setInputFiles(directory)
  const panel = page.getByRole('region', { name: 'PDF 配对预览' })
  await expect(panel).toContainText('待核对 2 份')
  const first = panel.locator('article').filter({ hasText: 'first/article.pdf' }).locator('select')
  const second = panel
    .locator('article')
    .filter({ hasText: 'second/article.pdf' })
    .locator('select')
  await expect(first).toHaveValue('')
  await expect(second).toHaveValue('')
  await first.selectOption({ index: 1 })
  await second.selectOption('skip')
  await expect(panel).toContainText('已核对')
  await expect(page.locator('.editor-dialog button[type=submit]')).toBeInViewport({ ratio: 1 })
  await submitEditor(page)
  const folders = await (await page.request.get('/api/folders')).json()
  const base = folders.find((folder) => folder.name === title)
  const children = folders.filter((folder) => folder.parent_id === base.id)
  expect(children.map((folder) => folder.name)).toEqual(['first'])
  const papers = await (await page.request.get('/api/papers')).json()
  const saved = papers.find((record) => record.title === title)
  expect(saved.versions).toHaveLength(1)
  expect(saved.folder_ids).toEqual([base.id, children[0].id])
})

test('page through large batches, locate unresolved PDF and cancel before import', async ({
  page,
  title,
}) => {
  const base = paperFile(title, 'batch')
  const files = Array.from({ length: 13 }, (_, i) => ({
    ...base,
    name: 'part-' + i + '.pdf',
    buffer: Buffer.concat([base.buffer, Buffer.from('\n% part ' + i + '\n')]),
  }))
  const book = [
    { title: title + ' alpha', attachments: [{ filename: 'part-12.pdf' }] },
    { title: title + ' beta', attachments: [{ filename: 'part-12.pdf' }] },
  ]
  await page.goto('/#/library')
  await page.locator('#import-papers').click()
  await page.locator('[name=papers]').setInputFiles([
    ...files,
    {
      name: 'export.json',
      mimeType: 'application/json',
      buffer: Buffer.from(JSON.stringify(book)),
    },
  ])
  const panel = page.getByRole('region', { name: 'PDF 配对预览' })
  await expect(panel).toContainText('待核对 1 份')
  await expect(panel.locator('article')).toHaveCount(12)
  await panel.getByRole('button', { name: '定位待核对项' }).click()
  await expect(panel.locator('article')).toHaveCount(1)
  await expect(panel.getByLabel('选择所属题录 · part-12.pdf')).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(panel).toBeHidden()
  const saved = await (await page.request.get('/api/papers')).json()
  expect(saved.some((record) => record.title.startsWith(title))).toBe(false)
})
