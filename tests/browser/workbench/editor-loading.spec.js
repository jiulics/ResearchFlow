import { test, expect } from './research-fixtures.js'

test('the editor accepts input only after initial load and after the saved receipt', async ({
  page,
  title,
}) => {
  let unblock
  let gate = new Promise((resolve) => (unblock = resolve))
  await page.route('**/api/documents/catalog?kind=report**', async (route) => {
    await gate
    await route.continue()
  })
  const save = page.getByRole('button', { name: '保存报告', exact: true })
  const body = page.getByLabel('Markdown 正文')
  const heading = page.getByPlaceholder('文档标题')
  try {
    await page.goto('/#/reports')
    await expect(body).toBeDisabled({ timeout: 2500 })
    await expect(heading).toBeDisabled()
    await expect(save).toBeDisabled()
    unblock()
    await page.getByRole('button', { name: '新建报告' }).click()
    await heading.fill(title)
    await body.fill('First')
    gate = new Promise((resolve) => (unblock = resolve))
    await save.click()
    await expect(page.getByRole('button', { name: /版本历史.*v1/ })).toBeVisible()
    await expect(body).toBeDisabled()
    await expect(save).toBeDisabled()
    unblock()
    await body.fill('Second')
    await save.click()
    await expect(page.getByRole('button', { name: /版本历史.*v2/ })).toBeEnabled()
    await page.reload()
    await expect(body).toHaveValue('Second')
  } finally {
    unblock()
  }
})
