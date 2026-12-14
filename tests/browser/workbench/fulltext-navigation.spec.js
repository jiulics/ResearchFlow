import { test, expect } from './research-fixtures.js'

test('a late match must not jump back after the user changes the PDF page', async ({
  page,
  paper,
}) => {
  const version = (await (await page.request.get('/api/papers/' + paper.id)).json()).version_id
  let release
  const block = new Promise((resolve) => {
    release = resolve
  })
  await page.route('**/paragraphs/2', async (route) => {
    const data = await route.fetch()
    await block
    await route.fulfill({ response: data })
  })
  const started = page.waitForRequest('**/paragraphs/2')
  await page.goto('/#/reader/' + paper.id + '?version=' + version + '&page=2&find=Evidence')
  await started
  await page.getByLabel('上一页').click()
  await expect(page.getByLabel('页码')).toHaveValue('1')
  const returned = page.waitForResponse('**/paragraphs/2')
  release()
  await returned
  await expect(page.locator('.pdf-sheet .rf-text')).toContainText('Introduction')
  await expect(page.getByLabel('页码')).toHaveValue('1')
  await expect(page.locator('.pdf-sheet .is-target')).toHaveCount(0)
})
