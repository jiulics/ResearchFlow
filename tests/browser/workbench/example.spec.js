import { test, expect } from '@playwright/test'
import { readExport } from './read-export.js'

async function openSample(page) {
  await page.goto('/#/overview', { waitUntil: 'domcontentloaded' })
  await page.getByRole('link', { name: '体验完整项目' }).click()
  await page.getByRole('button', { name: '打开临时工作区' }).click()
  await expect(page.locator('.example-bar')).toBeVisible({ timeout: 15_000 })
  await expect(page.getByRole('link', { name: '从论文开始' })).toBeVisible()
}

async function exit(page) {
  page.once('dialog', (dialog) => dialog.accept())
  await page.getByRole('button', { name: '退出示例' }).click()
  await expect(page.locator('.example-bar')).toHaveCount(0)
  await expect(page.getByRole('button', { name: '打开临时工作区' })).toBeVisible()
}

test('open all six steps offline, edit and export a real Word report, leave the personal library intact', async ({
  page,
}, info) => {
  const errors = []
  page.on('pageerror', (err) => errors.push(err.message))
  const read = async (path) => (await page.request.get('/api/' + path, { maxRetries: 1 })).json()
  const inventory = async () => Promise.all(['runs', 'projects', 'papers', 'documents'].map(read))
  await page.goto('/#/overview', { waitUntil: 'domcontentloaded' })
  await expect(page.getByRole('link', { name: '体验完整项目' })).toBeVisible()
  const original = await inventory()
  const before = await page.evaluate(() => {
    sessionStorage.setItem('rf.draft.report', JSON.stringify({ id: 3000 }))
    return localStorage.getItem('researchflow.view.v1')
  })
  await openSample(page)
  const bar = page.locator('.example-bar')
  const step = (name) => bar.getByRole('link', { name }).click()
  await page.screenshot({ path: info.outputPath('example-wide.png') })
  await page.getByRole('link', { name: '从论文开始' }).click()
  const source = page.locator('.passage.active')
  await expect(source).toContainText('Both runs use the same validation split')
  await expect(source.getByRole('textbox')).toHaveValue(/相同的验证集划分/)
  await expect(page.locator('.pdf-sheet .is-target')).toBeVisible()
  await page.screenshot({ path: info.outputPath('example-paper.png') })
  await step('阅读笔记')
  await expect(page.getByLabel('Markdown 正文')).toHaveValue(/训练种子/)
  await step('实验对比')
  await expect(page.locator('#epoch')).toHaveValue('74')
  await page.locator('[data-source-id]').filter({ hasText: '0.7030' }).click()
  await expect(page.locator('#source-line')).toContainText('75')
  await page.keyboard.press('Escape')
  await step('科研绘图')
  const versions = page.getByRole('dialog', { name: '保存与版本' })
  await expect(versions).toContainText('验证集指标随训练轮次的变化 · v1')
  await versions.getByRole('button', { name: '打开此版本' }).click()
  await expect(page.locator('#plot-preview')).toBeVisible({ timeout: 15000 })
  await step('核对差值')
  await expect(page.locator('.comparison strong')).toHaveText('0.1166')
  await page.reload()
  await expect(page.locator('.comparison strong')).toHaveText('0.1166')
  await page.screenshot({ path: info.outputPath('example-analysis.png') })
  await step('导出报告')
  const body = page.getByLabel('Markdown 正文')
  await expect(body).toHaveValue(/0.1166/)
  await expect(body).toHaveValue(/验证集指标随训练轮次的变化 · v1/)
  await page.getByRole('button', { name: '预览', exact: true }).click()
  const preview = page.locator('.rf-preview')
  await expect(preview.locator('table tbody tr')).toHaveCount(2)
  await expect(preview.locator('table')).toContainText('0.7264')
  await expect(preview.getByRole('img', { name: /验证集指标随训练轮次的变化/ })).toBeVisible()
  await page.screenshot({ path: info.outputPath('example-report.png') })
  await page.getByRole('button', { name: '编辑', exact: true }).click()
  await body.fill((await body.inputValue()) + '\n\n已核对')
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: '保存并导出' }).click()
  const file = await download
  expect(file.suggestedFilename()).toBe('果园目标检测 · 实验简报.docx')
  const paragraphs = await readExport(file, 'docx')
  expect(paragraphs.join('\n')).toContain('已核对')
  expect(paragraphs.join('\n')).toContain('0.1166')
  await exit(page)
  expect(await inventory()).toEqual(original)
  expect(await page.evaluate(() => localStorage.getItem('researchflow.view.v1'))).toEqual(before)
  expect(await page.evaluate(() => sessionStorage.getItem('rf.draft.report'))).toBe('{"id":3000}')
  expect(errors).toEqual([])
})

test('the guide fits a phone and an expired session cannot fall back to the personal library', async ({
  page,
}, info) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await openSample(page)
  await page.screenshot({ path: info.outputPath('example-mobile.png'), fullPage: true })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  await page.evaluate(() => sessionStorage.removeItem('researchflow.sample'))
  await page.reload()
  await expect(page.getByRole('alert')).toContainText('示例已结束')
  await page.getByRole('button', { name: '返回个人工作区' }).click()
  await expect(page.getByRole('button', { name: '打开临时工作区' })).toBeVisible()
})
