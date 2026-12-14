import { test, expect, metadata, metric } from './fixtures.js'

function exportRows(bytes) {
  expect(bytes.subarray(0, 3).toString('hex')).toBe('efbbbf')
  const [header, ...rows] = bytes.subarray(3).toString('utf8').trimEnd().split(/\r?\n/)
  expect(header).toBe(
    'run_id,name,dataset,seed,evaluation,epoch,metric,value,filename,line,column,sha256',
  )
  // The synthetic files and metadata have no commas, quotes or line breaks inside fields.
  return rows.map((row) => {
    const fields = row.split(',').map((field) => field.replace(/^"(.*)"$/, '$1'))
    if (fields[7] !== '') fields[7] = Number(fields[7])
    return fields
  })
}

test('trace both readings to their original bytes and physical row', async ({
  page,
  app,
  pair,
}) => {
  const source = app.source
  for (const run of [pair.baseline, pair.augment]) {
    await app.reading(run).click()
    await expect(source.locator('#source-filename')).toContainText('results.csv')
    await expect(source.locator('#source-line')).toHaveText('第 75 行')
    await expect(source.locator('#source-column')).toHaveText('第 2 列')
    await expect(source.locator('#source-hash')).toContainText(run.hash)
    await expect(source.locator('#source-header')).toContainText(run.lines[0])
    await expect(source.locator('#source-row')).toContainText(run.lines[74])
    await expect(source.locator('#source-value')).toContainText(run.lines[74].split(',')[1])
    await page.keyboard.press('Escape')
    await expect(source).toBeHidden()
  }
})

test('verify all 200 exported observations against the original files', async ({ app, pair }) => {
  const rows = exportRows(await app.download())
  expect(rows).toHaveLength(200)
  for (const run of [pair.baseline, pair.augment]) {
    const actual = rows.filter((row) => row[0] === String(run.id))
    const expected = run.lines.slice(1).map((line, index) => {
      const [epoch, value] = line.split(',')
      return [
        String(run.id),
        run.name,
        metadata.dataset,
        metadata.seed,
        metadata.evaluation,
        epoch,
        metric,
        Number(value),
        'results.csv',
        String(index + 2),
        '2',
        run.hash,
      ]
    })
    expect(actual).toEqual(expected)
  }
})

test('export only recorded epochs and preserve zero seed and missing values', async ({
  app,
  sparse,
}) => {
  const rows = exportRows(await app.download()).filter((row) => row[0] === String(sparse.id))
  expect(rows.map((row) => [row[3], row[5], row[7], row[9]])).toEqual([
    ['0', '0', 0, '2'],
    ['0', '74', '', '4'],
    ['0', '100', '', '5'],
  ])
})
