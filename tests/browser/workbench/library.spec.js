import { readFile } from 'node:fs/promises'
import { exampleFile, sha256 } from '../shared/examples.js'
import { test, expect, csv, metadata, metric } from './fixtures.js'

for (const [name, input, detail] of [
  ['invalid UTF-8', Buffer.from([0xff, 0xfe]), /UTF-8/],
  ['missing epoch column', 'loss,score\n1,0.2\n', /epoch/],
  ['duplicate epoch', 'epoch,loss\n1,0.4\n1,0.2\n', /重复/],
]) {
  test(`reject ${name} without saving a partial run`, async ({ page, app }) => {
    const response = await app.upload('Invalid', csv(input))
    expect(response.status()).toBe(422)
    await expect(app.form.locator('#import-error')).toContainText(detail)
    await page.keyboard.press('Escape')
    await expect(app.form).toBeHidden()
    expect(await app.listRuns()).toEqual([])
  })
}

test('built-in samples match the public files and open at epoch 74', async ({ page, app }) => {
  await page.locator('#load-samples').click()
  await expect(app.epoch).toHaveValue('74')
  await expect(app.metric).toHaveValue(metric)
  const samples = await app.listRuns()
  expect(samples).toHaveLength(2)
  for (const name of ['Augment', 'Baseline']) {
    const bytes = await readFile(exampleFile(name))
    const loaded = samples.find((item) => item.name === name)
    expect(loaded).toMatchObject({ sha256: sha256(bytes), seed: 42, dataset: metadata.dataset })
    const value = bytes.toString('utf8').split(/\r?\n/)[74].split(',')[1]
    await expect(app.reading(loaded)).toContainText(value)
  }
})

test('cancel deletion, then remove just the chosen run and persist deletion', async ({
  page,
  app,
  pair,
}) => {
  await app.requestDeletion(pair.baseline)
  await page.keyboard.press('Escape')
  await expect(app.confirmation).toBeHidden()
  await expect(app.reading(pair.baseline)).toBeVisible()
  await app.removeRun(pair.baseline)
  await expect(app.reading(pair.augment)).toBeVisible()
  await app.removeRun(pair.augment)
  await page.reload()
  await expect(page.locator('#load-samples')).toBeVisible()
  expect(await app.listRuns()).toEqual([])
})
