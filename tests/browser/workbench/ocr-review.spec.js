import { test, expect } from './research-fixtures.js'

const region = (page) => page.getByRole('region', { name: '本页文字' })
const list = (page) => region(page).getByRole('region', { name: '数字与符号核对' })
const toggle = (page) => list(page).getByRole('button', { name: /核对数字与符号/ })
const field = (page) => region(page).getByLabel('文字草稿')
const button = (page, name) => region(page).getByRole('button', { name })

async function openReview(page, paper, text) {
  const info = await (await page.request.get('/api/papers/' + paper.id)).json()
  const path = '/api/reading/' + info.id + '/' + info.version_id + '/pages/1'
  expect((await page.request.put(path, { data: { body: text } })).ok()).toBe(true)
  await page.getByRole('button', { name: '文字', exact: true }).click()
  await expect(toggle(page)).toHaveAttribute('aria-expanded', 'false')
  await toggle(page).click()
  return path
}

async function selected(page, name, occurrence, expectedText, index) {
  await button(page, name).nth(occurrence).click()
  await expect(field(page)).toBeFocused()
  const bounds = await field(page).evaluate((el) => [el.selectionStart, el.selectionEnd])
  expect(bounds).toEqual([index, index + expectedText.length])
}

test('OCR review selects the right copy on a long mobile page and only saves on request', async ({
  page,
  paper,
  reader,
}) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await expect(reader).toBeVisible()
  const gap = '🧪 采样数据 640 x 480，YOLOv8\r\n'.repeat(80)
  const original = '第 1 组 93 . 5%\r\n' + gap + '第 2 组 93 . 5%\r\n1.2 x 10⁻³，样本 1O2'
  const text = original.replaceAll('\r\n', '\n')
  const path = await openReview(page, paper, original)
  await expect(toggle(page)).toContainText('4 处')
  await expect(list(page).locator('mark')).toHaveCount(3)
  await button(page, '下一组').click()
  await expect(list(page).locator('mark')).toHaveText('O')
  await expect(list(page).locator('code')).toContainText('1O2')
  await button(page, '上一组').click()
  await selected(page, /小数点空格/, 1, ' . ', text.lastIndexOf(' . '))
  await expect(field(page)).toHaveValue(text)
  await expect(button(page, '保存文字')).toBeDisabled()
  expect(await field(page).evaluate((el) => el.scrollTop)).toBeGreaterThan(500)
  await page.keyboard.insertText('.')
  await selected(page, /小数点空格/, 0, ' . ', text.indexOf(' . '))
  expect(await field(page).evaluate((el) => el.scrollTop)).toBeLessThan(30)
  await page.keyboard.insertText('.')
  const decimals = text.replaceAll(' . ', '.')
  await selected(page, /乘号或字母/, 0, 'x', decimals.lastIndexOf('x'))
  await page.keyboard.insertText('×')
  await selected(page, /字母或数字/, 0, 'O', decimals.lastIndexOf('O'))
  await page.keyboard.insertText('0')
  await expect(list(page)).toContainText('本页暂未发现可疑片段')
  const corrected = decimals.replace('x 10⁻³', '× 10⁻³').replace('1O2', '102')
  await expect(field(page)).toHaveValue(corrected)
  expect(await region(page).evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
  const saved = async () => (await (await page.request.get(path)).json()).body
  expect(await saved()).toBe(original)
  await button(page, '保存文字').click()
  await expect(region(page).locator('.rf-text-body')).toHaveText(corrected)
  await expect.poll(saved).toBe(corrected)
})

test('review follows the draft through a conflict and page switches', async ({
  page,
  reader,
  paper,
}) => {
  await expect(reader).toBeVisible()
  const path = await openReview(page, paper, '1O2 项，1.2 X 10⁻³')
  await selected(page, /字母或数字/, 0, 'O', 1)
  await page.keyboard.insertText('0')
  const pending = '102 项，1.2 X 10⁻³'
  await expect(field(page)).toHaveValue(pending)
  const other = '另一窗口已保存 42 . 8%'
  expect((await page.request.put(path, { data: { body: other } })).ok()).toBe(true)
  await button(page, '保存文字').click()
  await expect(region(page).getByLabel('最新文字')).toHaveValue(other)
  await expect(field(page)).not.toBeEditable()
  await expect(list(page)).toHaveCount(0)
  await button(page, '用草稿继续校订').click()
  await expect(toggle(page)).toContainText('1 处')
  await page.getByLabel('下一页').click()
  await expect(region(page).locator('.rf-text-body')).toContainText('Evidence')
  await expect(list(page)).toHaveCount(0)
  await button(page, '第 1 页').click()
  await expect(field(page)).toHaveValue(pending)
  await toggle(page).click()
  await selected(page, /乘号或字母/, 0, 'X', pending.indexOf('X'))
  await page.keyboard.insertText('×')
  expect((await (await page.request.get(path)).json()).body).toBe(other)
  await button(page, '保存文字').click()
  await expect(region(page).locator('.rf-text-body')).toHaveText(pending.replace('X', '×'))
})
