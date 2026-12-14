import { test as base, expect } from '@playwright/test'
import { execFileSync } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import { fileURLToPath } from 'node:url'

export { expect }

export function paperFile(title, revision = 'v1', scans = 1) {
  const script = fileURLToPath(new URL('./sample_pdf.py', import.meta.url))
  const project = fileURLToPath(new URL('../../../apps/api', import.meta.url))
  const args = [
    'run',
    '--project',
    project,
    '--locked',
    '--no-sync',
    'python',
    script,
    title,
    revision,
    String(scans),
  ]
  return {
    name: `synthetic-${revision}.pdf`,
    mimeType: 'application/pdf',
    buffer: execFileSync('uv', args, { windowsHide: true }),
  }
}

export async function submitEditor(page) {
  const modal = page.locator('.editor-dialog')
  await modal.locator('button[type=submit]').click()
  await expect(modal).toBeHidden()
}

export async function createProject(page, name) {
  await page.goto('/#/projects')
  await page.locator('#new-project').click()
  await page.locator('[name=project-name]').fill(name)
  await page.locator('[name=project-description]').fill('Synthetic project for local tests')
  await submitEditor(page)
  const card = page.locator('[data-project-id]').filter({ hasText: name })
  await expect(card).toBeVisible()
  return card
}

export const test = base.extend({
  title: async ({ page }, use) => {
    const created = []
    const errors = []
    page.on('pageerror', (error) => errors.push(error.message))
    page.on('response', (response) => {
      if (response.status() !== 201 || response.request().method() !== 'POST') return
      const match = new URL(response.url()).pathname.match(
        /^\/api\/(papers|projects|folders|tags|documents)(?:\/import)?$/,
      )
      if (match) created.push(response.json().then((item) => ({ ...item, kind: match[1] })))
    })
    try {
      await use('ResearchFlow ' + randomUUID().slice(0, 8))
    } finally {
      for (const item of (await Promise.all(created)).reverse()) {
        if (item.duplicate || !Number.isSafeInteger(item.id)) continue
        const url = `/api/${item.kind}/${item.id}`
        const result = await page.request.delete(url)
        if (result.status() === 404) continue
        expect(result.ok()).toBe(true)
        if (['papers', 'projects'].includes(item.kind)) {
          expect((await page.request.delete(url + '?permanent=true')).ok()).toBe(true)
        }
      }
      expect(errors).toEqual([])
    }
  },
  paper: async ({ page, title }, use) => {
    await page.goto('/#/library')
    const file = paperFile(title)
    await page.locator('#import-papers').click()
    await page.locator('[name=papers]').setInputFiles(file)
    await submitEditor(page)
    const row = page.locator('[data-paper-id]').filter({ hasText: title })
    await expect(row).toBeVisible()
    const id = Number(await row.getAttribute('data-paper-id'))
    await use({ row, id, file })
  },
  reader: async ({ paper, page }, use) => {
    await paper.row.getByRole('link', { name: '阅读' }).click()
    const sheet = page.locator('.pdf-sheet')
    await expect(sheet.locator('.rf-text')).toContainText('Introduction', { timeout: 15_000 })
    await use(sheet)
  },
})
