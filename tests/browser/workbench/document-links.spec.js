import { test, expect } from './research-fixtures.js'
const button = (scope, name) => scope.getByRole('button', { name, exact: true })
const noteDialog = (page) => page.getByRole('dialog', { name: '引用笔记' })

async function createSource(request, title) {
  const response = await request.post('/api/documents', {
    data: {
      kind: 'note',
      title: '初稿 ' + title,
      body: '📌 记录\r\n复核结论\r\n这次采用交叉验证\r\n复核结论',
    },
  })
  expect(response.status()).toBe(201)
  const item = await response.json()
  const updated = await request.put('/api/documents/' + item.id, {
    data: { ...item, title: '新笔记 ' + title, body: '更新后正文' },
  })
  expect(updated.ok()).toBe(true)
  return item
}

test('quote the second matching passage in an old note and open it from report history', async ({
  page,
  request,
  title,
}, info) => {
  const source = await createSource(request, title)
  try {
    await page.goto('/#/reports', { waitUntil: 'domcontentloaded' })
    await button(page, '新建报告').click()
    await page.getByPlaceholder('文档标题').fill('周报 ' + title)
    const editor = page.getByLabel('Markdown 正文')
    await editor.fill('实验检查')
    await expect(button(page, '引用笔记')).toBeVisible()
    await button(page, '引用笔记').click()
    const popup = noteDialog(page)
    await popup.getByLabel('搜索笔记来源').fill(title)
    await popup.getByRole('button', { name: /新笔记/ }).click()
    await popup.getByLabel('笔记版本').selectOption('1')
    const text = popup.getByLabel('笔记原文')
    await expect(text).toHaveValue(/这次采用交叉验证/)
    await text.evaluate((area) => {
      area.focus()
      area.setSelectionRange(area.value.lastIndexOf('复核结论'), area.value.length)
    })
    await expect(button(popup, '插入来源')).toBeEnabled()
    const box = popup.getByLabel('正文同时插入摘录')
    expect((await box.boundingBox()).width).toBeLessThan(24)
    await page.screenshot({ path: info.outputPath('choose-quote.png') })
    await page.setViewportSize({ width: 390, height: 844 })
    expect(await popup.evaluate((el) => el.scrollWidth - el.clientWidth)).toBe(0)
    await page.screenshot({ path: info.outputPath('choose-quote-mobile.png') })
    await button(popup, '插入来源').click()
    await expect(popup).toBeHidden()
    await expect(editor).toHaveValue(/实验检查[\s\S]*复核结论[\s\S]*\[1\]/)
    await button(page, '保存报告').click()
    await expect(page.getByRole('status')).toContainText('已保存')
    await button(page, '版本历史 · v1').click()
    const history = page.getByRole('dialog', { name: '版本历史' })
    await history.getByText(/笔记《初稿/).click()
    const ref = history.getByRole('link', { name: '查看笔记原文' })
    const address = await ref.getAttribute('href')
    await ref.click()
    const view = page.getByRole('dialog', { name: '笔记原文' })
    await expect(view).toContainText('初稿 ' + title)
    await expect(view.locator('mark')).toHaveText('复核结论')
    expect(
      await view.locator('mark').evaluate((mark) => mark.previousSibling.textContent),
    ).toContain('这次采用交叉验证')
    expect(await view.evaluate((el) => el.scrollWidth - el.clientWidth)).toBe(0)
    await page.screenshot({ path: info.outputPath('note-source-mobile.png') })
    const ink = await view.evaluate((el) => getComputedStyle(el).color)
    await expect(view.locator('pre')).toHaveCSS('color', ink)
    await button(view, '关闭原文').click()
    await expect(history).toBeVisible()
    await button(history, '关闭版本历史').click()
    await page.goto('/' + address)
    await expect(page.locator('mark')).toHaveText('复核结论')
    await expect(page.getByText('初稿 ' + title, { exact: true })).toBeVisible()
  } finally {
    await request.delete('/api/documents/' + source.id)
  }
})

test('cancel an empty job picker without issuing a server command or losing a draft', async ({
  page,
  title,
}) => {
  const calls = []
  page.on('request', (r) => {
    if (new URL(r.url()).pathname.startsWith('/api/servers')) calls.push(r.url())
  })
  await page.goto('/#/knowledge', { waitUntil: 'domcontentloaded' })
  await button(page, '新建笔记').click()
  await page.getByPlaceholder('文档标题').fill(title)
  await expect(button(page, '引用训练任务')).toBeVisible()
  await button(page, '引用训练任务').click()
  const picker = page.getByRole('dialog', { name: '引用训练任务' })
  await expect(picker).toContainText('没有匹配的训练任务')
  await button(picker, '关闭').click()
  await expect(page.getByPlaceholder('文档标题')).toHaveValue(title)
  expect(calls).toEqual([])
})
