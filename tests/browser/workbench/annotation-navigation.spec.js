import { test, expect, paperFile } from './research-fixtures.js'

// Keep real responses and control only the order in which the browser receives them.
async function pauseRequest(page, pattern) {
  let resume
  const gate = new Promise((resolve) => {
    resume = resolve
  })
  await page.route(pattern, async (route) => {
    await gate
    await route.continue()
  })
  return { started: page.waitForRequest(pattern), resume }
}

test('a delayed annotation filter cannot cancel opening the historical PDF', async ({
  page,
  paper,
  title,
}) => {
  const path = '/api/papers/' + paper.id
  const mark = await page.request.post(path + '/annotations', {
    data: { page: 2, quote: 'Evidence', text: '历史证据', rects: [[0.07, 0.08, 0.24, 0.05]] },
  })
  expect(mark.ok()).toBe(true)
  const original = await mark.json()
  const revision = await page.request.post(path + '/versions', {
    multipart: { file: paperFile(title, 'v2') },
  })
  expect(revision.ok()).toBe(true)
  await page.goto('/#/annotations', { waitUntil: 'domcontentloaded' })
  const card = page.locator('[data-annotation-id="' + original.id + '"]')
  await expect(card).toContainText('历史版本')
  const query = page.getByLabel('搜索全部批注')
  const term = title.slice(-8)
  const search = await pauseRequest(page, new RegExp('/api/annotations\\?q=' + term))
  const reader = await pauseRequest(page, /\/ReaderPage(?:-[\w-]+\.js|\.vue)(?:\?|$)/)
  try {
    await query.fill(term)
    await page.getByRole('button', { name: '查找', exact: true }).click()
    await search.started
    await expect(page.locator('.annotation-count')).toContainText('检索中')
    await card.getByRole('link', { name: '定位原文' }).click()
    await reader.started
    search.resume()
    await expect(page.locator('.annotation-count')).toContainText('1 条批注')
  } finally {
    search.resume()
    reader.resume()
  }
  await expect(page.locator('.rf-text')).toContainText('example v1')
  await expect(page.getByLabel('页码', { exact: true })).toHaveValue('2')
  await expect(page.locator('.pdf-sheet i.is-target')).toHaveAttribute(
    'data-annotation',
    String(original.id),
  )
  await page.goBack()
  await expect(query).toHaveValue(term)
  await expect(card).toContainText('历史版本')
})
