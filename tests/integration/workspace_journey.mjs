// Launched once per backend session with a clean Chromium profile.
import { createHash } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import { createRequire } from 'node:module'

const require = createRequire(new URL('../browser/package.json', import.meta.url))
const { chromium, expect } = require('@playwright/test')
const [, , url, digest] = process.argv
const button = (scope, name) => scope.getByRole('button', { name })

async function openReport(page) {
  await page.goto(url + '#/projects/1', { waitUntil: 'domcontentloaded' })
  await expect(page.getByRole('region', { name: '最近阅读' })).toContainText('2 / 2 页')
  const resources = page.getByRole('region', { name: '项目资料' })
  await button(resources, '报告 1').click()
  await resources.getByRole('link', { name: /复核报告/ }).click()
  await expect(page.getByLabel('Markdown 正文')).toHaveValue(/二次复核/)
  await button(page, '版本历史 · v2').click()
  const history = page.getByRole('dialog', { name: '版本历史' })
  await button(history, /^v1/).click()
  await expect(history.getByText(/只读预览 · v1/)).toBeVisible()
  const figure = history.getByRole('img', { name: '曲线' })
  await expect.poll(() => figure.evaluate((img) => img.naturalWidth)).toBeGreaterThan(0)
  return history
}

async function checkArchive(history, page) {
  await history.locator('summary').filter({ hasText: '资料快照' }).click()
  await expect(history).toContainText('保存时的 PDF #2')
  await expect(history).toContainText('引用的 PDF #1')
  await expect(history).toContainText(digest)
  await history.getByLabel('历史版本导出格式').selectOption('json')
  const pending = page.waitForEvent('download')
  await button(history, '导出此版本').click()
  const snapshot = await readFile(await (await pending).path())
  expect(createHash('sha256').update(snapshot).digest('hex')).toBe(digest)
  return JSON.parse(snapshot).sources.runs[1].sha256
}

async function traceChart(history, page, csvDigest) {
  const summary = history.locator('summary').filter({ hasText: '曲线' })
  await summary.click()
  const address = await history.getByRole('link', { name: '打开来源' }).getAttribute('href')
  await summary.click()
  const chart = await page.context().newPage()
  await chart.goto(new URL(address, page.url()).href, { waitUntil: 'domcontentloaded' })
  const saved = chart.getByRole('dialog', { name: '保存与版本' })
  await expect(saved.getByLabel('图表名称')).toHaveValue('训练曲线')
  await button(saved, '打开此版本').click()
  await button(chart, '查看图表来源').click()
  await chart.getByLabel('来源实验').selectOption('2')
  await chart.locator('#plot-step').fill('3')
  await chart.locator('#plot-step').press('Enter')
  await expect(chart.locator('#plot-raw')).toHaveText('0.62')
  await button(chart, '查看原始记录').click()
  await expect(chart.locator('#source-row')).toHaveText('3,0.620')
  await expect(chart.locator('#source-line')).toHaveText('第 5 行')
  await expect(chart.locator('#source-column')).toHaveText('第 2 列')
  await expect(chart.locator('#source-hash')).toHaveText(csvDigest)
  const pending = chart.waitForEvent('download')
  await button(chart, '下载原始日志').click()
  const csv = await readFile(await (await pending).path())
  expect(createHash('sha256').update(csv).digest('hex')).toBe(csvDigest)
  await chart.close()
}

async function revisitSources(history, page) {
  await history.locator('summary').filter({ hasText: '实验记录' }).click()
  await history.getByRole('link', { name: '查看笔记原文' }).click()
  const note = page.getByRole('dialog', { name: '笔记原文' })
  await expect(note.locator('mark')).toHaveText('独立验证集')
  await button(note, '关闭原文').click()
  await history.locator('summary').filter({ hasText: '初版批注' }).click()
  await history.getByRole('link', { name: '打开来源' }).click()
  await expect(page.locator('.rf-text')).toContainText('Summary page A')
  await expect(page.getByLabel('页码', { exact: true })).toHaveValue('2')
  await expect(page.locator('.pdf-sheet i.is-target')).toHaveAttribute('data-annotation', '1')
}

const browser = await chromium.launch()
try {
  const context = await browser.newContext({ reducedMotion: 'reduce' })
  context.setDefaultTimeout(12000)
  await context.route(/^https?:/, (route) =>
    route.request().url().startsWith(url) ? route.continue() : route.abort(),
  )
  const page = await context.newPage()
  const history = await openReport(page)
  const csvDigest = await checkArchive(history, page)
  await traceChart(history, page, csvDigest)
  await revisitSources(history, page)
  console.log(
    'Verified report v1, CSV source, note excerpt and PDF v1 annotation | SHA-256 ' + digest,
  )
} finally {
  await browser.close()
}
