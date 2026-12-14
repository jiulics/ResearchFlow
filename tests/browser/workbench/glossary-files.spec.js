import { readFile } from 'node:fs/promises'
import { test as base, expect } from './research-fixtures.js'

const button = (page, name) => page.getByRole('button', { name, exact: true })
const source = '说明文字不做拆分\nseed = 种子'
const preview = (page) => page.getByRole('region', { name: '术语导入预览' })
const text = (page) => page.getByLabel('项目术语内容')
const file = (page, name, content) =>
  page.getByLabel('术语文件').setInputFiles({
    name,
    mimeType: 'text/plain',
    buffer: Buffer.from(content),
  })

const test = base.extend({
  project: async ({ page, paper }, use) => {
    const requested = []
    page.on('request', (req) => {
      const { pathname, hostname } = new URL(req.url())
      if (/^https?:/.test(req.url()) && hostname !== '127.0.0.1') requested.push(hostname)
      if (req.method() === 'POST' && /\/translate$/.test(pathname)) requested.push(pathname)
    })
    const project = await page.request.post('/api/projects', {
      data: { name: '合成项目', paper_ids: [paper.id] },
    })
    const id = (await project.json()).id
    const endpoint = '/api/glossaries/' + id
    const read = async () => (await (await page.request.get(endpoint)).json()).body
    const open = async () => {
      await page.goto('/#/reader/' + paper.id)
      await button(page, '对照翻译').click()
      await page.locator('.project-glossary summary').click()
      await expect(text(page)).toBeEditable()
    }
    try {
      await page.request.put(endpoint, { data: { body: source } })
      await open()
      await use({ id, read, open })
      expect(requested).toEqual([])
    } finally {
      await page.request.delete('/api/projects/' + id)
      await page.request.delete('/api/projects/' + id + '?permanent=true')
    }
  },
})

test('替换预览只在确认后保存，原样导出 UTF-8 BOM、制表符和换行', async ({ page, project }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const sample = '\ufeff orchard\t果园\r\nvalidation\t验证集 \r\n'
  await file(page, '中英词表.tsv', sample)
  await expect(preview(page)).toContainText('中英词表.tsv')
  await page.getByLabel('导入方式').selectOption('replace')
  await expect(preview(page)).toContainText('2 条术语')
  await expect(text(page)).toHaveValue(source)
  expect(await project.read()).toBe(source)
  const panel = page.locator('.reader-side')
  expect(await panel.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
  await button(page, '采用预览').click()
  expect(await project.read()).toBe(source)
  await button(page, '保存项目术语').click()
  await expect.poll(project.read).toBe(sample)
  await page.reload()
  await project.open()
  const pending = page.waitForEvent('download')
  await button(page, '导出已保存术语').click()
  const download = await pending
  expect(download.suggestedFilename()).toMatch(/\.tsv$/)
  expect(await readFile(await download.path())).toEqual(Buffer.from(sample))
})

test('分行指出重复、冲突、TSV 缺列并让用户校订，不替换已有自由文字', async ({ page, project }) => {
  await file(page, 'terms.tsv', 'seed\t种子\nseed\t训练种子\n漏列')
  const panel = preview(page)
  await expect(panel).toContainText('重复 1 条')
  await expect(panel).toContainText('译法冲突 1 条')
  await expect(panel).toContainText('第 3 行与第 2 行重复')
  await expect(panel).toContainText('第 4 行与第 2 行的译法不同')
  await expect(panel.getByRole('alert')).toContainText('第 3 行需要两列')
  await expect(button(page, '采用预览')).toBeDisabled()
  await page.getByLabel('导入文本').fill('seed\t训练种子\nrecall\t召回率')
  await button(page, '采用预览').click()
  page.once('dialog', (dialog) => dialog.dismiss())
  await button(page, '保存项目术语').click()
  expect(await project.read()).toBe(source)
  const merged = source + '\nrecall\t召回率'
  await text(page).fill(merged)
  await button(page, '保存项目术语').click()
  await expect.poll(project.read).toBe(merged)
})

test('取消导入、错误编码和超长输入不影响原稿，支持重新选择同一个文件', async ({
  page,
  project,
}) => {
  await file(page, '自由文本.txt', Buffer.from([0xff, 0xd8, 0xe1]))
  const error = page.locator('.project-glossary').getByRole('alert')
  await expect(error).toContainText('UTF-8')
  await file(page, '自由文本.txt', '词'.repeat(16001))
  await expect(button(page, '采用预览')).toBeDisabled()
  await button(page, '取消导入').click()
  await expect(text(page)).toHaveValue(source)
  await file(page, '自由文本.txt', 'Keep  double spaces.\n不要翻译 F1\n')
  await button(page, '采用预览').click()
  const expected = source + '\nKeep  double spaces.\n不要翻译 F1\n'
  await expect(text(page)).toHaveValue(expected)
  expect(await project.read()).toBe(source)
  const pending = page.waitForEvent('download')
  await button(page, '导出草稿').click()
  const download = await pending
  expect(download.suggestedFilename()).toMatch(/\.txt$/)
  expect(await readFile(await download.path(), 'utf8')).toBe(expected)
})

test('文献移出项目后仍可导出正在校订的导入预览', async ({ page, project, paper }) => {
  await file(page, '追加.txt', 'seed = 随机种子')
  await page.getByLabel('导入文本').fill('seed = 训练种子')
  const result = await page.request.patch('/api/papers/' + paper.id, { data: { project_ids: [] } })
  expect(result.ok()).toBe(true)
  await button(page, '重新读取').click()
  await expect(page.locator('.project-glossary').getByRole('alert')).toContainText('未关联')
  await expect(button(page, '采用预览')).toBeDisabled()
  const pending = page.waitForEvent('download')
  await button(page, '导出预览').click()
  const download = await pending
  expect(await readFile(await download.path(), 'utf8')).toBe(source + '\nseed = 训练种子')
  expect(await project.read()).toBe(source)
})
