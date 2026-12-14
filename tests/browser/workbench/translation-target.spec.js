import { createHash } from 'node:crypto'
import { test, expect, button } from './translation-fixtures.js'

const digest = (value) => createHash('sha256').update(value).digest('hex')
const selection = (field) =>
  field.evaluate((el) => el.value.slice(el.selectionStart, el.selectionEnd))
function link(t, text, hit, language = '中文') {
  const query = new URLSearchParams({
    page: '2',
    language,
    findTranslation: hit,
    translationHash: digest(text),
  })
  return t.url + '&' + query
}
async function write(page, t, text, language = '中文') {
  const url = t.path + '/translations'
  const rows = await page.request.get(url, { params: { language, editing: true } })
  const row = (await rows.json()).find((r) => r.page === 2)
  const res = await page.request.put(url + '/2', {
    data: {
      language,
      fingerprint: row.fingerprint,
      expected_revision: row.revision,
      translated: text,
    },
  })
  expect(res.ok()).toBeTruthy()
}

test('a long saved translation scrolls to the exact selection and preserves the draft', async ({
  page,
  translation: t,
}, info) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const body = '序言\n'.repeat(54) + '📝 研  究\n结 果 ４.８ GHz\n' + '尾注\n'.repeat(50)
  await t.seed(2)
  await write(page, t, body)
  await page.goto(link(t, body, '研究结果 4.8'))
  const locate = button(page, '定位检索词')
  await expect(locate).toBeVisible()
  await expect.poll(() => selection(t.field)).toBe('研  究\n结 果 ４.８')
  await expect(t.field).toBeInViewport()
  expect(await t.field.evaluate((el) => el.scrollTop / el.scrollHeight)).toBeGreaterThan(0.25)
  await page.screenshot({ path: info.outputPath('translation-hit.png') })
  await t.field.press('Home')
  await locate.click()
  await expect.poll(() => selection(t.field)).toBe('研  究\n结 果 ４.８')
  await t.field.fill('未保存的改动')
  await expect(locate).toHaveCount(0)
  await page.reload()
  await expect(t.field).toHaveValue('未保存的改动')
  await expect(page.getByText(/已保留当前草稿/)).toBeVisible()
  await expect(locate).toHaveCount(0)
})

test('old results cannot point at a newer save even when the same phrase exists', async ({
  page,
  translation: t,
}) => {
  await t.seed(2, '英文')
  const old = 'study 1'
  await write(page, t, old, '英文')
  await write(page, t, 'study 2', '英文')
  await page.goto(link(t, old, 'study', '英文'))
  await expect(t.field).toHaveValue('study 2')
  await expect(page.getByText('译文已更新，请重新检索。')).toBeVisible()
  await expect(button(page, '定位检索词')).toHaveCount(0)
  expect(await selection(t.field)).toBe('')
  await page.goto(link(t, 'study 2', 'study', '英文'))
  await expect.poll(() => selection(t.field)).toBe('study')
  const saved = await page.request.put(t.path + '/pages/2', { data: { body: 'New OCR text' } })
  expect(saved.ok()).toBe(true)
  await page.reload()
  await expect(page.getByText(/原文已更改，请核对本页译文/)).toBeVisible()
  await expect(button(page, '定位检索词')).toHaveCount(0)
  expect(await selection(t.field)).toBe('')
})
