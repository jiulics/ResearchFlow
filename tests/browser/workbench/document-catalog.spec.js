import { test, expect } from '@playwright/test'

const base = '/api/documents'
const button = (page, name) => page.getByRole('button', { name, exact: true })

test('visiting another note from a project does not replace an earlier unsaved draft', async ({
  page,
}) => {
  const ids = []
  const body = page.getByLabel('Markdown 正文')
  const visit = async (index) => {
    await page.goto('/#/overview')
    await expect(page.getByRole('link', { name: '体验完整项目' })).toBeVisible()
    await page.goto('/#/knowledge?id=' + ids[index])
  }
  try {
    for (const name of ['Alpha', 'Beta']) {
      const result = await page.request.post(base, {
        data: { kind: 'note', title: name, body: name },
      })
      ids.push((await result.json()).id)
    }
    await visit(0)
    await expect(body).toHaveValue('Alpha')
    await body.fill('Alpha pending')
    await visit(1)
    await expect(body).toHaveValue('Beta')
    await body.fill('Beta pending')
    await visit(0)
    await expect(body).toHaveValue('Alpha pending')
    await button(page, '保存笔记').click()
    await expect(page.getByText('已保存', { exact: true })).toBeVisible()
    await visit(1)
    await expect(body).toHaveValue('Beta pending')
    expect((await (await page.request.get(base + '/' + ids[1])).json()).body).toBe('Beta')
  } finally {
    for (const id of ids) await page.request.delete(base + '/' + id)
  }
})

test('paging and filtering keep unsaved Markdown, load one document, and avoid full library requests', async ({
  page,
}, info) => {
  const keys = []
  const prefix = 'Notebook ' + info.workerIndex + '-' + Date.now()
  const requests = []
  page.on('request', (request) => {
    const path = new URL(request.url()).pathname
    if (request.method() === 'GET' && ['/api/papers', base].includes(path)) requests.push(path)
  })
  try {
    for (let i = 0; i < 24; i++) {
      const entry = await page.request.post(base, {
        data: {
          title: prefix + ' / ' + String(i).padStart(2, '0'),
          kind: 'note',
          body: '## 测量记录\n\n' + 'Synthetic '.repeat(650) + 'Marker_' + i + '%',
        },
      })
      keys.push((await entry.json()).id)
    }
    await page.goto('/#/knowledge?id=' + keys[22], { waitUntil: 'domcontentloaded' })
    const body = page.getByLabel('Markdown 正文')
    await expect(body).toHaveValue(/Marker_22%$/)
    await body.fill('Unsaved change')
    const list = page.locator('.document-list')
    const filter = list.getByLabel('搜索笔记')
    await filter.fill(prefix)
    await expect(list).toContainText('共 24 篇笔记')
    const second = page.waitForResponse((r) => {
      const url = new URL(r.url())
      return url.pathname === base + '/catalog' && url.searchParams.get('page') === '2'
    })
    await button(list, '下一页').click()
    const response = await second
    expect((await response.body()).length).toBeLessThan(8000)
    expect((await response.json()).active).toBeUndefined()
    await expect(list.locator('.rf-card')).toHaveCount(4)
    await expect(body).toHaveValue('Unsaved change')
    await filter.fill('Ｍａｒｋｅｒ_3%')
    await expect(list.locator('.rf-card')).toHaveCount(1)
    await expect(list.locator('.rf-card')).toContainText(prefix + ' / 03')
    page.once('dialog', (dialog) => dialog.dismiss())
    await list.locator('.rf-card').click()
    await expect(body).toHaveValue('Unsaved change')
    await page.reload()
    await expect(body).toHaveValue('Unsaved change')
    await filter.fill('Marker_3%')
    await expect(list.locator('.rf-card')).toHaveCount(1)
    page.once('dialog', (dialog) => dialog.accept())
    await list.locator('.rf-card').click()
    await expect(body).toHaveValue(/Marker_3%$/)
    await page.setViewportSize({ width: 390, height: 844 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
    expect(requests).toEqual([])
  } finally {
    for (const id of keys) await page.request.delete(base + '/' + id)
  }
})
