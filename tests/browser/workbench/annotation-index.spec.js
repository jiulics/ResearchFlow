import { test, expect, paperFile } from './research-fixtures.js'

async function annotate(page, id, data) {
  const response = await page.request.post('/api/papers/' + id + '/annotations', { data })
  expect(response.ok()).toBe(true)
  return response.json()
}

const directory = (page) => page.getByRole('button', { name: /批注目录/ })
const cards = (page) => page.locator('.mark-index [data-mark]')

test('order, search, combine filters and edit annotations across pages', async ({
  page,
  paper,
}) => {
  const note = await annotate(page, paper.id, { page: 3, kind: 'note', text: '复核图表' })
  await annotate(page, paper.id, {
    page: 2,
    kind: 'underline',
    quote: 'Evidence',
    text: '复核指标',
    color: '#8ef0c3',
    rects: [[0.1, 0.12, 0.18, 0.04]],
  })
  await annotate(page, paper.id, { page: 1, quote: 'Example', rects: [[0.1, 0.4, 0.2, 0.03]] })
  await annotate(page, paper.id, {
    page: 1,
    quote: 'Introduction',
    rects: [[0.1, 0.06, 0.2, 0.03]],
  })
  await page.goto('/#/reader/' + paper.id)
  const results = cards(page)
  await expect(results).toHaveCount(2)
  await directory(page).click()
  await expect(results).toHaveText([/Introduction/, /Example/, /Evidence/, /复核图表/])
  const query = page.getByLabel('搜索摘录或批注')
  await query.fill('复核')
  await expect(results).toHaveCount(2)
  await query.fill('EVIDENCE 复核')
  await expect(results).toHaveCount(1)
  await page.getByLabel('批注颜色').selectOption({ label: '浅黄' })
  await expect(results).toHaveCount(0)
  await page.getByLabel('批注颜色').selectOption({ label: '薄荷' })
  await page.getByLabel('批注类型').selectOption({ label: '下划线' })
  await results.getByRole('button', { name: /定位第/ }).press('Enter')
  await expect(page.getByLabel('页码')).toHaveValue('2')
  await expect(page.locator('[data-sheet="2"] i.is-target')).toBeInViewport()
  await page.getByText('清除筛选').click()
  const card = page.locator('[data-mark="' + note.id + '"]')
  await card.getByText('复核图表').click()
  await expect(page.getByLabel('页码')).toHaveValue('3')
  await expect(page.locator('i.is-target')).toHaveCount(0)
  page.once('dialog', (dialog) => dialog.accept('图表已复核'))
  await card.getByText('编辑').click()
  await expect(card).toContainText('图表已复核')
  page.once('dialog', (dialog) => dialog.accept())
  await card.getByText('删除').click()
  await expect(results).toHaveCount(3)
  await page.getByRole('button', { name: /本页批注/ }).click()
  await expect(results).toHaveCount(0)
})

test('center the selected rectangle in all reading modes and isolate revisions', async ({
  page,
  paper,
  title,
}) => {
  const first = await annotate(page, paper.id, {
    page: 1,
    quote: 'Introduction',
    rects: [[0.1, 0.1, 0.2, 0.04]],
  })
  const target = await annotate(page, paper.id, {
    page: 2,
    quote: 'Evidence',
    rects: [
      [0.25, 0.86, 0.25, 0.04],
      [0.25, 0.91, 0.18, 0.04],
    ],
  })
  const upload = await page.request.post('/api/papers/' + paper.id + '/versions', {
    multipart: { file: paperFile(title, 'v2') },
  })
  expect(upload.ok()).toBe(true)
  await annotate(page, paper.id, { page: 2, kind: 'note', text: '修订版批注' })
  const url = '/#/reader/' + paper.id
  await page.goto(url)
  await directory(page).click()
  await expect(cards(page)).toHaveText([/修订版批注/])
  await page.goto(url + '?version=' + first.version_id)
  await directory(page).click()
  await expect(cards(page)).toHaveText([/Introduction/, /Evidence/])
  await page.setViewportSize({ width: 1200, height: 680 })
  for (const mode of ['单页', '双页', '连续']) {
    await page.getByLabel('阅读模式').selectOption(mode)
    await cards(page).first().click()
    await expect(page.getByLabel('页码')).toHaveValue('1')
    await cards(page).last().click()
    await expect(page.getByLabel('页码')).toHaveValue('2')
    const region = page.locator('[data-annotation="' + target.id + '"].is-target')
    await expect(region).toHaveCount(2)
    await expect(region.first()).toBeInViewport({ ratio: 0.98 })
    await expect(page.getByLabel('页码')).toHaveValue('2')
  }
  const current = await (await page.request.get('/api/papers/' + paper.id)).json()
  expect(current.version_id).not.toBe(first.version_id)
  expect(current.page).toBe(1)
})
