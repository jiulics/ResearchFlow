import { test as base, expect } from './research-fixtures.js'

const text = (page) => page.getByLabel('项目术语内容')
const picker = (page) => page.getByLabel('项目术语库')
const button = (page, name) => page.getByRole('button', { name, exact: true })
const save = (page) => button(page, '保存项目术语').click()
const path = (id) => '/api/glossaries/' + id

const test = base.extend({
  glossary: async ({ page, paper }, use) => {
    const ids = []
    const open = async (target = page) => {
      await target.goto('/#/reader/' + paper.id)
      await button(target, '对照翻译').click()
      await target.locator('.project-glossary summary').click()
      await picker(target).selectOption(ids[0])
      await expect(text(target)).toBeEditable()
    }
    try {
      for (const name of ['甲项目', '乙项目']) {
        const data = { name, paper_ids: [paper.id] }
        const result = await page.request.post('/api/projects', { data })
        const id = String((await result.json()).id)
        ids.push(id)
        await page.request.put(path(id), { data: { body: name } })
      }
      await open()
      const read = async (index) => (await (await page.request.get(path(ids[index]))).json()).body
      await use({ ids, open, read })
    } finally {
      for (const key of ids) {
        await page.request.delete('/api/projects/' + key)
        await page.request.delete('/api/projects/' + key + '?permanent=true')
      }
    }
  },
})

test('跨窗口保存必须核对新内容，合并后依然验证版本', async ({ page, glossary }) => {
  const other = await page.context().newPage()
  try {
    await glossary.open(other)
    await text(page).fill('A = 甲')
    await text(other).fill('B = 乙')
    await save(page)
    await expect.poll(() => glossary.read(0)).toBe('A = 甲')
    await save(other)
    const newest = other.getByLabel('最新项目术语')
    await expect(newest).toHaveValue('A = 甲')
    await expect(text(other)).toHaveValue('B = 乙')
    await expect(button(other, '保存项目术语')).toBeDisabled()
    await button(other, '用草稿继续编辑').click()
    await expect(other.getByLabel('已保存术语正文')).toHaveValue('A = 甲')
    await expect(text(other)).toBeEditable()
    await text(other).fill('A = 甲\nB = 乙')
    await save(other)
    await expect.poll(() => glossary.read(0)).toBe('A = 甲\nB = 乙')
    await text(page).fill('C = 丙')
    await save(page)
    await expect(page.getByLabel('最新项目术语')).toHaveValue('A = 甲\nB = 乙')
    page.once('dialog', (dialog) => dialog.dismiss())
    await button(page, '采用最新内容').click()
    await expect(text(page)).toHaveValue('C = 丙')
    page.once('dialog', (dialog) => dialog.accept())
    await button(page, '采用最新内容').click()
    await expect(text(page)).toHaveValue('A = 甲\nB = 乙')
  } finally {
    await other.close()
  }
})

test('切项目和迟到的旧响应不覆盖两个项目的草稿', async ({ page, glossary }) => {
  const [a, b] = glossary.ids
  await text(page).fill('甲项目未保存')
  const match = (url) => url.pathname === path(b)
  let release, loaded
  const hold = new Promise((r) => {
    release = r
  })
  const captured = new Promise((r) => {
    loaded = r
  })
  await page.route(
    match,
    async (route) => {
      const result = await route.fetch()
      loaded()
      await hold
      await route.fulfill({ response: result })
    },
    { times: 1 },
  )
  try {
    await picker(page).selectOption(b)
    await captured
    await expect(text(page)).not.toBeEditable()
    await picker(page).selectOption(a)
    await expect(text(page)).toHaveValue('甲项目未保存')
    await page.request.put(path(b), { data: { body: '乙项目新版' } })
    await picker(page).selectOption(b)
    await expect(text(page)).toHaveValue('乙项目新版')
    await text(page).fill('乙项目未保存')
  } finally {
    release()
  }
  await page.waitForLoadState('networkidle')
  await expect(text(page)).toHaveValue('乙项目未保存')
  await page.reload()
  await glossary.open()
  await expect(text(page)).toHaveValue('甲项目未保存')
  await picker(page).selectOption(b)
  await expect(text(page)).toHaveValue('乙项目未保存')
  await save(page)
  await expect.poll(() => glossary.read(1)).toBe('乙项目未保存')
  expect(await glossary.read(0)).toBe('甲项目')
})

test('论文移出项目后拒绝旧窗口写入，保留未提交草稿', async ({ page, glossary, paper }) => {
  await text(page).fill('未关联不能写回')
  const result = await page.request.patch('/api/papers/' + paper.id, { data: { project_ids: [] } })
  expect(result.ok()).toBe(true)
  await save(page)
  await expect(page.locator('.project-glossary').getByRole('alert')).toContainText('未关联')
  await expect(text(page)).toHaveValue('未关联不能写回')
  await expect(button(page, '导出草稿')).toBeEnabled()
  expect(await glossary.read(0)).toBe('甲项目')
})

test('上个项目的保存响应迟到不会清除当前输入和提示', async ({ page, glossary }) => {
  const [a, b] = glossary.ids
  let release
  const hold = new Promise((resolve) => {
    release = resolve
  })
  await page.route(
    '**' + path(a),
    async (route) => {
      const result = await route.fetch()
      await hold
      await route.fulfill({ response: result })
    },
    { times: 1 },
  )
  await text(page).fill('仅保存到甲项目')
  const done = page.waitForResponse('**' + path(a))
  try {
    await save(page)
    await expect(text(page)).not.toBeEditable()
    await picker(page).selectOption(b)
    await text(page).fill('保留乙项目输入')
  } finally {
    release()
  }
  expect((await done).ok()).toBe(true)
  await page.waitForLoadState('networkidle')
  await expect(text(page)).toHaveValue('保留乙项目输入')
  await expect(page.getByText('项目术语已保存')).toHaveCount(0)
  expect(await glossary.read(1)).toBe('乙项目')
  await picker(page).selectOption(a)
  await expect(text(page)).toHaveValue('仅保存到甲项目')
})

test('导入预览只随所属项目恢复，离开预览不改原术语', async ({ page, glossary }) => {
  const [a, b] = glossary.ids
  await page.getByLabel('术语文件').setInputFiles({
    name: 'alpha.tsv',
    mimeType: 'text/plain',
    buffer: Buffer.from('axis\t轴'),
  })
  const review = page.getByLabel('导入文本')
  await review.fill('axis\t坐标轴')
  await picker(page).selectOption(b)
  await expect(review).toHaveCount(0)
  await expect(text(page)).toHaveValue('乙项目')
  await picker(page).selectOption(a)
  await expect(review).toHaveValue('axis\t坐标轴')
  await page.reload()
  await button(page, '对照翻译').click()
  await page.locator('.project-glossary summary').click()
  await picker(page).selectOption(a)
  await expect(review).toHaveValue('axis\t坐标轴')
  await button(page, '取消导入').click()
  await expect(text(page)).toHaveValue('甲项目')
  expect(await glossary.read(0)).toBe('甲项目')
})
