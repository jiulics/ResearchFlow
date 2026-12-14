import { button, expect, test } from './translation-fixtures.js'

function barrier() {
  let release
  const wait = new Promise((resolve) => {
    release = resolve
  })
  return { wait, release }
}

test('a late translation belongs to the selected passage, not to the next page', async ({
  page,
  translation: { open, path },
}) => {
  await open()
  const request = barrier()
  const response = barrier()
  await page.route(path + '/translate', async (route) => {
    request.release(route.request().postDataJSON())
    await response.wait
    await route.fulfill({ json: { translated: '这是上一页的译文' } })
  })
  const heading = page.locator('.rf-text span').filter({ hasText: 'Introduction' })
  await heading.selectText()
  await heading.dispatchEvent('keyup', { key: 'Shift' })
  await button(page, '选段').click()
  expect(await request.wait).toMatchObject({ page: 1, selection: 'Introduction' })
  await page.getByLabel('下一页').click()
  await expect(page.getByRole('img', { name: 'PDF 第 2 页' })).toBeVisible()
  response.release()
  await expect(page.getByText('正在翻译…')).toHaveCount(0)
  await expect(page.getByText('这是上一页的译文')).toHaveCount(0)
})

test('retrieve progress after a temporary disconnect without submitting twice', async ({
  page,
  translation: { open, path },
}) => {
  const job = { id: 'resumable', total: 1, current: 0 }
  let submits = 0
  let checks = 0
  await page.route(path + '/translate', async (route) => {
    submits++
    await route.fulfill({ json: job })
  })
  await page.route('/api/work/resumable', async (route) => {
    if (++checks === 1) return route.abort()
    await route.fulfill({ json: { ...job, state: 'done', current: 1 } })
  })
  await open()
  await expect(page.getByLabel('校订译文')).toHaveValue(/Introduction/)
  await page.getByLabel('下一页').click()
  await button(page, '翻译本页').click()
  await expect(button(page, '翻译本页')).toBeDisabled()
  await button(page, '重新获取进度').click({ timeout: 3000 })
  await expect(page.getByText('翻译完成')).toBeVisible()
  await expect(button(page, '翻译本页')).toBeEnabled()
  expect(submits).toBe(1)
  expect(checks).toBe(2)
})

test('a previous service loses its job on restart, but the saved pages remain available', async ({
  page,
  translation: { open, path },
}) => {
  const key = path.slice(4) + '/translations?language=中文'
  // The paper fixture is already in the running library tab.
  await page.evaluate((key) => sessionStorage.setItem(key, 'expired'), key)
  await open()
  await expect(page.getByText(/服务已重启/)).toBeVisible()
  await expect(button(page, '续译全文')).toBeEnabled()
  await expect(page.getByLabel('校订译文')).toHaveValue(/Introduction/)
  expect(await page.evaluate((key) => sessionStorage.getItem(key), key)).toBeNull()
  await page.reload()
  await button(page, '对照翻译').click()
  await expect(page.getByLabel('校订译文')).toHaveValue(/Introduction/)
  await expect(page.getByText(/服务已重启/)).toHaveCount(0)
})
