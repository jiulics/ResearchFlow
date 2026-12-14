import { test, expect, paperFile } from './research-fixtures.js'

const button = (page, name) => page.getByRole('button', { name, exact: true })
async function clip(page, reader) {
  await button(page, '截图').click()
  const { x, y } = await reader.boundingBox()
  await page.mouse.move(x + 20, y + 30)
  await page.mouse.down()
  await page.mouse.move(x + 250, y + 140, { steps: 5 })
  await page.mouse.up()
  await expect(button(page, '截图存为笔记')).toBeVisible()
}
test('旧页截图不拦截新页摘录，返回旧页仍能使用截图', async ({ page, reader }) => {
  await clip(page, reader)
  await page.getByLabel('下一页').click()
  const heading = reader.locator('.rf-text span').filter({ hasText: 'Evidence' })
  await heading.selectText()
  await heading.dispatchEvent('keyup', { key: 'Shift' })
  await expect(button(page, '截图存为笔记')).toHaveCount(0)
  await expect(button(page, '摘录到笔记')).toBeVisible()
  await page.getByLabel('上一页').click()
  await expect(button(page, '截图存为笔记')).toBeVisible()
})

test('截图在后台上传时切换文献，晚到的响应不会夺回窗口', async ({ page, reader, paper }) => {
  await clip(page, reader)
  const target = '/api/figures'
  let resume
  const gate = new Promise((resolve) => {
    resume = resolve
  })
  await page.route('**' + target, async (route) => {
    await gate
    await route.continue()
  })
  const waiting = page.waitForRequest('**' + target)
  const created = page.waitForResponse(
    (r) => r.url().endsWith('/api/documents') && r.request().method() === 'POST',
  )
  try {
    await button(page, '截图存为笔记').click()
    await waiting
    await page.locator('.reader-head').getByText('文献中心').click()
    await expect(page.locator('[data-paper-id="' + paper.id + '"]')).toBeVisible()
  } finally {
    resume()
  }
  const saved = await (await created).json()
  expect(saved.evidence[0].text).toBe('论文截图')
  expect(saved.evidence[0].path).toContain('/reader/' + paper.id + '?version=')
  expect(saved.body).toMatch(/rf-image:\d+/)
  await page.waitForLoadState('networkidle')
  await expect(page).toHaveURL(/#\/library$/)
})

async function linkProject(page, id, name) {
  const req = await page.request.post('/api/projects', { data: { name, paper_ids: [id] } })
  expect(req.ok()).toBe(true)
  return (await req.json()).id
}

test('多项目论文的历史摘录明确选择项目，来源回跳原版和原页', async ({ page, paper, title }) => {
  const api = '/api/papers/' + paper.id
  const ids = []
  try {
    ids.push(await linkProject(page, paper.id, '甲项目 ' + title))
    ids.push(await linkProject(page, paper.id, '乙项目 ' + title))
    const original = await (await page.request.get(api)).json()
    const next = await page.request.post(api + '/versions', {
      multipart: { file: paperFile(title, 'v2') },
    })
    expect(next.ok()).toBe(true)
    const path = '/reader/' + paper.id + '?version=' + original.version_id + '&page=2'
    await page.goto('/#' + path)
    const heading = page.locator('.rf-text span').filter({ hasText: 'Evidence' })
    await heading.selectText()
    await heading.dispatchEvent('keyup', { key: 'Shift' })
    const buttonSave = button(page, '摘录到笔记')
    await expect(buttonSave).toBeDisabled()
    await page.getByLabel('笔记项目').selectOption(String(ids[1]))
    const created = page.waitForResponse(
      (r) => r.url().endsWith('/api/documents') && r.request().method() === 'POST',
    )
    await buttonSave.click()
    const saved = await (await created).json()
    expect(saved.project_id).toBe(ids[1])
    expect(saved.evidence[0]).toMatchObject({ id: paper.id, path, text: 'Evidence' })
    await expect(page.getByLabel('Markdown 正文')).toHaveValue('> Evidence')
    await page.locator('details.rf-card summary').filter({ hasText: 'PDF #' }).click()
    await page.getByRole('link', { name: '打开来源 →' }).click()
    await expect(page.getByLabel('页码', { exact: true })).toHaveValue('2')
    await expect(page.locator('.rf-text')).toContainText('example v1')
  } finally {
    for (const id of ids) {
      await page.request.delete('/api/projects/' + id)
      await page.request.delete('/api/projects/' + id + '?permanent=true')
    }
  }
})

test('另一窗口移除论文的项目关联后，新摘录不再写入旧项目', async ({ page, paper, title }) => {
  const id = await linkProject(page, paper.id, title)
  try {
    const target = '/api/papers/' + paper.id
    await page.goto('/#/reader/' + paper.id)
    const heading = page.locator('.rf-text span').filter({ hasText: 'Introduction' })
    await heading.selectText()
    await heading.dispatchEvent('keyup', { key: 'Shift' })
    const project = page.getByLabel('笔记项目')
    await expect(project).toHaveValue(String(id))
    const patch = await page.request.patch(target, { data: { project_ids: [] } })
    expect(patch.ok()).toBe(true)
    const saves = []
    page.on('request', (r) => {
      if (r.method() === 'POST' && r.url().endsWith('/api/documents')) saves.push(r.postDataJSON())
    })
    const action = button(page, '摘录到笔记')
    await action.click()
    await expect(page.getByRole('alert')).toContainText('已移出所选项目')
    expect(saves).toHaveLength(0)
    await project.selectOption({ label: '不关联项目' })
    await action.click()
    await expect(page.getByLabel('Markdown 正文')).toHaveValue('> Introduction')
    expect(saves[0]).toMatchObject({ project_id: null, papers: [paper.id] })
  } finally {
    await page.request.delete('/api/projects/' + id)
    await page.request.delete('/api/projects/' + id + '?permanent=true')
  }
})
