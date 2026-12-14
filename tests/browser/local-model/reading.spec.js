import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { test, expect } from '@playwright/test'
import { readExport } from '../workbench/read-export.js'

const url = process.env.RESEARCHFLOW_TEST_MODEL_URL
const model = process.env.RESEARCHFLOW_TEST_MODEL_NAME

test('check one source, model reply, editable Word text and exact paragraph return', async ({
  page,
  request,
}, info) => {
  test.skip(!url || !model, 'Specify a local, key-free chat model to run this acceptance case.')
  const address = new URL(url)
  expect(['127.0.0.1', 'localhost', '[::1]']).toContain(address.hostname)
  expect(address.username + address.password + address.search).toBe('')
  const root = fileURLToPath(new URL('../../../apps/api/', import.meta.url))
  const buffer = execFileSync(
    'uv',
    ['run', '--no-sync', '--locked', 'python', 'tests/parallel_pdf.py'],
    { cwd: root, windowsHide: true },
  )
  const pdf = await request.post('/api/papers/import', {
    multipart: { file: { name: 'two.pdf', buffer, mimeType: 'application/pdf' } },
  })
  expect(pdf.ok()).toBe(true)
  const paper = await pdf.json()
  expect((await request.put('/api/model', { data: { model, url } })).ok()).toBe(true)
  await page.goto('/#/reader/' + paper.id)
  const button = (name) => page.getByRole('button', { name, exact: true })
  await button('问答').click()
  const qa = page.getByRole('region', { name: '选段问答' })
  const label = qa.locator('label').filter({ hasText: '93.5%' })
  await label.getByRole('checkbox').check()
  await qa
    .getByLabel('关于选段的问题')
    .fill('所选原文报告的准确率是多少？只给数值、百分号和本次来源编号。')
  const finished = page.waitForResponse(
    (r) => r.url().endsWith('/api/assistant') && r.request().method() === 'POST',
    { timeout: 135_000 },
  )
  await button('根据选段回答').click()
  const reply = await finished
  expect(reply.ok()).toBe(true)
  const analysis = await reply.json()
  expect(analysis.details.checks.warnings).toEqual([])
  expect(analysis.evidence).toHaveLength(1)
  expect(analysis.evidence[0].text).toBe('Accuracy was 93.5% [12].')
  await expect(qa.locator('.rf-preview')).toContainText('93.5%')
  await expect(qa.locator('.rf-preview')).toContainText('[1]')
  await qa.getByRole('link', { name: /在助手中/ }).click()
  await button('转为可编辑报告').click()
  const download = page.waitForEvent('download')
  await button('保存并导出').click()
  const file = await download
  const text = (await readExport(file, 'docx')).join('\n')
  expect(text).toContain('93.5%')
  expect(text).toContain('Accuracy was 93.5% [12].')
  await file.saveAs(info.outputPath('answer.docx'))
  const source = page.locator('details').filter({ hasText: '第 1 页' }).last()
  await source.locator('summary').click()
  await source.getByRole('link', { name: /打开来源/ }).click()
  await expect(page).toHaveURL(
    new RegExp('paragraph=' + analysis.details.reading.paragraphs[0].index + '&digest='),
  )
  await expect(page.locator('.pdf-sheet .is-target')).toBeVisible()
  await page.screenshot({ path: info.outputPath('source.png') })
})
