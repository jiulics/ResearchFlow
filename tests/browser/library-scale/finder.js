import { expect } from '@playwright/test'

const waitForQuery = (page, q) =>
  page.waitForResponse(
    (r) =>
      new URL(r.url()).pathname === '/api/projects/search' && r.request().postDataJSON().q === q,
  )

async function responseSize(response, count) {
  expect(response.status()).toBe(200)
  const payload = await response.body()
  const { items } = JSON.parse(payload.toString())
  expect(items).toHaveLength(count)
  expect(
    items.every((row) => Object.keys(row).sort().join(',') === 'id,kind,name,version_id'),
  ).toBeTruthy()
  expect(payload.length).toBeLessThan(4000)
  return payload.length
}

export async function globalSearch(page) {
  const ready = waitForQuery(page, '')
  await page.keyboard.press('Control+k')
  const input = page.getByRole('combobox', { name: '搜索工作区' })
  await expect(input).toBeFocused()
  const opened = await responseSize(await ready, 2)
  const options = page.getByRole('listbox', { name: '匹配资料' }).getByRole('option')
  const query = 'visual cohort-03'
  const matches = waitForQuery(page, query)
  const start = Date.now()
  await input.fill(query)
  const bytes = await responseSize(await matches, 32)
  await expect(options).toHaveCount(32)
  const ms = Date.now() - start
  const href = 'https://doi.org/10.99999/synthetic-0000'
  const exact = waitForQuery(page, href)
  await input.fill(href)
  await responseSize(await exact, 1)
  await expect(options).toContainText('Synthetic study 0000')
  await input.press('Enter')
  const dialog = page.getByRole('dialog', { name: '文献详情' })
  await expect(dialog).toContainText('Synthetic study 0000')
  await dialog.getByLabel('关闭').click()
  await expect(page).not.toHaveURL(/paper=1/)
  await page.keyboard.press('Control+k')
  await input.fill(href)
  await expect(options).toContainText('Synthetic study 0000')
  await input.press('Enter')
  await expect(dialog).toContainText('Synthetic study 0000')
  await dialog.getByLabel('关闭').click()
  await expect(page).not.toHaveURL(/paper=1/)
  return { opened, bytes, ms }
}
