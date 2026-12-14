import { createServer } from 'node:http'
import { once } from 'node:events'
import { test as base, expect } from './research-fixtures.js'

export { expect }
export const button = (page, name) => page.getByRole('button', { name, exact: true })

export const test = base.extend({
  translation: async ({ page, paper }, use) => {
    const api = page.request
    const original = await (await api.get('/api/model')).json()
    expect(original.key_saved).toBe(false)
    const local = createServer(async (req, res) => {
      const parts = []
      for await (const part of req) parts.push(part)
      const prompt = JSON.parse(Buffer.concat(parts)).messages[1].content
      const content = '译文 ' + prompt
      res.writeHead(200, { 'Content-Type': 'application/json' })
      res.end(JSON.stringify({ choices: [{ message: { content } }] }))
    })
    local.listen(0, '127.0.0.1')
    await once(local, 'listening')
    try {
      const model = { url: 'http://127.0.0.1:' + local.address().port + '/v1', model: 'synthetic' }
      expect((await api.put('/api/model', { data: model })).ok()).toBe(true)
      const info = await (await api.get('/api/papers/' + paper.id)).json()
      const url = '/#/reader/' + paper.id + '?version=' + info.version_id
      const path = '/api/reading/' + paper.id + '/' + info.version_id
      async function seed(page, language = '中文', base = path) {
        const job = await api.post(base + '/translate', {
          data: { page, language, paragraphs: true },
        })
        expect(job.ok()).toBe(true)
        const work = '/api/work/' + (await job.json()).id
        await expect.poll(async () => (await (await api.get(work)).json()).state).toBe('done')
      }
      async function open(target = url) {
        await page.goto(target, { waitUntil: 'domcontentloaded' })
        await button(page, '对照翻译').click()
      }
      await seed(1)
      await use({ model, url, path, paper, seed, open, field: page.getByLabel('校订译文') })
    } finally {
      local.closeAllConnections()
      local.close()
      expect((await api.put('/api/model', { data: original })).ok()).toBe(true)
    }
  },
})
