import { createHash } from 'node:crypto'
import { test, expect } from '@playwright/test'

// Use Chromium's origin-private filesystem. Only the native picker UI is substituted.
async function write(page, bytes, append = false) {
  await page.evaluate(
    async ({ bytes, append }) => {
      const root = await navigator.storage.getDirectory()
      const handle = await root.getFileHandle('results.csv', { create: true })
      const size = (await handle.getFile()).size
      const stream = await handle.createWritable({ keepExistingData: append })
      if (append) await stream.seek(size)
      await stream.write(bytes)
      await stream.close()
    },
    { bytes, append },
  )
}

test('live CSV follows real writes, resets on replacement and saves exactly the complete bytes', async ({
  page,
  request,
}) => {
  const errors = []
  const uploads = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('request', (r) => {
    if (r.method() === 'POST' && r.url().endsWith('/api/runs')) uploads.push(r)
  })
  await page.addInitScript(() => {
    window.showOpenFilePicker = async () => {
      const dir = await navigator.storage.getDirectory()
      return [await dir.getFileHandle('results.csv')]
    }
  })
  await page.goto('/#/experiments')
  const l = (s) => page.locator('#live-' + s)
  await page.locator('#open-live').click()
  const head = '\uFEFFepoch,time,score,loss\r\n'
  const original = head + '0,0,0.20,1.3\r\n'
  await write(page, original + '1,2.6,0.')
  await l('choose').click()
  await expect(l('chart').locator('svg')).toBeVisible()
  await expect(l('value')).toHaveText('0.2000')
  await expect(l('offset')).toHaveText(String(Buffer.byteLength(original)))
  await expect(l('pending')).toBeVisible()
  await write(page, '51,0.8\r\n2,5.2,,0.4\r\n', true)
  await expect(l('epoch')).toHaveText('2', { timeout: 7000 })
  await expect(l('value')).toHaveText('缺失')
  await expect(l('progress')).toContainText('新增 2 轮')
  await l('metric').selectOption('loss')
  await expect(l('value')).toHaveText('0.4000')
  await l('time').click()
  await expect(l('chart')).toHaveAttribute('aria-label', /横轴 time/)
  await l('pause').click()
  await write(page, '3,8.1,0.8,0\r\n', true)
  await page.waitForTimeout(2200)
  await expect(l('epoch')).toHaveText('2')
  await expect(l('status')).toHaveText('已暂停')
  await l('pause').click()
  await expect(l('epoch')).toHaveText('3')
  await expect(l('value')).toHaveText('0.0000')
  await write(page, 'epoch,score\n9,0.81\n')
  await page.getByLabel('立即刷新日志').click()
  await expect(l('progress')).toContainText('截断')
  await expect(l('count')).toHaveText('1')
  await expect(l('time')).toHaveCount(0)
  const replacement = 'epoch,score\n0,0.43\n'
  await write(page, replacement)
  await page.getByLabel('立即刷新日志').click()
  await expect(l('progress')).toContainText('重写')
  await expect(l('value')).toHaveText('0.4300')
  const final = replacement + '\n4,0.90\n'
  await write(page, '\n4,0.90\n5,0.', true)
  await expect(l('epoch')).toHaveText('4', { timeout: 7000 })
  await expect(l('pending')).toBeVisible()
  expect(uploads).toHaveLength(0)
  await l('import').click()
  await page.locator('[name=snapshot-name]').fill('Live test')
  await page.locator('[name=snapshot-seed]').fill('0')
  await write(page, '88\n', true)
  const posted = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url().endsWith('/api/runs'),
  )
  await page.locator('.editor-dialog [type=submit]').click()
  const run = await (await posted).json()
  try {
    expect(run).toMatchObject({
      filename: 'results.csv',
      name: 'Live test',
      seed: 0,
      row_count: 2,
      sha256: createHash('sha256').update(final).digest('hex'),
    })
    const originalFile = await request.get('/api/runs/' + run.id + '/original')
    expect(await originalFile.body()).toEqual(Buffer.from(final))
    await page.locator('[data-source-id="' + run.id + '"]').click()
    await expect(page.locator('#source-line')).toContainText('第 4 行')
    await expect(page.locator('#source-row')).toHaveText('4,0.90')
    expect(uploads).toHaveLength(1)
    expect(errors).toEqual([])
  } finally {
    if (run.id) await request.delete('/api/runs/' + run.id)
  }
})

test('manual refresh works without picker permission, including on small screens', async ({
  page,
}) => {
  await page.addInitScript(() =>
    Object.defineProperty(window, 'showOpenFilePicker', { value: undefined }),
  )
  await page.setViewportSize({ width: 390, height: 830 })
  await page.goto('/#/experiments')
  await page.locator('#open-live').click()
  await expect(page.locator('#live-choose')).toHaveCount(0)
  async function select(text) {
    const chooser = page.waitForEvent('filechooser')
    await page.locator('#live-manual').click()
    await (
      await chooser
    ).setFiles({ name: 'test.csv', mimeType: 'text/csv', buffer: Buffer.from(text) })
  }
  await select('epoch,loss\n1,')
  await expect(page.locator('#live-import')).toBeDisabled()
  await expect(page.locator('#live-pending')).toBeVisible()
  await select('epoch,loss\n1,0.3\n')
  await expect(page.locator('#live-value')).toHaveText('0.3000')
  await select('epoch,loss\n1,0.3\n2,not-number\n')
  await expect(page.getByRole('alert')).toContainText('第 3 行')
  await expect(page.locator('#live-import')).toBeDisabled()
  await select('epoch,loss\n1,0.3\n2,0.2\n')
  await expect(page.locator('#live-count')).toHaveText('2')
  await expect(page.getByRole('alert')).toHaveCount(0)
  expect(
    await page.locator('.live-monitor').evaluate((el) => el.scrollWidth - el.clientWidth),
  ).toBe(0)
  await page.keyboard.press('Escape')
  await expect(page.locator('.live-monitor')).toHaveCount(0)
})
