import { test, expect } from '@playwright/test'
import { createHash } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

const metric = 'metrics/mAP50-95(B)'
const metadata = { dataset: 'Orchard-demo', seed: '42', evaluation: '验证集 640×640' }
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex')
const sourceButton = (page, run) => page.locator(`[data-source-id="${run.id}"]`)

async function upload(page, name, file, fields = {}) {
  await page.locator('#open-import').click()
  const form = page.locator('#import-dialog')
  await form.locator('[name=file]').setInputFiles(file)
  for (const [key, value] of Object.entries({ name, ...fields })) {
    await form.locator(`[name=${key}]`).fill(value)
  }
  const pending = page.waitForResponse(r =>
    new URL(r.url()).pathname === '/api/runs' && r.request().method() === 'POST',
  )
  await form.locator('#submit-import').click()
  return pending
}

async function importRun(page, name, file, fields) {
  const bytes = typeof file === 'string' ? await readFile(file) : file.buffer
  const response = await upload(page, name, file, fields)
  expect(response.status()).toBe(201)
  const { id, sha256: hash } = await response.json()
  expect(hash).toBe(sha256(bytes))
  await expect(page.locator('#import-dialog')).toBeHidden()
  await expect(page.locator(`[data-run-id="${id}"]`)).toBeChecked()
  return { id, name, hash, lines: bytes.toString('utf8').trimEnd().split(/\r?\n/) }
}

async function selectEpoch(page, epoch) {
  const input = page.locator('#epoch')
  await input.fill(String(epoch))
  await input.press('Enter')
  await expect(input).toHaveValue(String(epoch))
}

async function downloadTable(page) {
  const pending = page.waitForEvent('download')
  await page.locator('#export').click()
  const bytes = await readFile(await (await pending).path())
  expect(bytes.subarray(0, 3).toString('hex')).toBe('efbbbf')
  const [header, ...rows] = bytes.subarray(3).toString('utf8').trimEnd().split(/\r?\n/)
  expect(header).toBe('run_id,name,dataset,seed,evaluation,epoch,metric,value,filename,line,column,sha256')
  // These fixtures contain no commas, quotes or line breaks in individual fields.
  return rows.map(row => {
    const fields = row.split(',').map(field => field.replace(/^"(.*)"$/, '$1'))
    if (fields[7] !== '') fields[7] = Number(fields[7])
    return fields
  })
}

async function removeRun(page, run) {
  await page.locator(`[data-remove-id="${run.id}"]`).click()
  await expect(page.locator('#delete-dialog')).toContainText(run.name)
  await page.locator('#confirm-delete').click()
  await expect(page.locator(`[data-run-id="${run.id}"]`)).toHaveCount(0)
}

test('local workspace imports, compares, traces and exports actual CSV records', async ({ page }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  const listRuns = async () => (await page.request.get('/api/runs')).json()
  const fixture = name => fileURLToPath(new URL(`../../examples/${name}/results.csv`, import.meta.url))
  const csv = text => ({ name: 'results.csv', mimeType: 'text/csv', buffer: Buffer.from(text) })
  await page.goto('/')
  expect(await listRuns()).toEqual([])
  let baseline, augment, sparse

  await test.step('reject malformed files without saving partial runs', async () => {
    for (const [input, detail] of [
      [Buffer.from([0xff, 0xfe]), /UTF-8/],
      ['loss,score\n1,0.2\n', /epoch/],
      ['epoch,loss\n1,0.4\n1,0.2\n', /重复/],
    ]) {
      const response = await upload(page, 'Invalid', csv(input))
      expect(response.status()).toBe(422)
      await expect(page.locator('#import-error')).toContainText(detail)
      await page.keyboard.press('Escape')
      await expect(page.locator('#import-dialog')).toBeHidden()
      expect(await listRuns()).toEqual([])
    }
  })

  await test.step('import both example files, switch metrics and restore the comparison on reload', async () => {
    baseline = await importRun(page, 'Baseline', fixture('baseline'), metadata)
    augment = await importRun(page, 'Augment', fixture('augment'), metadata)
    await expect(page.locator('#chart svg').first()).toBeVisible()
    await expect(page.locator('#compare-warning')).toBeHidden()
    await page.locator('#metric').selectOption('metrics/precision(B)')
    await selectEpoch(page, 74)
    await expect(sourceButton(page, baseline)).toContainText('0.7290')
    await expect(sourceButton(page, augment)).toContainText('0.8204')
    await page.reload()
    await expect(page.locator('#metric')).toHaveValue('metrics/precision(B)')
    await expect(page.locator('#epoch')).toHaveValue('74')
    await expect(sourceButton(page, baseline)).toContainText('0.7290')
    await page.locator('#metric').selectOption(metric)
    await expect(sourceButton(page, baseline)).toContainText('0.5916')
    await expect(sourceButton(page, augment)).toContainText('0.7030')
  })

  await test.step('pick an epoch directly on the plot and verify both readings', async () => {
    await page.locator('#chart').click()
    const input = page.locator('#epoch')
    await expect(input).not.toHaveValue('74')
    const picked = Number(await input.inputValue())
    expect(picked).toBeGreaterThan(1)
    expect(picked).toBeLessThan(100)
    for (const run of [baseline, augment]) {
      await expect(sourceButton(page, run)).toContainText(run.lines[picked].split(',')[1])
    }
    await selectEpoch(page, 74)
  })

  await test.step('trace each value back to its file, hash, header and exact physical row', async () => {
    for (const run of [baseline, augment]) {
      await sourceButton(page, run).click()
      await expect(page.locator('#source-filename')).toContainText('results.csv')
      await expect(page.locator('#source-line')).toHaveText('第 75 行')
      await expect(page.locator('#source-column')).toHaveText('第 2 列')
      await expect(page.locator('#source-hash')).toContainText(run.hash)
      await expect(page.locator('#source-header')).toContainText(run.lines[0])
      await expect(page.locator('#source-row')).toContainText(run.lines[74])
      await expect(page.locator('#source-value')).toContainText(run.lines[74].split(',')[1])
      await page.keyboard.press('Escape')
      await expect(page.locator('#source-dialog')).toBeHidden()
    }
  })

  await test.step('verify all 200 exported observations against the original files', async () => {
    const rows = await downloadTable(page)
    expect(rows).toHaveLength(200)
    for (const run of [baseline, augment]) {
      const actual = rows.filter(row => row[0] === String(run.id))
      const expected = run.lines.slice(1).map((line, index) => {
        const [epoch, value] = line.split(',')
        return [String(run.id), run.name, metadata.dataset, metadata.seed, metadata.evaluation,
          epoch, metric, Number(value), 'results.csv', String(index + 2), '2', run.hash]
      })
      expect(actual).toEqual(expected)
    }
  })

  await test.step('cancel deletion, then delete only the chosen run', async () => {
    await page.locator(`[data-remove-id="${baseline.id}"]`).click()
    await expect(page.locator('#delete-dialog')).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(sourceButton(page, baseline)).toBeVisible()
    await removeRun(page, baseline)
    await expect(sourceButton(page, augment)).toBeVisible()
  })

  await test.step('distinguish missing cells, absent epochs and numeric zeros', async () => {
    const input = csv('\uFEFFepoch,' + metric + '\r\n0,0\r\n\r\n74,\r\n100,NaN\r\n')
    sparse = await importRun(page, 'Sparse', input, { seed: '0' })
    await expect(page.locator('#compare-warning')).toBeVisible()
    await selectEpoch(page, 50)
    await expect(sourceButton(page, sparse)).toContainText('未记录')
    await expect(sourceButton(page, sparse)).toBeDisabled()
    await selectEpoch(page, 74)
    await expect(sourceButton(page, sparse)).toContainText('缺失')
    await sourceButton(page, sparse).click()
    await expect(page.locator('#source-line')).toHaveText('第 4 行')
    await expect(page.locator('#source-row')).toContainText('74,')
    await expect(page.locator('#source-value')).toContainText('空单元格')
    await page.keyboard.press('Escape')
    await selectEpoch(page, 0)
    await expect(sourceButton(page, sparse)).toContainText('0.0000')
    const rows = (await downloadTable(page)).filter(row => row[0] === String(sparse.id))
    expect(rows.map(row => [row[3], row[5], row[7], row[9]])).toEqual([
      ['0', '0', 0, '2'], ['0', '74', '', '4'], ['0', '100', '', '5'],
    ])
  })

  await removeRun(page, sparse)
  await removeRun(page, augment)
  await page.reload()
  expect(await listRuns()).toEqual([])
  await test.step('load the built-in examples and verify the same file hashes and comparison', async () => {
    await page.locator('#load-samples').click()
    await expect(page.locator('#epoch')).toHaveValue('74')
    await expect(page.locator('#metric')).toHaveValue(metric)
    const samples = await listRuns()
    expect(samples).toHaveLength(2)
    for (const run of [augment, baseline]) {
      const loaded = samples.find(item => item.name === run.name)
      expect(loaded).toMatchObject({ sha256: run.hash, seed: 42, dataset: metadata.dataset })
      await expect(sourceButton(page, loaded)).toContainText(run.lines[74].split(',')[1])
    }
    for (const run of samples) await removeRun(page, run)
    expect(await listRuns()).toEqual([])
  })
  expect(errors).toEqual([])
})
