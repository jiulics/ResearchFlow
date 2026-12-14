import { test, expect } from './research-fixtures.js'

const endpoint = '**/api/papers/fulltext/search'
const button = (page, name) => page.getByRole('button', { name, exact: true })
const languages = ['中文', '英文', '日文', '德文', '法文']
const controls = (page) => page.getByRole('combobox', { name: '目标语言' })
const hits = (page) => page.getByRole('region', { name: '译文检索结果' })

function sample({ language, page, q, filters, source }) {
  const translation = source === 'translation'
  const item = {
    paper_id: 12,
    version_id: page * 4,
    title: '合成项目 ' + filters.project + ' 第 ' + page + ' 组',
    page,
    ocr: false,
    before: '样例「',
    after: '」',
    match: q,
    ...(translation ? { language, translation_hash: 'e'.repeat(64) } : {}),
  }
  return {
    coverage: { papers: 1, pages: 2, cached: 2, empty: 0, ...(translation ? { stale: 0 } : {}) },
    page,
    page_size: 1,
    total: q ? 2 : 0,
    items: q ? [item] : [],
  }
}

test('切换语言时旧响应不能覆盖当前结果，原文检索仍沿用原有协议', async ({ page }) => {
  let release
  const hold = new Promise((resolve) => {
    release = resolve
  })
  const requests = []
  await page.route(endpoint, async (route) => {
    const body = route.request().postDataJSON()
    requests.push(body)
    if (body.language === '德文') await hold
    await route.fulfill({ json: sample(body) })
  })
  await page.goto('/#/fulltext?project=3&source=translation&q=alpha')
  await expect(hits(page)).toContainText('中文译文')
  await expect(controls(page).locator('option')).toHaveText(languages)
  const old = (req) =>
    req.url().endsWith('/fulltext/search') && req.postDataJSON().language === '德文'
  const pending = page.waitForRequest(old)
  const done = page.waitForResponse((res) => old(res.request()))
  try {
    await controls(page).selectOption('德文')
    await pending
    await expect(hits(page)).toHaveCount(0)
    await controls(page).selectOption('法文')
    await expect(hits(page)).toContainText('法文译文')
  } finally {
    release()
  }
  await done
  await page.waitForLoadState('networkidle')
  await expect(hits(page)).toContainText('法文译文')
  await expect(hits(page).getByRole('link')).toHaveAttribute('href', /translationHash=e{64}/)
  await button(page, '原文').click()
  const original = page.getByRole('region', { name: '正文检索结果' })
  await expect(original.getByRole('link')).toHaveAttribute('href', /&find=alpha$/)
  expect(requests.at(-1)).not.toHaveProperty('source')
  expect(requests.at(-1)).not.toHaveProperty('language')
  await button(page, '已存译文').click()
  await expect(controls(page)).toHaveValue('法文')
  await expect(hits(page)).toContainText('法文译文')
})

test('翻页、刷新和切换文献筛选按各自范围恢复，失败不会残留先前命中', async ({ page }) => {
  let fail = false
  await page.route(endpoint, async (route) => {
    if (fail) return route.fulfill({ status: 503, json: { detail: '合成检索失败' } })
    await route.fulfill({ json: sample(route.request().postDataJSON()) })
  })
  const scope = '/#/fulltext?project=4&tags=3&tags=1'
  await page.goto(scope + '&source=translation&language=日文&q=axis')
  await expect(hits(page)).toContainText('合成项目 4 第 1 组')
  await button(page, '下一页').click()
  await expect(hits(page)).toContainText('合成项目 4 第 2 组')
  await page.reload()
  await expect(hits(page)).toContainText('合成项目 4 第 2 组')
  await page.goto('/#/fulltext?project=5&tags=3&tags=1')
  await expect(page.getByLabel('查找论文正文')).toHaveValue('')
  await expect(hits(page)).toHaveCount(0)
  await page.getByLabel('查找论文正文').fill('另一项目')
  await button(page, '已存译文').click()
  await expect(hits(page)).toContainText('合成项目 5 第 1 组')
  await page.goto('/#/fulltext?project=4&tags=1&tags=3')
  await expect(hits(page)).toContainText('合成项目 4 第 2 组')
  await expect(controls(page)).toHaveValue('日文')
  await expect(page.getByLabel('查找已存译文')).toHaveValue('axis')
  fail = true
  await controls(page).selectOption('英文')
  await expect(page.getByRole('alert')).toContainText('合成检索失败')
  await expect(hits(page)).toHaveCount(0)
  await expect(page.locator('.text-cache')).toHaveCount(0)
  fail = false
  await button(page, '重试').click()
  await expect(hits(page)).toContainText('合成项目 4 第 1 组')
  await expect(hits(page)).toContainText('英文译文')
  await button(page, '清空关键词').click()
  await expect(hits(page)).toHaveCount(0)
  await page.goto(scope)
  await expect(page.getByLabel('查找已存译文')).toHaveValue('')
  await expect(controls(page)).toHaveValue('英文')
})
