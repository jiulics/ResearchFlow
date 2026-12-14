import { test, expect } from '@playwright/test'
import { globalSearch } from './finder.js'

import {
  openOutsideFirstPage,
  selectAcrossPages,
  verifyFilteredImport,
  verifyLatestSearch,
  verifyMergeAcrossPages,
} from './workflows.js'

function syntheticPapers() {
  return Array.from({ length: 1200 }, (_, i) => {
    const key = String(i).padStart(4, '0')
    return {
      type: 'article-journal',
      title: 'Synthetic study ' + key,
      author: [
        { family: i % 3 === 0 ? 'Lin' : 'Chen', given: 'Mei' },
        { literal: '研究者 ' + (i % 37) },
      ],
      issued: { 'date-parts': [[2001 + (i % 20)]] },
      DOI: '10.99999/synthetic-' + key,
      URL: 'https://example.invalid/archive/' + key,
      'container-title': 'Synthetic Methods',
      keyword: [
        'Synthetic',
        'cohort-' + String(i % 20).padStart(2, '0'),
        ...(i % 2 ? [] : ['Even']),
        ...(i % 3 ? [] : ['Triad']),
      ],
      abstract: 'Synthetic visual benchmark for local retrieval and classification. '.repeat(10),
      note: '手工笔记 ' + key,
    }
  })
}

async function rowsReady(page, count) {
  await page.waitForFunction(
    (count) =>
      document.querySelector('.paper-export small')?.textContent.trim() === count + ' 篇文献' &&
      document.querySelectorAll('[data-paper-id]').length === Math.min(50, count),
    count,
  )
}

async function importBatch(page, records, expected) {
  await page.locator('#import-papers').click()
  await page.locator('[name=papers]').setInputFiles({
    name: 'synthetic.json',
    mimeType: 'application/json',
    buffer: Buffer.from(JSON.stringify(records)),
  })
  const reply = page.waitForResponse(
    (r) => new URL(r.url()).pathname === '/api/bibliography/import',
  )
  const start = Date.now()
  await page.getByRole('button', { name: '开始导入' }).click()
  const response = await reply
  expect(response.status()).toBe(201)
  await page.getByRole('dialog').waitFor({ state: 'hidden' })
  await rowsReady(page, records.length)
  const ms = Date.now() - start
  const data = await response.body()
  const { imported, duplicates } = JSON.parse(data.toString())
  expect([imported, duplicates]).toEqual([expected, records.length - expected])
  return { ms, bytes: data.length }
}

async function measureLibrary(page) {
  await page.reload({ waitUntil: 'domcontentloaded' })
  await rowsReady(page, 1200)
  return page.evaluate(() => {
    const entries = performance
      .getEntriesByType('resource')
      .filter((e) => /^\/api\/papers(?:\/search)?$/.test(new URL(e.name).pathname))
    return {
      ms: Math.round(performance.now()),
      bytes: entries.reduce((n, e) => n + e.decodedBodySize, 0),
    }
  })
}

async function search(page, query, count) {
  const start = Date.now()
  await page.locator('#paper-search').fill(query)
  await rowsReady(page, count)
  return Date.now() - start
}

test('1,200 synthetic CSL entries, duplicates and search', async ({ page, request }) => {
  test.setTimeout(120_000)
  const records = syntheticPapers()
  const errors = []
  const fullReads = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('request', (r) => {
    if (r.method() === 'GET' && new URL(r.url()).pathname === '/api/papers') fullReads.push(r.url())
  })
  await page.goto('/#/library', { waitUntil: 'domcontentloaded' })
  const first = await importBatch(page, records, 1200)
  const repeat = await importBatch(page, records, 0)
  const ready = []
  const latency = []
  for (let i = 0; i < 3; i++) ready.push(await measureLibrary(page))
  for (let i = 0; i < 3; i++) {
    latency.push(await search(page, 'visual cohort-03', 60))
    latency.push(await search(page, 'Even', 600))
  }
  const finder = await globalSearch(page)
  console.log(JSON.stringify({ first, repeat, ready, latency, finder }))
  expect(first.bytes).toBeLessThan(100)
  expect(repeat.bytes).toBeLessThan(100)
  for (const sample of ready) {
    expect(sample.bytes).toBeGreaterThan(0)
    expect(sample.bytes).toBeLessThan(24000)
  }
  await selectAcrossPages(page, request, records)
  await verifyLatestSearch(page)
  await openOutsideFirstPage(page)
  await verifyFilteredImport(page)
  await verifyMergeAcrossPages(page, request)
  expect(fullReads).toEqual([])
  expect(errors).toEqual([])
})
