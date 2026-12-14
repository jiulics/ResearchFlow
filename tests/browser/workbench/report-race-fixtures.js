import { expect, test as base } from '@playwright/test'
import { csv } from './fixtures.js'

export const docs = '/api/documents/'
export const button = (s, name) => s.getByRole('button', { name, exact: typeof name === 'string' })
export const text = (p) => p.getByLabel('Markdown 正文')
export const revisions = (p) => p.getByRole('dialog', { name: '版本历史' })

export async function visit(page, item) {
  await page.goto('/#/reports?id=' + item.id, { waitUntil: 'domcontentloaded' })
  await expect(page.locator('.rf-title')).toHaveValue(item.title)
}

export const test = base.extend({
  pair: async ({ page, request }, use) => {
    const reports = []
    const project = await (
      await request.post('/api/projects', { data: { name: 'Report revisions' } })
    ).json()
    try {
      for (const name of ['Alpha', 'Beta']) {
        const data = { kind: 'report', title: name, body: name + ' v1', project_id: project.id }
        const initial = await (await request.post('/api/documents', { data })).json()
        const updated = await request.put(docs + initial.id, {
          data: { ...initial, body: name + ' v2' },
        })
        expect(updated.ok()).toBe(true)
        reports.push(await updated.json())
      }
      await visit(page, reports[0])
      await use(reports)
    } finally {
      for (const { id } of reports) await request.delete(docs + id)
      await request.delete('/api/projects/' + project.id)
      await request.delete('/api/projects/' + project.id + '?permanent=true')
    }
  },
  chart: async ({ request }, use) => {
    const multipart = { name: 'Chart source', file: csv('epoch,score\n1,1\n2,3\n') }
    const run = await (await request.post('/api/runs', { multipart })).json()
    try {
      const data = {
        name: 'Trial ' + run.id,
        config: { metric: 'score', series: [{ id: run.id }], dpi: 96 },
      }
      const result = await request.post('/api/plots/saved', { data })
      expect(result.ok()).toBe(true)
      await use(await result.json())
    } finally {
      await request.delete('/api/runs/' + run.id)
    }
  },
})

export async function delayed(page, url) {
  let release, start
  const gate = new Promise((resolve) => (release = resolve))
  const ready = new Promise((resolve) => (start = resolve))
  await page.route(
    '**' + url,
    async (route) => {
      const response = await route.fetch()
      start()
      await gate
      await route.fulfill({ response })
    },
    { times: 1 },
  )
  async function finish() {
    const received = page.waitForResponse((response) => new URL(response.url()).pathname === url)
    release()
    await (await received).finished()
    await page.evaluate(
      () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))),
    )
  }
  return { ready, finish, release }
}
