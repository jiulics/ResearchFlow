import { execFileSync } from 'node:child_process'
import { createServer } from 'node:http'
import { once } from 'node:events'
import { fileURLToPath } from 'node:url'
import { test as base, expect, submitEditor } from './research-fixtures.js'

function paper(title, revision) {
  const project = fileURLToPath(new URL('../../../apps/api/', import.meta.url))
  const command = [
    'run',
    '--locked',
    '--no-sync',
    'python',
    'tests/parallel_pdf.py',
    title,
    revision,
  ]
  return {
    name: 'layout-' + revision + '.pdf',
    buffer: execFileSync('uv', command, { cwd: project, windowsHide: true }),
    mimeType: 'application/pdf',
  }
}
const test = base.extend({
  local: async ({ page }, use) => {
    const original = await (await page.request.get('/api/model')).json()
    expect(original.key_saved).toBe(false)
    const calls = []
    const server = createServer(async (req, res) => {
      const parts = []
      for await (const part of req) parts.push(part)
      const prompt = JSON.parse(Buffer.concat(parts)).messages[1].content
      calls.push(prompt)
      const content =
        '模拟译文 ' + prompt.replace('Accuracy was', '准确率为').replace('Result', '公式')
      res.writeHead(200, { 'Content-Type': 'application/json' })
      res.end(JSON.stringify({ choices: [{ message: { content } }] }))
    })
    server.listen(0, '127.0.0.1')
    await once(server, 'listening')
    try {
      const url = 'http://127.0.0.1:' + server.address().port + '/v1'
      expect(
        (await page.request.put('/api/model', { data: { url, model: '模拟翻译' } })).ok(),
      ).toBe(true)
      await use(calls)
    } finally {
      server.closeAllConnections()
      server.close()
      await page.request.put('/api/model', { data: original })
    }
  },
  journal: async ({ page, title }, use) => {
    await page.goto('/#/library')
    await page.locator('#import-papers').click()
    await page.locator('[name=papers]').setInputFiles(paper(title, 'A'))
    await submitEditor(page)
    const row = page.locator('[data-paper-id]').filter({ hasText: title })
    await row.getByRole('link', { name: '阅读' }).click()
    await page.getByRole('button', { name: '对照翻译' }).click()
    const id = Number(new URL(page.url()).hash.split('/').pop())
    await use(id)
  },
})
const button = (page, name) => page.getByRole('button', { name, exact: true })

test('compare paragraphs, check scientific literals and return to the PDF', async ({
  page,
  local,
  journal,
}) => {
  await button(page, '段落精读').click()
  const panel = page.getByRole('region', { name: '段落精读' })
  await expect(panel).toContainText('双栏 · 先左后右')
  const cards = panel.locator('.passage')
  await expect(cards).toHaveCount(7)
  await expect(cards.nth(3)).toContainText('Final left')
  await expect(cards.nth(4)).toContainText('Right opening')
  expect(local).toHaveLength(0)
  await button(page, '分段翻译').click()
  const translation = page.getByLabel('校订第 3 段')
  const formula = page.getByLabel('校订第 6 段')
  await expect(translation).toHaveValue('模拟译文 准确率为 93.5% [12].')
  await expect(formula).toHaveValue('模拟译文 公式 $E=mc^2$ (3).')
  expect(local).toHaveLength(7)
  await translation.fill('')
  await expect(formula).toHaveValue('模拟译文 公式 $E=mc^2$ (3).')
  await translation.fill('准确率为 92% [21]')
  await formula.fill('公式 (3)')
  await expect(cards.nth(2)).toContainText('数字不一致')
  await expect(cards.nth(2)).toContainText('引用不一致')
  await expect(cards.nth(5)).toContainText('公式或编号不一致')
  await translation.fill('准确率为 93.5% [12]。')
  await formula.fill('公式 $E=mc^2$ (3)')
  await expect(panel.locator('.review')).toHaveCount(0)
  await button(cards.nth(5), '定位原文').click()
  const box = page.locator('.pdf-sheet .is-target')
  await expect(box).toBeInViewport()
  const rect = await box.boundingBox()
  const sheet = await page.locator('.pdf-sheet').boundingBox()
  expect(rect.x - sheet.x).toBeGreaterThan(sheet.width / 2)
  await button(page, '保存校订').click()
  await expect(page.getByText('已保存校订')).toBeVisible()
  await page.getByLabel('下一页').click()
  await expect(panel).toContainText('Summary page A')
  await expect(panel).not.toContainText('93.5%')
  await page.getByLabel('上一页').click()
  await expect(translation).toHaveValue('准确率为 93.5% [12]。')
  expect(await (await page.request.get('/api/papers/' + journal + '/annotations')).json()).toEqual(
    [],
  )
})

test('legacy translation remains editable and does not leak to a new PDF version', async ({
  page,
  local,
  journal,
  title,
}) => {
  await button(page, '翻译本页').click()
  await expect(page.getByLabel('校订译文')).toHaveValue(/模拟译文/)
  await button(page, '段落精读').click()
  await expect(page.getByText(/无法逐段对应/)).toBeVisible()
  await button(page, '查看整页译文').click()
  await expect(page.getByLabel('校订译文')).toHaveValue(/模拟译文/)
  const path = '/api/papers/' + journal + '/versions'
  const changed = await page.request.post(path, { multipart: { file: paper(title, 'B') } })
  const version = (await changed.json()).version_id
  await page.goto('/#/reader/' + journal + '?version=' + version)
  await button(page, '对照翻译').click()
  await button(page, '段落精读').click()
  await expect(page.locator('.paragraphs')).toContainText('revision B')
  await expect(page.locator('.passage textarea')).toHaveCount(0)
  expect(local).toHaveLength(1)
})
