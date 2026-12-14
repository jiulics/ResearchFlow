import { expect, paperFile, test } from './research-fixtures.js'

const button = (page, name) => page.getByRole('button', { name, exact: true })
const panel = (page) => page.locator('.scan-batch')

async function loadBatch(page, title, paper) {
  const file = paperFile(title, 'batch', 3)
  const response = await page.request.post('/api/papers/' + paper.id + '/versions', {
    multipart: { file },
  })
  const version = (await response.json()).version_id
  await page.goto('/#/reader/' + paper.id + '?version=' + version)
  await button(page, '文字').click()
  await panel(page).getByText('批量识别扫描页').click()
  return '/api/reading/' + paper.id + '/' + version + '/pages/'
}

test('batch OCR reuses local language data and resumes without overwriting stored text', async ({
  page,
  paper,
  title,
}, info) => {
  test.setTimeout(120_000)
  const outside = []
  const puts = []
  page.on('request', (request) => {
    const url = new URL(request.url())
    if (/^https?:$/.test(url.protocol) && url.hostname !== '127.0.0.1') outside.push(url.origin)
    if (request.method() === 'PUT' && url.pathname.includes('/pages/')) puts.push(url.pathname)
  })
  const base = await loadBatch(page, title, paper)
  const typed = '保存好的人工校订'
  expect((await page.request.put(base + '4', { data: { body: typed } })).ok()).toBe(true)
  const region = panel(page)
  await page.getByLabel('识别起始页').fill('6')
  await expect(button(page, '开始识别')).toBeDisabled()
  await page.getByLabel('识别起始页').fill('1')
  const third = page.waitForRequest((r) => r.url().includes(base + '3?editing=true'))
  await button(page, '开始识别').click()
  await third
  await button(page, '暂停识别').click()
  await expect(region).toContainText('已暂停 3 / 5 页', { timeout: 60_000 })
  await expect(region).toContainText('保存 1 页 · 跳过 2 页')
  await button(page, '继续识别').click()
  await expect(region).toContainText('识别完成 5 / 5 页', { timeout: 60_000 })
  await expect(region).toContainText('保存 2 页 · 跳过 3 页')
  expect(puts).toEqual([base + '3', base + '5'])
  for (const number of [3, 5]) {
    const row = await (await page.request.get(base + number)).json()
    expect(row.ocr).toBe(1)
    expect(row.body.toUpperCase()).toContain('SYNTHETIC DATA')
  }
  await button(page, '开始识别').click()
  await expect(region).toContainText('保存 0 页 · 跳过 5 页')
  expect(puts).toHaveLength(2)
  expect((await (await page.request.get(base + '4')).json()).body).toBe(typed)
  expect(outside).toEqual([])
  await page.screenshot({ path: info.outputPath('batch.png') })
})

test('a manual correction during recognition survives and can be opened from the result', async ({
  page,
  paper,
  title,
}, info) => {
  test.setTimeout(120_000)
  await page.setViewportSize({ width: 390, height: 844 })
  const base = await loadBatch(page, title, paper)
  const typed = '另一窗口已经核对过的内容'
  await page.route(base + '3', async (route) => {
    if (route.request().method() === 'PUT') {
      expect(route.request().postDataJSON().expected_revision).toMatch(/^[a-f0-9]{64}$/)
      await page.request.put(base + '3', { data: { body: typed } })
    }
    await route.continue()
  })
  await page.getByLabel('识别起始页').fill('3')
  await page.getByLabel('识别结束页').fill('3')
  await button(page, '开始识别').click()
  const region = panel(page)
  await expect(region).toContainText('识别完成 1 / 1 页', { timeout: 60_000 })
  await region.getByText('待核对 1 页').click()
  await region.getByRole('button', { name: /第 3 页 · 已保留其他窗口的修改/ }).click()
  await expect(page.getByLabel('页码')).toHaveValue('3')
  await expect(page.locator('.reader-side .rf-text-body')).toHaveText(typed)
  await expect(page.getByRole('img', { name: 'PDF 第 3 页' })).toBeVisible()
  await region.scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath('conflict-mobile.png') })
  expect(await region.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
})
