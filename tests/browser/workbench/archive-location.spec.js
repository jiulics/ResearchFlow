import { test as base, expect } from '@playwright/test'
import { csv } from './fixtures.js'

const endpoint = '/api/experiment-details'
const test = base.extend({
  pair: async ({ request }, use) => {
    const runs = []
    try {
      for (const name of ['Linked run', 'Newest run']) {
        const created = await request.post('/api/runs', {
          multipart: { name, file: csv('epoch,score\n1,0.42\n') },
        })
        expect(created.status()).toBe(201)
        runs.push((await created.json()).id)
      }
      await use(runs)
    } finally {
      for (const id of runs) await request.delete('/api/runs/' + id)
    }
  },
})

test('the experiment workspace opens the correct archive record and saves only to that run', async ({
  page,
  request,
  pair,
}) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const [selected, other] = pair
  await page.goto('/#/experiments?run=' + selected, { waitUntil: 'domcontentloaded' })
  await expect(page.locator('[data-run-id="' + selected + '"]')).toBeChecked()
  await page.getByRole('main').getByRole('link', { name: '实验档案' }).click()
  await expect(page.locator('form h2')).toHaveText('Linked run')
  await expect(page).toHaveURL(new RegExp('/archive[?]run=' + selected + '$'))
  await page.getByLabel('实验备注').fill('Verified source')
  await page.getByRole('button', { name: '保存配置' }).click()
  await expect(page.getByText('配置已保存', { exact: true })).toBeVisible()
  const result = await (await request.get(endpoint)).json()
  expect(result[selected].notes).toBe('Verified source')
  expect(result[other]).toBeUndefined()
})

test('an archived deep link and browser back preserve drafts while invalid IDs do not open another editor', async ({
  page,
  request,
  pair,
}) => {
  const [archived, current] = pair
  expect((await request.put(endpoint + '/' + archived, { data: { archived: true } })).ok()).toBe(
    true,
  )
  const path = (id) => '/#/archive?run=' + id
  await page.goto(path(archived), { waitUntil: 'domcontentloaded' })
  const field = page.getByLabel('实验备注')
  await expect(page.locator('form h2')).toHaveText('Linked run')
  await expect(page.getByLabel('归档此实验')).toBeChecked()
  await field.fill('Unsaved draft')
  await page.goto(path(current))
  await expect(page.locator('form h2')).toHaveText('Newest run')
  await page.goBack()
  await expect(field).toHaveValue('Unsaved draft')
  await page.goto(path(987654321))
  await expect(page.getByText(/未找到链接中的实验/)).toBeVisible()
  await expect(field).toHaveCount(0)
  await page.getByRole('button', { name: 'Newest run', exact: true }).click()
  await expect(page.locator('form h2')).toHaveText('Newest run')
  await expect(page.getByText(/未找到链接中的实验/)).toHaveCount(0)
})

test('a removed training result never opens a remembered experiment silently', async ({
  page,
  pair,
}) => {
  const [first] = pair
  await page.goto('/#/experiments?run=' + first, { waitUntil: 'domcontentloaded' })
  const row = page.locator('[data-run-id="' + first + '"]')
  await expect(row).toBeChecked()
  await page.goto('/#/experiments?run=987654321')
  await expect(page.getByText(/未找到链接中的实验/)).toBeVisible()
  await expect(row).not.toBeChecked()
  await expect(page.getByRole('main').getByRole('link', { name: '实验档案' })).toHaveCount(0)
  await row.check()
  await expect(page.getByRole('main').getByRole('link', { name: '实验档案' })).toHaveAttribute(
    'href',
    new RegExp('/archive[?]run=' + first + '$'),
  )
})

test('switching linked experiments while the first request is pending follows the latest result', async ({
  page,
  pair,
}) => {
  const [first, second] = pair
  let finish
  const blocked = new Promise((resolve) => {
    finish = resolve
  })
  await page.route('**/api/runs/' + first, async (route) => {
    await blocked
    await route.continue()
  })
  const pending = page.waitForRequest('**/api/runs/' + first)
  await page.goto('/#/experiments?run=' + first, { waitUntil: 'domcontentloaded' })
  await pending
  await page.goto('/#/experiments?run=' + second)
  finish()
  await expect(page.locator('[data-run-id="' + second + '"]')).toBeChecked()
  await expect(page.locator('[data-run-id="' + first + '"]')).not.toBeChecked()
  await page.getByRole('main').getByRole('link', { name: '实验档案' }).click()
  await expect(page.locator('form h2')).toHaveText('Newest run')
})
