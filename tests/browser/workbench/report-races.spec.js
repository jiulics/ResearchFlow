import { readFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { expect } from '@playwright/test'
import { test, docs, button, text, revisions, visit, delayed } from './report-race-fixtures.js'

const hash = (bytes) => createHash('sha256').update(bytes).digest('hex')

async function versionOne(page, doc) {
  await button(page, /版本历史/).click()
  const modal = revisions(page)
  await button(modal, /^v1/).click()
  await expect(modal.locator('article')).toHaveText(doc.title + ' v1')
  return modal
}

test('history and downloads stay attached to the open report', async ({ page, pair }) => {
  const [a, b] = pair
  await versionOne(page, a)
  await visit(page, b)
  await expect(revisions(page)).toBeHidden()
  const modal = await versionOne(page, b)
  await modal.getByLabel('历史版本导出格式').selectOption('json')
  const pending = page.waitForEvent('download')
  await button(modal, '导出此版本').click()
  const file = await pending
  expect(file.suggestedFilename()).toBe('Beta-v1.json')
  const snapshot = JSON.parse(await readFile(await file.path(), 'utf8'))
  expect(snapshot.document.body).toBe('Beta v1')
  expect((await (await page.request.get(docs + a.id)).json()).body).toBe('Alpha v2')
})

test('a late restore cannot replace newer work in another report', async ({ page, pair }) => {
  const [a, b] = pair
  const modal = await versionOne(page, a)
  const hold = await delayed(page, docs + a.id + '/versions/1/restore')
  try {
    page.once('dialog', (dialog) => dialog.accept())
    await button(modal, '恢复为新版本').click()
    await hold.ready
    await visit(page, b)
    await expect(modal).toBeHidden()
    await text(page).fill('New work in B')
    await hold.finish()
    await expect(text(page)).toHaveValue('New work in B')
    expect((await (await page.request.get(docs + a.id)).json()).version).toBe(3)
    expect((await (await page.request.get(docs + b.id)).json()).version).toBe(2)
  } finally {
    hold.release()
  }
})

async function insert(page, chart) {
  await page.getByLabel('选择图表版本').selectOption({ label: chart.name + ' · v1' })
  await button(page, '插入图表与来源').click()
}

for (const phase of ['image', 'registration']) {
  test('late chart ' + phase + ' never changes another report', async ({ page, chart, pair }) => {
    const url = phase === 'image' ? '/api/plots/saved/' + chart.id + '/image' : '/api/figures'
    const hold = await delayed(page, url)
    try {
      await insert(page, chart)
      await hold.ready
      await visit(page, pair[1])
      await hold.finish()
      await expect(text(page)).toHaveValue('Beta v2')
      await expect(page.getByText(/引用来源/)).toHaveCount(0)
      await button(page, '保存报告').click()
      await expect(page.getByText('已保存', { exact: true })).toBeVisible()
      const stored = await (await page.request.get(docs + pair[1].id)).json()
      expect(stored).toMatchObject({ body: 'Beta v2', version: 2, evidence: [], runs: [] })
    } finally {
      hold.release()
    }
  })
}

test('a chart, its evidence and the latest edits reach one snapshot', async ({
  page,
  chart,
  pair,
}) => {
  const hold = await delayed(page, '/api/figures')
  const save = button(page, '保存报告')
  try {
    await insert(page, chart)
    await hold.ready
    await text(page).fill('Typed while waiting')
    await expect(save).toBeDisabled()
    await expect(button(page, '保存并导出')).toBeDisabled()
    await hold.finish()
    await expect(text(page)).toHaveValue(/^Typed while waiting[\s\S]*rf-image:\d+/)
    await save.click()
    await expect(button(page, /版本历史.*v3/)).toBeEnabled()
    const snapshot = await (await page.request.get(docs + pair[0].id + '/versions/3')).json()
    const image = await page.request.get('/api/plots/saved/' + chart.id + '/image')
    expect(snapshot.sources.images[0].sha256).toBe(hash(await image.body()))
    expect(snapshot.sources.plots[0].id).toBe(chart.id)
    expect(snapshot.document.evidence).toMatchObject([{ kind: 'plot', id: chart.id }])
    expect(snapshot.document.runs).toEqual([chart.sources[0].id])

    await text(page).fill('New v4 body')
    await expect(page.getByText('当前修改尚未保存', { exact: true })).toBeVisible()
    await save.click()
    await button(page, /版本历史.*v4/).click()
    const modal = revisions(page)
    await button(modal, /^v3/).click()
    await expect(modal.locator('article img')).toBeVisible()
    await modal.getByLabel('历史版本导出格式').selectOption('md')
    const download = page.waitForEvent('download')
    await button(modal, '导出此版本').click()
    const markdown = await readFile(await (await download).path(), 'utf8')
    const encoded = markdown.match(/data:image\/png;base64,([^)]+)/)[1]
    expect(hash(Buffer.from(encoded, 'base64'))).toBe(snapshot.sources.images[0].sha256)
    expect(markdown).toContain('Typed while waiting')
    expect(markdown).toContain(chart.sources[0].sha256)
    expect(markdown).not.toContain('New v4 body')
    expect((await (await page.request.get(docs + pair[0].id)).json()).version).toBe(4)
  } finally {
    hold.release()
  }
})

test('a deep link opened during a save wins after the receipt', async ({ page, pair }) => {
  const [a, b] = pair
  const hold = await delayed(page, docs + a.id)
  try {
    await text(page).fill('Updated A')
    await button(page, '保存报告').click()
    await hold.ready
    await page.goto('/#/reports?id=' + b.id, { waitUntil: 'domcontentloaded' })
    await hold.finish()
    await expect(text(page)).toHaveValue('Beta v2')
    await expect(page).toHaveURL('/#/reports?id=' + b.id)
    expect((await (await page.request.get(docs + a.id)).json()).body).toBe('Updated A')
  } finally {
    hold.release()
  }
})

test('rapid report links and browser back honor the last document', async ({ page, pair }) => {
  const [a, b] = pair
  const hold = await delayed(page, docs + b.id)
  try {
    await page.goto('/#/reports?id=' + b.id)
    await hold.ready
    await page.goto('/#/reports?id=' + a.id)
    await page.goto('/#/reports?id=' + b.id)
    await page.goBack()
    await expect(page).toHaveURL('/#/reports?id=' + a.id)
    await hold.finish()
    await expect(text(page)).toBeEnabled()
    await expect(text(page)).toHaveValue('Alpha v2')
    await page.goForward()
    await expect(text(page)).toHaveValue('Beta v2')
  } finally {
    hold.release()
  }
})

for (const timing of ['before', 'after']) {
  test(
    'returning ' + timing + ' a late save keeps the correct revision and later edits',
    async ({ page, pair }) => {
      const data = { kind: 'note', title: 'Gamma', body: 'Independent note' }
      const note = await (await page.request.post('/api/documents', { data })).json()
      const hold = await delayed(page, docs + pair[0].id)
      try {
        await text(page).fill('Saved as v3')
        await button(page, '保存报告').click()
        await hold.ready
        const path = '/#/knowledge?id=' + note.id
        await page.goto(path)
        await expect(text(page)).toHaveValue('Independent note')
        if (timing === 'after') await hold.finish()
        await expect(page).toHaveURL(path)
        await page.goBack()
        await expect(text(page)).toHaveValue('Saved as v3')
        await expect(button(page, /版本历史.*v3/)).toBeEnabled()
        await expect(button(page, '另存为副本')).toBeHidden()
        await text(page).fill('Draft after returning')
        if (timing === 'before') await hold.finish()
        await page.reload()
        await expect(text(page)).toHaveValue('Draft after returning')
        await expect(button(page, /版本历史.*v3/)).toBeEnabled()
      } finally {
        hold.release()
        await page.request.delete(docs + note.id)
      }
    },
  )
}
