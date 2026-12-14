import { readFile } from 'node:fs/promises'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { test as base, expect } from './research-fixtures.js'

const button = (page, name) => page.getByRole('button', { name, exact: true })
const source = (page) => page.getByRole('textbox', { name: '术语原文', exact: true })
const target = (page) => page.getByRole('textbox', { name: '译法', exact: true })
const editor = (page) => page.getByLabel('项目术语内容')
const picker = (page) => page.getByLabel('项目术语库')
const add = (page) => button(page, '添加术语').click()

async function pick(page, text) {
  const word = page.locator('.rf-text span').filter({ hasText: text })
  await word.selectText()
  await word.dispatchEvent('keyup', { key: 'Shift' })
  await expect(button(page, '高亮')).toBeEnabled()
}

function longPaper(title) {
  const root = fileURLToPath(new URL('../../../apps/api', import.meta.url))
  const script = [
    'import sys',
    'from reportlab.pdfgen.canvas import Canvas',
    'pdf = Canvas(sys.stdout.buffer, pagesize=(620, 520), invariant=1)',
    'pdf.setTitle(sys.argv[1])',
    'pdf.setFont("Helvetica", 4)',
    'pdf.drawString(32, 360, "L" * 210)',
    'pdf.save()',
  ].join('\n')
  const args = ['run', '--locked', '--no-sync', '--project', root, 'python', '-c', script, title]
  const buffer = execFileSync('uv', args, { windowsHide: true })
  return { name: 'synthetic-long.pdf', mimeType: 'application/pdf', buffer }
}

const test = base.extend({
  projects: async ({ page, paper }, use) => {
    const ids = []
    const translations = []
    page.on('request', (req) => {
      if (req.url().endsWith('/translate')) translations.push(req.url())
    })
    const open = async (id = paper.id) => {
      await page.goto('/#/reader/' + id)
      await button(page, '对照翻译').click()
      await page.locator('.project-glossary > summary').click()
      await picker(page).selectOption(ids[0])
      await expect(editor(page)).toBeEditable()
    }
    try {
      for (const name of ['精读甲', '精读乙']) {
        const data = { name, paper_ids: [paper.id] }
        const result = await page.request.post('/api/projects', { data })
        ids.push(String((await result.json()).id))
      }
      await open()
      const read = async (id) =>
        (await (await page.request.get('/api/glossaries/' + id)).json()).body
      await use({ ids, read, open })
      expect(translations).toEqual([])
    } finally {
      for (const id of ids) {
        await page.request.delete('/api/projects/' + id)
        await page.request.delete('/api/projects/' + id + '?permanent=true')
      }
    }
  },
})

test('当前 PDF 选词加入手写草稿，显式保存后才能从项目读到', async ({ page, projects }, info) => {
  const [a, b] = projects.ids
  await editor(page).fill('保留数据集名称。')
  await pick(page, 'Introduction')
  await add(page)
  await expect(source(page)).toHaveValue('Introduction')
  await expect(target(page)).toBeFocused()
  await target(page).fill('引言')
  await expect(button(page, '保存项目术语')).toBeDisabled()
  await button(page, '加入草稿').click()
  const draft = '保留数据集名称。\nIntroduction = 引言'
  await expect(editor(page)).toHaveValue(draft)
  expect(await projects.read(a)).toBe('')
  await page.setViewportSize({ width: 390, height: 844 })
  await add(page)
  await source(page).fill('seed')
  await target(page).fill('种子')
  const side = page.locator('.reader-side')
  expect(await side.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
  await page.locator('.quick-term').screenshot({ path: info.outputPath('add-phone.png') })
  await button(page, '加入草稿').click()
  await button(page, '保存项目术语').click()
  await expect.poll(() => projects.read(a)).toBe(draft + '\nseed = 种子')
  expect(await projects.read(b)).toBe('')
})

test('TSV 同名译法需确认，取消后不变，更新与追加保留原始导入排版', async ({
  page,
  projects,
}, info) => {
  const sample = '\ufeff seed\t  原译法  \r\nAP\t平均精度\r\n'
  await page.getByLabel('术语文件').setInputFiles({
    name: '词表.tsv',
    mimeType: 'text/plain',
    buffer: Buffer.from(sample),
  })
  await expect(button(page, '添加术语')).toHaveCount(0)
  await button(page, '采用预览').click()
  await add(page)
  await source(page).fill('seed')
  await target(page).fill('原译法')
  await expect(page.getByText('已存在相同词条，无需重复添加。')).toBeVisible()
  const update = button(page, '更新草稿译法')
  await expect(update).toBeDisabled()
  await target(page).fill('随机种子')
  await expect(page.getByLabel('已有译法')).toContainText('原译法')
  await page.locator('.quick-term').screenshot({ path: info.outputPath('update.png') })
  page.once('dialog', (d) => d.dismiss())
  await update.click()
  await expect(target(page)).toHaveValue('随机种子')
  await expect(editor(page)).toHaveValue(sample.replaceAll('\r\n', '\n'))
  page.once('dialog', (d) => d.accept())
  await update.click()
  await add(page)
  await source(page).fill('recall')
  await target(page).fill('召回率')
  await button(page, '加入草稿').click()
  const expected = sample.replace('原译法', '随机种子') + 'recall\t召回率\r\n'
  expect(await projects.read(projects.ids[0])).toBe('')
  await button(page, '保存项目术语').click()
  await expect.poll(() => projects.read(projects.ids[0])).toBe(expected)
  const pending = page.waitForEvent('download')
  await button(page, '导出已保存术语').click()
  expect(await readFile(await (await pending).path())).toEqual(Buffer.from(expected))
})

test('同名多行只定位，不自动改动，非法输入不会加入术语', async ({ page, projects }) => {
  const content = 'AP = 精度\n保留说明\nAP\t平均精度'
  await editor(page).fill(content)
  await add(page)
  await source(page).fill('AP')
  await target(page).fill('平均准确率')
  await expect(page.getByText(/有多行同名术语/)).toBeVisible()
  await expect(button(page, '加入草稿')).toBeDisabled()
  await button(page, '定位第 3 行').click()
  const selected = await editor(page).evaluate((el) =>
    el.value.slice(el.selectionStart, el.selectionEnd),
  )
  expect(selected).toBe('AP\t平均精度')
  await source(page).fill('声称\n新行 = 新值')
  await expect(page.getByText(/每项请填写一行文字/)).toBeVisible()
  await button(page, '取消添加').click()
  await expect(editor(page)).toHaveValue(content)
  expect(await projects.read(projects.ids[0])).toBe('')
})

test('未加入的选词按项目隔离，换论文后清空，过长选区不会截取冒充完整术语', async ({
  page,
  projects,
  title,
}) => {
  const [a, b] = projects.ids
  await pick(page, 'Introduction')
  await add(page)
  await target(page).fill('前言')
  await picker(page).selectOption(b)
  await add(page)
  await expect(source(page)).toHaveValue('')
  await expect(target(page)).toHaveValue('')
  await page.getByLabel('下一页').click()
  await pick(page, 'Evidence')
  await button(page, '带入当前选词').click()
  await expect(source(page)).toHaveValue('Evidence')
  await picker(page).selectOption(a)
  await expect(source(page)).toHaveValue('Introduction')
  await expect(target(page)).toHaveValue('前言')
  const file = longPaper(title + ' long')
  const res = await page.request.post('/api/papers/import', { multipart: { file } })
  const { id } = await res.json()
  try {
    await page.request.patch('/api/papers/' + id, { data: { project_ids: [Number(a)] } })
    await projects.open(id)
    await expect(target(page)).toHaveCount(0)
    await expect(page.locator('.rf-text span').first()).toHaveText('L'.repeat(210))
    await pick(page, 'LLLLLLLL')
    await add(page)
    await expect(page.getByText(/选区超过 200 字/)).toBeVisible()
    await expect(source(page)).toHaveValue('')
    await expect(target(page)).toHaveValue('')
    expect(await projects.read(a)).toBe('')
    expect(await projects.read(b)).toBe('')
  } finally {
    await page.request.delete('/api/papers/' + id)
    await page.request.delete('/api/papers/' + id + '?permanent=true')
  }
})
