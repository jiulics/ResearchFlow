import { createHash } from 'node:crypto'
import { test, expect } from './research-fixtures.js'

// The PDF and paragraph layout can be ready while the annotation list is still in flight.
async function holdAnnotations(page, paper, number) {
  const path = '/api/papers/' + paper.id + '/annotations'
  const response = await page.request.post(path, {
    data: { page: number, text: '已有批注', rects: [[0.08, 0.25, 0.2, 0.04]] },
  })
  expect(response.status()).toBe(201)
  const { id, version_id } = await response.json()
  let resume
  const gate = new Promise((resolve) => {
    resume = resolve
  })
  await page.route(
    (url) => url.pathname === path,
    async (route) => {
      await gate
      await route.continue()
    },
  )
  return {
    resume,
    saved: page.locator('.pdf-sheet i[data-annotation="' + id + '"]'),
    reader: '/#/reader/' + paper.id + '?version=' + version_id + '&page=2',
  }
}

test('opening saved annotations after the paragraph cannot clear its linked highlight', async ({
  page,
  paper,
}) => {
  const { resume, saved, reader } = await holdAnnotations(page, paper, 2)
  const query = new URLSearchParams({
    paragraph: '1',
    digest: createHash('sha256').update('Evidence').digest('hex'),
    language: '中文',
  })
  const linked = page.locator('.pdf-sheet i.is-target')
  try {
    await page.goto(reader + '&' + query, { waitUntil: 'domcontentloaded' })
    await expect(page.locator('.passage.active')).toContainText('Evidence')
    await expect(linked).toBeInViewport()
    await expect(saved).toHaveCount(0)
  } finally {
    resume()
  }
  await expect(saved).toBeVisible()
  await expect(linked).toBeInViewport()
  await expect(page.locator('.passage.active')).toContainText('Evidence')
})

test('a late annotation response cannot rewind a reader who has already turned the page', async ({
  page,
  paper,
}) => {
  const { resume, saved, reader } = await holdAnnotations(page, paper, 1)
  try {
    await page.goto(reader, { waitUntil: 'domcontentloaded' })
    await expect(page.locator('.rf-text')).toContainText('Evidence')
    await page.getByLabel('上一页').click()
    await expect(page.locator('.rf-text')).toContainText('Introduction')
  } finally {
    resume()
  }
  await expect(saved).toBeVisible()
  await expect(page.getByLabel('页码', { exact: true })).toHaveValue('1')
})
