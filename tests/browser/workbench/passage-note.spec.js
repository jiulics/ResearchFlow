import { once } from 'node:events'
import { execFileSync } from 'node:child_process'
import { createServer } from 'node:http'
import { fileURLToPath } from 'node:url'
import { test as base, expect, paperFile } from './research-fixtures.js'

const button = (container, name) => container.getByRole('button', { name, exact: true })

const test = base.extend({
  translator: async ({ page }, use) => {
    const previous = await (await page.request.get('/api/model')).json()
    expect(previous.key_saved).toBe(false)
    const calls = []
    const local = createServer(async (request, response) => {
      const bytes = []
      for await (const chunk of request) bytes.push(chunk)
      const input = JSON.parse(Buffer.concat(bytes)).messages[1].content
      calls.push(input)
      response.writeHead(200, { 'Content-Type': 'application/json' })
      response.end(JSON.stringify({ choices: [{ message: { content: '示例译文 ' + input } }] }))
    })
    local.listen(0, '127.0.0.1')
    await once(local, 'listening')
    try {
      const url = 'http://127.0.0.1:' + local.address().port + '/v1'
      const config = await page.request.put('/api/model', { data: { url, model: 'Synthetic' } })
      expect(config.ok()).toBe(true)
      await use(calls)
    } finally {
      local.closeAllConnections()
      local.close()
      await page.request.put('/api/model', { data: previous })
    }
  },
})

function twoColumns(title) {
  const cwd = fileURLToPath(new URL('../../../apps/api/', import.meta.url))
  const args = ['run', '--locked', '--no-sync', 'python', 'tests/parallel_pdf.py', title, 'A']
  return {
    name: 'two-columns.pdf',
    buffer: execFileSync('uv', args, { cwd, windowsHide: true }),
    mimeType: 'application/pdf',
  }
}

async function translate(page, language = '中文') {
  await button(page, '对照翻译').click()
  await page.getByLabel('目标语言').selectOption(language)
  await button(page, '段落精读').click()
  await button(page, '分段翻译').click()
  await expect(page.getByText('翻译完成')).toBeVisible()
}

async function openNote(page, card) {
  await card.getByRole('link', { name: '打开笔记' }).click()
  await page.locator('details.rf-card summary').filter({ hasText: 'PDF #' }).click()
  return page.getByRole('link', { name: '打开来源 →' })
}

test('a corrected bilingual note returns to its specific PDF version, language and column', async ({
  page,
  paper,
  title,
  translator,
}) => {
  const versions = '/api/papers/' + paper.id + '/versions'
  const upload = await page.request.post(versions, { multipart: { file: twoColumns(title) } })
  expect(upload.ok()).toBe(true)
  const version = (await upload.json()).version_id
  await page.goto('/#/reader/' + paper.id)
  await translate(page, '日文')
  const card = page.locator('.passage').nth(5)
  await card.getByRole('textbox').fill('結果 $E=mc^2$ (3)')
  await button(card, '存为双语笔记').click()
  await expect(card).toContainText('离开前请保存本页校订')
  await button(page, '保存校订').click()
  await expect(page.getByText('已保存校订')).toBeVisible()
  const source = await openNote(page, card)
  await expect(page.getByLabel('Markdown 正文')).toHaveValue(/Result \$E=mc\^2\$ \(3\).*結果/s)
  await expect(source).toHaveAttribute(
    'href',
    new RegExp('version=' + version + '&page=1&paragraph=6&digest='),
  )
  const newer = await page.request.post(versions, { multipart: { file: paperFile(title, 'new') } })
  expect(newer.ok()).toBe(true)
  await source.click()
  await expect(page.getByLabel('目标语言')).toHaveValue('日文')
  await expect(page.locator('.passage.active')).toBeInViewport()
  await expect(card.getByRole('textbox')).toHaveValue('結果 $E=mc^2$ (3)')
  await expect(page.locator('.reader-head')).toContainText('PDF #' + version)
  for (const mode of ['单页', '双页', '连续']) {
    await page.getByLabel('阅读模式').selectOption(mode)
    const highlighted = page.locator('.pdf-sheet .is-target')
    await expect(highlighted).toBeInViewport()
    const rect = await highlighted.boundingBox()
    const sheet = await page.locator('.pdf-sheet').first().boundingBox()
    expect(rect.x - sheet.x).toBeGreaterThan(sheet.width / 2)
  }
  const invalidated = page.url().replace(/digest=[a-f0-9]{64}/, 'digest=' + '0'.repeat(64))
  await page.goto(invalidated)
  await expect(page.getByText(/原段落已变化或有多处匹配/)).toBeVisible()
  await expect(page.locator('.passage.active, .pdf-sheet .is-target')).toHaveCount(0)
  expect(translator).toHaveLength(7)
  expect(await (await page.request.get('/api/papers/' + paper.id + '/annotations')).json()).toEqual(
    [],
  )
})

test('OCR edits move a note only to unique matching text and never create a PDF highlight', async ({
  page,
  paper,
  translator,
}) => {
  const info = await (await page.request.get('/api/papers/' + paper.id)).json()
  const path = '/api/reading/' + paper.id + '/' + info.version_id + '/pages/3'
  async function ocr(body) {
    expect((await page.request.put(path, { data: { body } })).ok()).toBe(true)
  }
  await ocr('RESEARCH FLOW\n\nSAMPLE REPORT')
  await page.goto('/#/reader/' + paper.id + '?page=3')
  await translate(page)
  const card = page.locator('.passage').last()
  await button(card, '存为双语笔记').click()
  const source = await openNote(page, card)
  await ocr('RESEARCH FLOW\n\nSYNTHETIC DATA\n\nSAMPLE REPORT')
  await source.click()
  const active = page.locator('.passage.active')
  await expect(active).toContainText('第 3 段')
  await expect(active).toContainText('SAMPLE REPORT')
  await expect(page.locator('.pdf-sheet .is-target')).toHaveCount(0)
  await ocr('SAMPLE REPORT\n\nSYNTHETIC DATA\n\nSAMPLE REPORT')
  await page.reload()
  await expect(page.getByText(/原段落已变化或有多处匹配/)).toBeVisible()
  await expect(active).toHaveCount(0)
  expect(translator).toHaveLength(2)
})
