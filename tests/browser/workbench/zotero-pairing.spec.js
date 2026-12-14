import { randomUUID } from 'node:crypto'
import { test as base, expect, paperFile, submitEditor } from './research-fixtures.js'

const test = base.extend({
  batch: async ({ page }, use) => {
    const prefix = 'Zotero ' + randomUUID().slice(0, 8)
    const records = async () =>
      (await (await page.request.get('/api/papers')).json()).filter((p) =>
        p.title.startsWith(prefix),
      )
    const errors = []
    page.on('pageerror', (error) => errors.push(error.message))
    await page.goto('/#/library')
    const open = async (files) => {
      await page.locator('#import-papers').click()
      await page.locator('[name=papers]').setInputFiles(files)
      const panel = page.getByRole('region', { name: 'PDF 配对预览' })
      await expect(panel).toBeVisible()
      return panel
    }
    try {
      await use({ prefix, records, open })
    } finally {
      for (const paper of await records()) {
        const url = '/api/papers/' + paper.id
        expect((await page.request.delete(url)).ok()).toBe(true)
        expect((await page.request.delete(url + '?permanent=true')).ok()).toBe(true)
      }
      expect(errors).toEqual([])
    }
  },
})

function book(text, name = 'sample.bib') {
  return { name, mimeType: 'text/plain', buffer: Buffer.from(text) }
}

test('mixed Zotero files preview before saving and keep old notes and versions across reimport', async ({
  page,
  batch,
}) => {
  const { prefix, open, records } = batch
  const doi = '10.1234/' + prefix.slice(-8)
  const existing = await (
    await page.request.post('/api/papers', {
      data: { title: prefix + ' first', doi, notes: 'personal' },
    })
  ).json()
  const old = paperFile(existing.title, 'previous')
  const upload = await page.request.post('/api/papers/' + existing.id + '/versions', {
    multipart: {
      file: old,
    },
  })
  expect(upload.ok()).toBe(true)
  const first = paperFile(prefix + ' unknown', 'first')
  const second = paperFile(prefix + ' second', 'second')
  const bib = book(
    '@article{x,title={' +
      existing.title +
      '},doi={' +
      doi +
      '},file={Full Text:files/17/' +
      first.name +
      ':application/pdf},note={imported}}\n@article{y,title={' +
      prefix +
      ' second}}',
  )
  const files = [first, bib, second, { ...second, name: 'copy.pdf' }]
  let panel = await open(files)
  await expect(panel).toContainText('书目附件名')
  await expect(panel).toContainText('内容相同的 2 个文件')
  await expect(panel.locator('article')).toHaveCount(2)
  await page.keyboard.press('Escape')
  expect(await records()).toHaveLength(1)
  panel = await open(files)
  await submitEditor(page)
  const items = await records()
  expect(items).toHaveLength(2)
  expect(items.find((r) => r.id === existing.id)).toMatchObject({
    notes: 'personal',
    filename: first.name,
  })
  expect(items.find((r) => r.id === existing.id).versions).toHaveLength(2)
  expect(items.find((r) => r.id !== existing.id).versions).toHaveLength(1)
  panel = await open(files)
  await expect(panel).toContainText('SHA-256 相同')
  await submitEditor(page)
  const again = await records()
  expect(again).toHaveLength(2)
  expect(again.flatMap((p) => p.versions)).toHaveLength(3)
})

test('an ambiguous filename needs confirmation and a user can pick an unrelated existing record', async ({
  page,
  batch,
}) => {
  const { prefix, open, records } = batch
  await page.setViewportSize({ width: 430, height: 780 })
  const extra = await (
    await page.request.post('/api/papers', { data: { title: prefix + ' local target' } })
  ).json()
  const file = paperFile(prefix + ' unlabelled', 'ambiguous')
  const next = paperFile(prefix + ' unidentified', 'other')
  const text = ['alpha', 'beta']
    .map(
      (word) =>
        '@article{' +
        word +
        ',title={' +
        prefix +
        ' ' +
        word +
        ' ' +
        'LongTitle'.repeat(15) +
        '},file={files/' +
        file.name +
        '}}',
    )
    .join('\n')
  const panel = await open([file, next, book(text)])
  const dialog = page.locator('.editor-dialog')
  const select = panel.getByLabel('选择所属题录 · ' + file.name)
  await expect(select).toHaveValue('')
  await expect(panel).toContainText('有多个候选')
  await dialog.locator('button[type=submit]').click()
  expect(await records()).toHaveLength(1)
  await select.selectOption('entry-2-1')
  const row = panel.locator('article').last()
  await row.locator('summary').click()
  await row.getByRole('searchbox').fill(extra.title)
  await row.getByRole('button', { name: '查文献库' }).click()
  await row.getByRole('button', { name: new RegExp(extra.title) }).click()
  expect(await dialog.evaluate((node) => node.scrollWidth - node.clientWidth)).toBeLessThan(2)
  await submitEditor(page)
  const saved = await records()
  expect(saved).toHaveLength(3)
  expect(saved.find((r) => r.title.includes('beta')).filename).toBe(file.name)
  expect(saved.find((r) => r.title.includes('alpha')).versions).toHaveLength(0)
  expect(saved.find((r) => r.id === extra.id).filename).toBe(next.name)
})

test('a failed bibliography never creates orphan PDFs and only pending files rerun', async ({
  page,
  batch,
}) => {
  const { prefix, open, records } = batch
  const first = paperFile(prefix + ' first', 'success')
  const other = paperFile(prefix + ' other', 'retry')
  const books = [first, other].map((file, index) =>
    book(
      '@article{x,title={' + prefix + (index ? ' other' : ' first') + '}}',
      index ? 'retry.bib' : 'first.bib',
    ),
  )
  await open([...books, first, other])
  let failed = false
  await page.route('**/api/bibliography/import?**', async (route) => {
    const body = route.request().postDataBuffer().toString('utf8')
    if (!failed && body.includes('retry.bib')) {
      failed = true
      return route.fulfill({ status: 409, json: { detail: '模拟书目冲突' } })
    }
    return route.continue()
  })
  await page.locator('.editor-dialog button[type=submit]').click()
  await expect(page.getByText(/再次提交仅重试失败项/)).toBeVisible()
  const partial = await records()
  expect(partial).toHaveLength(1)
  expect(partial[0].filename).toBe(first.name)
  await submitEditor(page)
  const all = await records()
  expect(all).toHaveLength(2)
  expect(all.flatMap((p) => p.versions)).toHaveLength(2)
})
