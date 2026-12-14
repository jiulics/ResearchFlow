import { createHash } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import { test, expect } from '@playwright/test'

const backups = '/api/backups'
const button = (scope, name) => scope.getByRole('button', { name, exact: true })

async function download(page) {
  const result = page.waitForResponse(
    (r) => r.url().endsWith(backups) && r.request().method() === 'POST',
  )
  await button(page, '创建备份').click()
  const { name } = await (await result).json()
  const item = page.locator('.backup-item').filter({ hasText: name })
  const pending = page.waitForEvent('download')
  await button(item, '下载').click()
  return {
    name: 'portable.sqlite3',
    mimeType: 'application/octet-stream',
    buffer: await readFile(await (await pending).path()),
  }
}

test('download, preview without mutation, confirm external restore, then recover the original', async ({
  page,
}) => {
  const draft = { kind: 'report', title: 'Portable archive', body: 'Saved snapshot' }
  const record = await (await page.request.post('/api/documents', { data: draft })).json()
  const path = '/api/documents/' + record.id
  const text = async () => (await (await page.request.get(path)).json()).body
  const installations = []
  page.on('request', (request) => {
    if (request.url().endsWith('/api/backups/import/restore')) installations.push(request.method())
  })
  try {
    await page.goto('/#/settings')
    const file = await download(page)
    const checksum = createHash('sha256').update(file.buffer).digest('hex')
    const updated = { ...record, body: 'Current library' }
    expect((await page.request.put(path, { data: updated })).ok()).toBe(true)
    await page.getByLabel('工作库备份文件').setInputFiles(file)
    const preview = page.getByRole('article', { name: '备份预检' })
    await expect(preview).toContainText('只读预检通过')
    await expect(preview).toContainText(checksum)
    await expect(preview).toContainText('报告')
    await expect(preview).toContainText('数据库版本')
    await page.evaluate(() => sessionStorage.setItem('rf.draft.note.7', 'Previous workspace'))
    expect(await text()).toBe(updated.body)
    await page.setViewportSize({ width: 390, height: 844 })
    expect(await preview.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
    page.once('dialog', (dialog) => dialog.dismiss())
    await button(preview, '恢复所选备份').click()
    expect(installations).toEqual([])
    expect(await page.evaluate(() => sessionStorage.getItem('rf.draft.note.7'))).toBe(
      'Previous workspace',
    )
    expect(await text()).toBe(updated.body)
    page.once('dialog', (dialog) => dialog.accept())
    await button(preview, '恢复所选备份').click()
    const recovery = page.locator('.recovery code')
    await expect(recovery).toHaveText(/^restore-\d+T\d+Z\.sqlite3$/)
    expect(installations).toEqual(['POST'])
    expect(await page.evaluate(() => sessionStorage.getItem('rf.draft.note.7'))).toBeNull()
    expect(await text()).toBe(draft.body)
    const label = await recovery.textContent()
    const item = page.locator('.backup-item').filter({ hasText: label })
    page.once('dialog', (dialog) => dialog.accept())
    await button(item, '恢复').click()
    await expect.poll(text).toBe(updated.body)
    await expect(recovery).not.toHaveText(label)
  } finally {
    await page.request.delete(path)
  }
})

test('reject an invalid external file before offering restore', async ({ page }) => {
  await page.goto('/#/settings')
  await page.getByLabel('工作库备份文件').setInputFiles({
    name: 'broken.sqlite3',
    mimeType: 'application/octet-stream',
    buffer: Buffer.from('synthetic'),
  })
  await expect(page.getByRole('alert')).toContainText('工作库结构或版本校验未通过')
  await expect(button(page, '恢复所选备份')).toHaveCount(0)
})
