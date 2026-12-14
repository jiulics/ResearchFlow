import { expect, test } from '@playwright/test'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { readFile } from 'node:fs/promises'
import { createInterface } from 'node:readline'
import { fileURLToPath } from 'node:url'

import { paperFile, submitEditor } from './research-fixtures.js'

const apps = new URL('../../../apps/', import.meta.url)
const service = fileURLToPath(new URL('desktop/sidecar.py', apps))
const project = fileURLToPath(new URL('api', apps))
const sessionScript = new URL('desktop/src-tauri/src/session.js', apps)

async function startSession(child, page) {
  const output = createInterface({ input: child.stdout })
  child.stdin.write('researchflow-v1\n')
  for await (const line of output) {
    const match = /^READY (\d+) ([a-f0-9]{64})$/.exec(line)
    if (!match) continue
    const [, port, token] = match
    const script = await readFile(sessionScript, 'utf8')
    await page.addInitScript({
      content: script.replace('__PORT__', port).replace('__TOKEN__', token),
    })
    return 'http://127.0.0.1:' + port
  }
  throw new Error('The desktop service exited before opening the test workspace.')
}

async function readScan(page, origin) {
  await page.goto(origin + '/#/library')
  await page.locator('#import-papers').click()
  await page.locator('[name=papers]').setInputFiles(paperFile('Synthetic desktop study'))
  await submitEditor(page)
  const paper = page.locator('[data-paper-id]').filter({ hasText: 'Synthetic desktop study' })
  await paper.getByRole('link', { name: '阅读' }).click()
  await expect(page.locator('.pdf-sheet .rf-text')).toContainText('Introduction', {
    timeout: 15_000,
  })
  await page.getByLabel('下一页').click()
  await page.getByLabel('下一页').click()
  await expect(page.getByLabel('页码')).toHaveValue('3')
  await page.getByRole('button', { name: '文字', exact: true }).click()
  await page.getByRole('button', { name: /本地 OCR/ }).click()
  await expect(page.locator('.reader-side .rf-text-body')).toContainText(/RESEARCH|SYNTHETIC/i, {
    timeout: 90_000,
  })
}

async function exploreExample(page, origin) {
  const response = await page.goto(origin + '/#/tour', { waitUntil: 'domcontentloaded' })
  expect(response.headers()['content-security-policy']).toContain("default-src 'self'")
  await page.getByRole('button', { name: '打开临时工作区' }).click()
  await page.getByRole('link', { name: '从论文开始' }).click()
  await expect(page.locator('.pdf-sheet .is-target')).toBeVisible({ timeout: 15_000 })
  await expect(page.locator('.passage.active textarea')).toHaveValue(/相同的验证集划分/)
  page.once('dialog', (dialog) => dialog.accept())
  await page.getByRole('button', { name: '退出示例' }).click()
  await expect(page.getByRole('button', { name: '打开临时工作区' })).toBeVisible()
}

test('desktop session can explore the sample and recognize a scan under its resource policy', async ({
  page,
}) => {
  test.setTimeout(140_000)
  const child = spawn(
    'uv',
    [
      'run',
      '--project',
      project,
      '--locked',
      '--no-sync',
      'python',
      service,
      '--desktop',
      '--temporary',
    ],
    { windowsHide: true, stdio: ['pipe', 'pipe', 'inherit'] },
  )
  const stopped = once(child, 'exit')
  try {
    const origin = await startSession(child, page)
    const health = await page.request.get(origin + '/api/health')
    expect(health.status()).toBe(403)
    const blocked = []
    page.on('response', (response) => {
      if (response.status() === 403) blocked.push(new URL(response.url()).pathname)
    })
    await exploreExample(page, origin)
    await readScan(page, origin)
    expect(blocked).toEqual([])
  } finally {
    child.stdin.end()
    expect((await stopped)[0]).toBe(0)
  }
})
