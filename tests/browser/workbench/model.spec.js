import { createServer } from 'node:http'
import { once } from 'node:events'
import { readExport } from './read-export.js'
import { test as base, expect } from './research-fixtures.js'

const modelName = 'Synthetic local model'
const glossary = 'Evidence = 证据'
const answer = '第 2 页列出了合成证据 [1]。'
const question = 'Where is Evidence?'
const button = (page, name) => page.getByRole('button', { name, exact: true })

function reply(system, prompt) {
  if (system.includes('翻译') && prompt.includes('⟦')) return '译文 ' + prompt
  if (system.includes('翻译')) return prompt.includes('Evidence') ? '证据示例' : '引言示例'
  return prompt.includes('证据材料') ? answer : 'OK'
}

const test = base.extend({
  localModel: async ({ page }, use) => {
    page.setDefaultTimeout(10000)
    const original = await (await page.request.get('/api/model')).json()
    expect(original.key_saved).toBe(false)
    const calls = []
    const server = createServer(async (req, res) => {
      if (req.url !== '/v1/chat/completions' || req.method !== 'POST') {
        res.writeHead(404).end()
        return
      }
      try {
        const chunks = []
        for await (const chunk of req) chunks.push(chunk)
        const data = JSON.parse(Buffer.concat(chunks).toString())
        const [system, prompt] = data.messages.map((m) => m.content)
        calls.push({ model: data.model, system, prompt, hasKey: !!req.headers.authorization })
        const content = reply(system, prompt)
        res.writeHead(200, { 'Content-Type': 'application/json' })
        res.end(JSON.stringify({ choices: [{ message: { content } }] }))
      } catch {
        res.writeHead(400).end()
      }
    })
    server.listen(0, '127.0.0.1')
    await once(server, 'listening')
    try {
      const url = `http://127.0.0.1:${server.address().port}/v1`
      const loaded = page.waitForResponse(
        (r) => new URL(r.url()).pathname === '/api/model' && r.request().method() === 'GET',
      )
      await page.goto('/#/settings')
      expect((await loaded).ok()).toBe(true)
      const settings = page.locator('.model-settings')
      const address = settings.getByLabel('接口地址')
      await expect(address).toHaveValue(original.url)
      await address.fill(url)
      await settings.getByLabel('模型名称').fill(modelName)
      await settings.getByLabel('术语表').fill(glossary)
      await expect(address).toHaveValue(url)
      await expect(settings.getByLabel('模型名称')).toHaveValue(modelName)
      const updated = page.waitForResponse(
        (r) => new URL(r.url()).pathname === '/api/model' && r.request().method() === 'PUT',
      )
      await settings.locator('button.primary').click()
      const config = await (await updated).json()
      expect({ name: config.model, configured: config.configured, url: config.url }).toEqual({
        name: modelName,
        configured: true,
        url,
      })
      await expect(settings.getByRole('status')).toHaveText('配置已保存')
      const connection = settings.locator('button[type="button"]')
      await expect(connection).toBeEnabled()
      await connection.click()
      await expect(settings.getByRole('status')).toHaveText('模型已响应')
      expect(calls).toHaveLength(1)
      await use(calls)
      for (const call of calls) expect(call).toMatchObject({ model: modelName, hasKey: false })
    } finally {
      server.close()
      server.closeAllConnections()
      expect((await page.request.put('/api/model', { data: original })).ok()).toBe(true)
    }
  },
})

async function exported(page, action, extension) {
  const pending = page.waitForEvent('download')
  await button(page, action).click()
  const download = await pending
  expect(download.suggestedFilename()).toMatch(new RegExp('\\.' + extension + '$'))
  return readExport(download, extension)
}

test('translate text pages, retain corrections and pair each original with its translation', async ({
  page,
  paper,
  localModel,
}) => {
  await page.goto('/#/reader/' + paper.id)
  await button(page, '对照翻译').click()
  await button(page, '翻译全文').click()
  await expect(page.getByText('扫描页需先识别文字，第 3 页')).toBeVisible()
  expect(localModel.slice(1).map((c) => c.prompt)).toEqual([
    expect.stringContaining('Introduction'),
    expect.stringContaining('Evidence'),
  ])
  for (const call of localModel.slice(1)) expect(call.system).toContain(glossary)
  const draft = page.getByLabel('校订译文')
  await expect(draft).toHaveValue('引言示例')
  await draft.fill('引言校订版本')
  await button(page, '保存校订').click()
  await expect(page.getByText('已保存校订')).toBeVisible()
  await page.reload()
  await button(page, '对照翻译').click()
  await expect(draft).toHaveValue('引言校订版本')
  await page.getByLabel('下一页').click()
  await expect(draft).toHaveValue('证据示例')
  const pages = await exported(page, '导出已译页', 'pdf')
  expect(pages).toEqual([
    expect.stringContaining('Introduction'),
    expect.stringContaining('引言校订版本'),
    expect.stringContaining('Evidence'),
    expect.stringContaining('证据示例'),
  ])
})

test('cite a selected paper, edit the answer and export the source in Word', async ({
  page,
  title,
  paper,
  localModel,
}) => {
  await page.goto('/#/assistant')
  await page.locator('summary').filter({ hasText: '文献' }).click()
  await page.getByRole('checkbox', { name: title }).check()
  await page.getByPlaceholder('检索论文中的方法', { exact: false }).fill(question)
  await button(page, '引用资料回答').click()
  const citation = page.locator('details.rf-card').first()
  await expect(citation.locator('summary')).toContainText(`[1] ${title}`)
  await expect(citation.locator('summary')).toContainText('第 2 页')
  await citation.locator('summary').click()
  await expect(citation.locator('p')).toContainText('Evidence')
  await expect(citation.getByRole('link')).toHaveAttribute(
    'href',
    new RegExp('/reader/' + paper.id + '\\?.*page=2'),
  )
  expect(localModel).toHaveLength(2)
  expect(localModel[1].prompt).toContain(question)
  expect(localModel[1].prompt).toContain('[1] ' + title)
  expect(localModel[1].prompt).toContain('Evidence')
  await button(page, '转为可编辑报告').click()
  await expect(page.getByPlaceholder('文档标题')).toHaveValue(question)
  const body = page.getByLabel('Markdown 正文')
  await expect(body).toHaveValue(answer)
  const corrected = answer + ' 已复核'
  await body.fill(corrected)
  await button(page, '预览').click()
  const report = (await exported(page, '保存并导出', 'docx')).join('\n')
  for (const text of [question, corrected, '引用来源', '[1] ' + title, '第 2 页', 'Evidence']) {
    expect(report).toContain(text)
  }
})

test('search a translated term locally and open the exact original passage', async ({
  page,
  title,
  paper,
  localModel,
}) => {
  await page.goto('/#/reader/' + paper.id)
  await button(page, '对照翻译').click()
  await page.getByLabel('下一页').click()
  await expect(page.getByLabel('页码')).toHaveValue('2')
  await button(page, '段落精读').click()
  await button(page, '分段翻译').click()
  await expect(page.getByLabel('校订第 1 段')).toHaveValue('证据示例')
  const requests = localModel.length
  await page.goto('/#/assistant')
  await page.locator('summary').filter({ hasText: '文献' }).click()
  await page.getByRole('checkbox', { name: title }).check()
  await page.getByPlaceholder('检索论文中的方法', { exact: false }).fill('证据示例')
  await button(page, '本地检索').click()
  const first = page.locator('details.rf-card').first()
  await expect(first.locator('summary')).toContainText('第 2 页 · 第 1 段')
  await first.locator('summary').click()
  await expect(first.locator('p')).toContainText('Evidence')
  await first.getByRole('link').click()
  await expect(page.locator('.pdf-sheet .is-target')).toBeVisible()
  await expect(page.locator('.passage.active')).toContainText('Evidence')
  await expect(page.getByLabel('页码')).toHaveValue('2')
  expect(localModel).toHaveLength(requests)
})
