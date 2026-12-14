import { execFileSync } from 'node:child_process'
import { stat } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { expect, test } from '@playwright/test'

function populate(path) {
  const api = fileURLToPath(new URL('../../../apps/api', import.meta.url))
  const script = fileURLToPath(new URL('fixture.py', import.meta.url))
  const args = [
    'run',
    '--project',
    api,
    '--locked',
    '--no-sync',
    'python',
    '-W',
    'ignore',
    script,
    path,
  ]
  return JSON.parse(execFileSync('uv', args, { windowsHide: true, encoding: 'utf8' }))
}

test('transfer more than 100 MiB, cancel, preview, restore and revert', async ({ page }, info) => {
  const file = info.outputPath('library.sqlite3')
  const expected = populate(file)
  const { size } = await stat(file)
  expect(size).toBeGreaterThan(100 * 1024 ** 2)
  const create = await page.request.post('/api/projects', { data: { name: 'Before transfer' } })
  expect(create.ok()).toBe(true)
  await page.goto('/#/settings', { waitUntil: 'domcontentloaded' })
  const choose = () => page.getByLabel('工作库备份文件').setInputFiles(file)
  const chunks = []
  page.on('response', (response) => {
    if (response.url().includes('/chunks?offset=') && response.ok()) chunks.push(response.url())
  })
  const cancel = page.waitForResponse(
    (r) => r.url().includes('/transfers/') && r.request().method() === 'DELETE',
  )
  await choose()
  await page.getByRole('button', { name: '取消读取' }).click()
  expect((await cancel).status()).toBe(204)
  await expect(page.getByRole('button', { name: '选择备份文件' })).toBeEnabled()
  expect(await (await page.request.get('/api/papers')).json()).toHaveLength(0)
  chunks.length = 0

  await choose()
  const preview = page.getByRole('article', { name: '备份预检' })
  await expect(preview).toContainText(expected.hash, { timeout: 60_000 })
  await expect(preview).toContainText('无需重读文件')
  expect(chunks).toHaveLength(Math.ceil(size / (4 * 1024 ** 2)))
  expect(await (await page.request.get('/api/papers')).json()).toHaveLength(0)
  page.once('dialog', (dialog) => dialog.accept())
  await preview.getByRole('button', { name: '恢复所选备份' }).click()
  const previous = page.locator('.recovery code')
  await expect(previous).toBeVisible({ timeout: 45_000 })
  expect(chunks).toHaveLength(Math.ceil(size / (4 * 1024 ** 2)))
  const attachments = await (await page.request.get('/api/papers/1/attachments')).json()
  expect(attachments).toHaveLength(14)
  expect(attachments.map((item) => item.sha256)).toContain(expected.attachment)
  const backup = page.locator('.backup-item').filter({ hasText: await previous.textContent() })
  page.once('dialog', (dialog) => dialog.accept())
  await backup.getByRole('button', { name: '恢复', exact: true }).click()
  await expect
    .poll(async () => (await page.request.get('/api/projects')).text(), { timeout: 30_000 })
    .toContain('Before transfer')
  expect(await (await page.request.get('/api/papers')).json()).toHaveLength(0)
})
