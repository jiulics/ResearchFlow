import { createHash } from 'node:crypto'
import { test, expect, button } from './translation-fixtures.js'
import { paperFile } from './research-fixtures.js'

const keyword = (page) => page.getByLabel('查找已存译文')
const language = (page) => page.getByRole('combobox', { name: '目标语言' })
const hits = (page) => page.getByRole('region', { name: '译文检索结果' }).getByRole('link')
const coverage = (page) => page.locator('.text-cache')
const hash = (body) => createHash('sha256').update(body).digest('hex')

async function correct(page, base, number, language, translated) {
  const path = base + '/translations'
  const response = await page.request.get(path, { params: { language, editing: true } })
  const { fingerprint, revision } = (await response.json()).find((row) => row.page === number)
  const saved = await page.request.put(path + '/' + number, {
    data: { translated, fingerprint, expected_revision: revision, language },
  })
  expect(saved.ok()).toBe(true)
}

async function select(page, title, target = '中文') {
  await page.goto('/#/fulltext?search=' + encodeURIComponent(title))
  await button(page, '已存译文').click()
  await language(page).selectOption(target)
  await expect(coverage(page)).toContainText(target + '译文可检索')
}

async function search(page, query) {
  await keyword(page).fill(query)
  await button(page, '检索译文').click()
}

test('跨论文查找人工校订，跳转使用命中原样、译文哈希和具体版本，后退可复查', async ({
  page,
  title,
  translation,
}, info) => {
  const { path, seed } = translation
  const file = paperFile(title + ' Orchard', 'new')
  const created = await page.request.post('/api/papers/import', { multipart: { file } })
  expect(created.status()).toBe(201)
  const { id, version_id } = await created.json()
  try {
    const second = '/api/reading/' + id + '/' + version_id
    await seed(1, '英文')
    await seed(2, '英文', second)
    const content = '  Orchard ＭＡＰ５０   after calibration.\r\n'
    await correct(page, path, 1, '英文', 'Baseline mAP50 score.')
    await correct(page, second, 2, '英文', content)
    const jobs = []
    page.on('request', (req) => {
      if (/\/(translate|fulltext\/cache)$/.test(req.url())) jobs.push(req.url())
    })
    await select(page, title, '英文')
    await expect(coverage(page)).toContainText('2 篇 PDF')
    await expect(coverage(page)).toContainText('2 / 6 页')
    await expect(coverage(page)).toContainText('0 页已过期')
    await expect(button(page, '提取正文')).toHaveCount(0)
    await search(page, 'map50')
    await expect(hits(page)).toHaveCount(2)
    const target = hits(page).filter({ hasText: 'Orchard' })
    await expect(target.locator('mark')).toHaveText('MAP50')
    await expect(target).toContainText('第 2 页 · 英文译文')
    await page.screenshot({ path: info.outputPath('translated.png') })
    await target.click()
    await expect(page).toHaveURL(/\/reader\/\d+\?version=/)
    const route = new URL(new URL(page.url()).hash.slice(1), page.url())
    expect(route.pathname).toBe('/reader/' + id)
    expect(Object.fromEntries(route.searchParams)).toEqual({
      version: String(version_id),
      page: '2',
      findTranslation: 'MAP50',
      language: '英文',
      translationHash: hash(content),
    })
    const field = page.getByLabel('校订译文')
    await expect(field).toHaveValue(content.replace(/\r\n/g, '\n'))
    await expect(field).toBeFocused()
    expect(await field.evaluate((el) => el.value.slice(el.selectionStart, el.selectionEnd))).toBe(
      'ＭＡＰ５０',
    )
    await page.goBack()
    await expect(hits(page)).toHaveCount(2)
    await expect(keyword(page)).toHaveValue('map50')
    await expect(language(page)).toHaveValue('英文')
    await page.getByRole('link', { name: '返回文献中心' }).click()
    await expect(page.getByPlaceholder('搜索标题、作者、DOI、标签或文件名')).toHaveValue(title)
    await page.getByRole('main').getByRole('link', { name: '全文检索' }).click()
    await expect(hits(page)).toHaveCount(2)
    await expect(keyword(page)).toHaveValue('map50')
    await expect(language(page)).toHaveValue('英文')
    expect(jobs).toEqual([])
  } finally {
    await page.request.delete('/api/papers/' + id)
    await page.request.delete('/api/papers/' + id + '?permanent=true')
  }
})

test('手机端只显示原文未变的译文，更新 OCR 或切换 PDF 版本后重新核对', async ({
  page,
  title,
  translation,
}, info) => {
  const { path, paper, seed } = translation
  const edit = async (number, body) => {
    const result = await page.request.put(path + '/pages/' + number, { data: { body } })
    expect(result.ok()).toBe(true)
  }
  await edit(3, 'OCR training records')
  await seed(3)
  await correct(page, path, 1, '中文', '前言中的训练记录')
  await correct(page, path, 3, '中文', '扫描页的训 练 记 录')
  await page.setViewportSize({ width: 390, height: 844 })
  await select(page, title)
  await search(page, '训练记录')
  await expect(hits(page)).toHaveCount(2)
  await edit(1, 'Different source after OCR correction')
  await button(page, '检索译文').click()
  await expect(coverage(page)).toContainText('1 / 3 页')
  await expect(coverage(page)).toContainText('1 页已过期')
  await expect(hits(page)).toHaveCount(1)
  await expect(hits(page)).toContainText('第 3 页 · 中文译文 · 原文来自 OCR')
  await expect(hits(page).locator('mark')).toHaveText('训练记录')
  await expect(hits(page).locator('p')).toHaveText('扫描页的训练记录')
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  await page.screenshot({ path: info.outputPath('translated-phone.png') })
  const next = await page.request.post('/api/papers/' + paper.id + '/versions', {
    multipart: { file: paperFile(title, 'revised') },
  })
  expect(next.ok()).toBe(true)
  const version = (await next.json()).version_id
  await button(page, '检索译文').click()
  await expect(coverage(page)).toContainText('0 / 3 页')
  await expect(coverage(page)).toContainText('0 页已过期')
  await expect(page.getByText(/暂无可检索的中文译文/)).toBeVisible()
  await expect(hits(page)).toHaveCount(0)
  const updated = '/api/reading/' + paper.id + '/' + version
  await seed(2, '中文', updated)
  await correct(page, updated, 2, '中文', '新版训练记录')
  await button(page, '检索译文').click()
  await expect(hits(page)).toHaveAttribute('href', new RegExp('version=' + version + '&page=2&'))
})

test('五个目标语言的最新译文按当前项目检索，检索无需配置模型', async ({
  page,
  title,
  translation,
}) => {
  const { seed, path, paper } = translation
  const records = [
    ['中文', '试验组'],
    ['英文', 'Experimental group'],
    ['日文', '実験群'],
    ['德文', 'Versuchsgruppe'],
    ['法文', 'Groupe expérimental'],
  ]
  for (const [language, value] of records) {
    if (language !== '中文') await seed(1, language)
    await correct(page, path, 1, language, 'RF-05 ' + value)
  }
  const disabled = await page.request.put('/api/model', {
    data: { url: translation.model.url, model: '' },
  })
  expect((await disabled.json()).configured).toBe(false)
  const create = await page.request.post('/api/projects', {
    data: { name: title, paper_ids: [paper.id] },
  })
  const { id } = await create.json()
  try {
    await page.goto('/#/fulltext?source=translation&q=rf-05&project=' + id)
    for (const [languageName, value] of records) {
      await language(page).selectOption(languageName)
      await expect(hits(page)).toContainText(value)
      await expect(coverage(page)).toContainText('1 / 3 页')
    }
    const closed = await page.request.patch('/api/papers/' + paper.id, {
      data: { project_ids: [] },
    })
    expect(closed.ok()).toBe(true)
    await button(page, '检索译文').click()
    await expect(coverage(page)).toContainText('0 篇 PDF')
    await expect(hits(page)).toHaveCount(0)
  } finally {
    await page.request.delete('/api/projects/' + id)
    await page.request.delete('/api/projects/' + id + '?permanent=true')
  }
})
