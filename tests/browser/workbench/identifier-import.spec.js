import { test, expect, submitEditor } from './research-fixtures.js'

async function openDialog(page, title, failOnce) {
  const calls = []
  await page.route('**/api/bibliography/lookup**', async (route) => {
    const id = new URL(route.request().url()).searchParams.get('identifier')
    calls.push(id)
    if (failOnce === id && calls.filter((value) => value === id).length === 1) {
      return route.fulfill({ status: 502, json: { detail: '模拟书目服务暂不可用' } })
    }
    const key = id.startsWith('10.') ? 'doi' : 'arxiv_id'
    return route.fulfill({ json: { title: title + ' ' + id, [key]: id, authors: ['Synthetic'] } })
  })
  await page.goto('/#/library')
  await page.locator('#import-papers').click()
  const dialog = page.locator('.editor-dialog')
  await dialog.getByRole('button', { name: 'DOI / arXiv' }).click()
  const input = dialog.locator('[name=identifiers]')
  const preview = dialog.getByRole('region', { name: '编号预览' })
  const saved = async () =>
    (await (await page.request.get('/api/papers')).json()).filter((paper) =>
      paper.title.startsWith(title),
    )
  return { dialog, input, preview, calls, saved }
}

test('mixed identifiers stay local until confirmation and only checked rows reach the selected collections', async ({
  page,
  title,
}) => {
  await page.goto('/#/library')
  const [project, folder, tag] = await page.evaluate(async (name) => {
    const destinations = []
    for (const kind of ['projects', 'folders', 'tags']) {
      const result = await fetch('/api/' + kind, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name }),
      })
      if (!result.ok) throw new Error('Could not create synthetic ' + kind)
      destinations.push(await result.json())
    }
    return destinations
  }, title)
  await page.reload()
  const doi = '10.5555/' + title.slice(-8)
  const { input, dialog, preview, calls, saved } = await openDialog(page, title)
  await input.fill(
    [
      'https://doi.org/' + doi.toUpperCase() + '?ref=synthetic#p4',
      'DOI： ' + doi,
      'https://arxiv.org/html/2501.00001v3#fig1',
      '2501.00001v2',
      '2501.00001v0',
    ].join('\n'),
  )
  await expect(preview).toContainText('已选 3 项')
  await expect(preview).toContainText('重复 1')
  await expect(preview).toContainText('无效 1')
  expect(await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
  await preview.getByRole('button', { name: '仅看问题' }).click()
  await expect(preview.locator('li')).toHaveCount(1)
  await preview.getByRole('button', { name: '定位第 5 行' }).click()
  expect(await input.evaluate((el) => el.value.slice(el.selectionStart, el.selectionEnd))).toBe(
    '2501.00001v0',
  )
  await page.keyboard.type('2501.00001v2')
  await expect(preview).toContainText('重复 2')
  await preview.getByRole('button', { name: '取消全选' }).click()
  await preview.getByRole('checkbox', { name: '导入 ' + doi }).check()
  await dialog.getByLabel('添加到项目').selectOption({ label: title })
  await dialog.getByLabel('目标文件夹').selectOption({ label: title })
  await dialog.locator('summary').filter({ hasText: '导入标签' }).click()
  await dialog.getByRole('checkbox', { name: title }).check()
  expect(calls).toEqual([])
  expect(await saved()).toEqual([])
  await submitEditor(page)
  expect(calls).toEqual([doi])
  expect(await saved()).toMatchObject([
    { doi, project_ids: [project.id], folder_ids: [folder.id], tag_ids: [tag.id] },
  ])
})

test('a failed lookup can be retried without querying the already saved identifier', async ({
  page,
  title,
}) => {
  const doi = '10.5555/' + title.slice(-8)
  const other = '2501.00123v2'
  const { input, dialog, preview, calls, saved } = await openDialog(page, title, other)
  await input.fill(doi + '\nhttps://arxiv.org/pdf/' + other + '.pdf#page=3')
  await dialog.getByRole('button', { name: '联网查询并导入' }).click()
  await expect(preview.locator('[data-id-state=failed]')).toContainText('模拟书目服务暂不可用', {
    timeout: 12000,
  })
  await expect(preview.locator('[data-id-state=added]')).toContainText('已保存')
  expect(await saved()).toHaveLength(1)
  await expect(dialog.getByRole('button', { name: '重试查询并导入' })).toBeVisible()
  await input.fill('doi.org/' + doi.toUpperCase() + '\narXiv: ' + other)
  await expect(preview).toContainText('已选 1 项')
  await submitEditor(page)
  expect(calls).toEqual([doi, other, other])
  const papers = await saved()
  expect(papers).toHaveLength(2)
  expect(papers.find((item) => item.arxiv_id)).toMatchObject({ arxiv_id: other })
})

test('a local save retry reuses metadata and long identifiers fit a narrow viewport', async ({
  page,
  title,
}) => {
  await page.setViewportSize({ width: 430, height: 780 })
  const { input, dialog, preview, calls, saved } = await openDialog(page, title)
  const doi = '10.5555/' + title.slice(-8)
  await input.fill(doi + '\n10.5555/' + 'z'.repeat(400))
  const boxes = preview.getByRole('checkbox')
  await boxes.last().uncheck()
  expect(await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
  expect(await preview.locator('ul').evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(
    true,
  )
  let fail = true
  await page.route('**/api/papers', (route) => {
    if (route.request().method() !== 'POST' || !fail) return route.continue()
    fail = false
    return route.fulfill({ status: 409, json: { detail: '模拟本地保存中断' } })
  })
  await dialog.getByRole('button', { name: '联网查询并导入' }).click()
  await expect(preview.locator('[data-id-state=failed]')).toContainText('模拟本地保存中断')
  await expect(dialog.getByRole('button', { name: '重试本地保存' })).toBeVisible()
  await submitEditor(page)
  expect(calls).toEqual([doi])
  expect(await saved()).toHaveLength(1)
})

test('stopping during the interval keeps saved records and resumes from the remaining rows', async ({
  page,
  title,
}) => {
  const first = '10.5555/' + title.slice(-8)
  const second = first + '.follow-up'
  const { input, dialog, preview, calls, saved } = await openDialog(page, title)
  await input.fill(first + '\n' + second)
  await dialog.getByRole('button', { name: '联网查询并导入' }).click()
  await expect(preview.locator('[data-id-state=added]')).toHaveCount(1)
  await dialog.getByRole('button', { name: '停止后续查询' }).click()
  await expect(dialog.getByRole('alert')).toContainText('还有 1 项')
  expect(calls).toEqual([first])
  expect(await saved()).toHaveLength(1)
  await submitEditor(page)
  expect(calls).toEqual([first, second])
  expect(await saved()).toHaveLength(2)
})

test('a large list can jump to a hidden bad line and correct it without doing any lookups', async ({
  page,
  title,
}) => {
  const { input, dialog, preview, calls } = await openDialog(page, title)
  const values = Array.from({ length: 64 }, (_, i) => '10.5555/item-' + i)
  values[42] = '2513.00001v1'
  await input.fill(values.join('\n'))
  await expect(preview).toContainText('已选 63 项')
  await expect(preview.locator('[data-id-state]')).toHaveCount(30)
  await preview.getByRole('button', { name: '再显示 30 项' }).click()
  await expect(preview.locator('[data-id-state]')).toHaveCount(60)
  await preview.getByRole('button', { name: '仅看问题' }).click()
  await preview.getByRole('button', { name: '定位第 43 行' }).click()
  await expect(input).toBeFocused()
  await expect
    .poll(() =>
      input.evaluate((el) => {
        const line = el.scrollHeight / 64
        return el.scrollTop <= 42 * line && el.scrollTop + el.clientHeight >= 43 * line
      }),
    )
    .toBe(true)
  await page.keyboard.type('2512.00001v1')
  await expect(preview).toContainText('已选 64 项')
  expect((await input.inputValue()).split('\n')[42]).toBe('2512.00001v1')
  await page.keyboard.press('Escape')
  await expect(dialog).toBeHidden()
  expect(calls).toEqual([])
})
