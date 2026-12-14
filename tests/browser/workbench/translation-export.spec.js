import { test, expect, button } from './translation-fixtures.js'
import { readExport } from './read-export.js'

async function word(page, label) {
  const [file] = await Promise.all([page.waitForEvent('download'), button(page, label).click()])
  expect(file.suggestedFilename()).toMatch(/-中文\.docx$/)
  return (await readExport(file, 'bilingual')).join('\n')
}

test('Word carries saved corrections, real source pages and an editable bilingual grid', async ({
  page,
  translation: t,
}) => {
  await t.seed(2)
  await t.open()
  await t.field.fill('本次改稿 0.6098 [4]')
  await expect(button(page, '导出已保存版本')).toBeVisible()
  await button(page, '保存校订').click()
  await expect(page.getByText('已保存校订')).toBeVisible()
  await page.getByLabel('导出文件类型').selectOption('docx')
  const body = await word(page, '导出已译页')
  for (const value of ['Introduction', '本次改稿 0.6098 [4]', '原文第 2 页', '译文 Evidence'])
    expect(body).toContain(value)
  expect(body).toMatch(/[0-9a-f]{64}/)
})

test('a correction in another window prompts a deliberate partial export', async ({
  page,
  translation: t,
}, testInfo) => {
  await t.seed(2)
  await t.open()
  await page.getByLabel('导出文件类型').selectOption('docx')
  const modify = async (number) => {
    const res = await page.request.put(t.path + '/pages/' + number, {
      data: { body: 'Revised page ' + number },
    })
    expect(res.ok()).toBeTruthy()
  }
  await modify(1)
  const conflict = page.waitForResponse((r) => r.url().includes('/export?') && r.status() === 409)
  await button(page, '导出已译页').click()
  await conflict
  await expect(page.getByText(/第 1 页原文有更新/)).toBeVisible()
  const body = await word(page, '仅导出匹配的 1 页')
  expect(body).toContain('原文第 2 页')
  expect(body).toContain('Evidence')
  expect(body).not.toContain('Introduction')
  await page.screenshot({ path: testInfo.outputPath('translation-export.png') })
  await modify(2)
  await button(page, '仅导出匹配的 1 页').click()
  await expect(button(page, '等待重译')).toBeDisabled()
  await button(page, '续译全文').click()
  await expect(button(page, '导出已译页')).toBeEnabled()
  expect(await word(page, '导出已译页')).toContain('译文 Revised page 2')
})
