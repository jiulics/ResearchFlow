import { test, expect, createProject } from './research-fixtures.js'

const path = '/api/projects/search'
function field(page) {
  return page.getByRole('combobox', { name: '搜索工作区' })
}
const options = (page) => page.getByRole('listbox', { name: '匹配资料' }).getByRole('option')
const shortcut = async (page) => {
  await page.keyboard.press('Control+k')
  await expect(field(page)).toBeFocused()
}
const projectId = async (card) => Number(await card.getAttribute('data-project-id'))

test('compose Chinese project names and accept the latest query before its response', async ({
  page,
  title,
}) => {
  const name = '融合实验 ' + title
  const id = await projectId(await createProject(page, name))
  await page.goto('/#/overview', { waitUntil: 'domcontentloaded' })
  const extra = [],
    searches = []
  page.on('request', (request) => {
    const url = new URL(request.url()).pathname
    if (
      request.method() === 'GET' &&
      /^\/api\/(papers|runs|projects|documents|servers|tags)$/.test(url)
    )
      extra.push(url)
    if (url === path) searches.push(request.postDataJSON().q)
  })
  await shortcut(page)
  const input = field(page)
  await input.evaluate((element) => {
    element.dispatchEvent(new CompositionEvent('compositionstart', { bubbles: true }))
    element.value = 'ronghe'
    element.dispatchEvent(new InputEvent('input', { bubbles: true, isComposing: true }))
    element.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, isComposing: true }),
    )
  })
  await expect(input).toBeFocused()
  await input.evaluate((element, name) => {
    element.value = name
    element.dispatchEvent(new CompositionEvent('compositionend', { bubbles: true, data: name }))
  }, name)
  await input.press('Enter')
  await expect(page).toHaveURL(new RegExp('/projects/' + id + '$'))
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(name)
  expect(extra).toEqual([])
  expect(searches.filter(Boolean)).toEqual([name])
})

test('discard stale results, select by keyboard, and dismiss the search dialog', async ({
  page,
  title,
}, info) => {
  const first = '资料甲 ' + title,
    second = '资料乙 ' + title
  const expectedId = await projectId(await createProject(page, first))
  await createProject(page, second)
  let release
  const gate = new Promise((resolve) => {
    release = resolve
  })
  let responded = false
  await page.route('**' + path, async (route) => {
    if (route.request().postDataJSON().q !== first) return route.continue()
    const response = await route.fetch()
    await gate
    await route.fulfill({ response })
    responded = true
  })
  await shortcut(page)
  const input = field(page)
  const start = page.waitForRequest((r) => r.url().endsWith(path) && r.postDataJSON().q === first)
  await input.fill(first)
  await start
  try {
    await input.fill(second)
    await expect(options(page)).toHaveCount(1)
    await expect(options(page)).toContainText(second)
  } finally {
    release()
  }
  await expect.poll(() => responded).toBe(true)
  await expect(options(page)).toContainText(second)
  await input.press('Escape')
  await expect(input).toBeHidden()
  await shortcut(page)
  await input.fill(title)
  await expect(options(page)).toHaveCount(2)
  await expect(options(page).first()).toContainText(second)
  await input.press('ArrowDown')
  await expect(options(page).last()).toHaveAttribute('aria-selected', 'true')
  await page.screenshot({ path: info.outputPath('project-finder.png') })
  await input.press('Enter')
  await expect(page).toHaveURL(new RegExp('/projects/' + expectedId + '$'))
})

test('find an older figure twice by its version in an isolated example', async ({
  page,
  request,
}) => {
  await page.goto('/#/tour', { waitUntil: 'domcontentloaded' })
  await page.getByRole('button', { name: '打开临时工作区' }).click()
  await expect(page.locator('.example-bar')).toBeVisible()
  const sample = await page.evaluate(() => sessionStorage.getItem('researchflow.sample'))
  expect(sample).toBeTruthy()
  const headers = { 'X-ResearchFlow-Example': sample }
  try {
    const [first] = await (await request.get('/api/plots/saved', { headers })).json()
    const created = await request.post('/api/plots/saved', {
      headers,
      data: { name: first.name, config: first.config },
    })
    expect(created.status()).toBe(201)
    for (let i = 0; i < 2; i++) {
      await shortcut(page)
      await field(page).fill(first.name)
      const charts = options(page).filter({ hasText: '图表' })
      await expect(charts).toHaveCount(2)
      await charts.filter({ hasText: 'v1' }).click()
      const modal = page.getByRole('dialog', { name: '保存与版本' })
      await expect(modal.locator('[aria-pressed="true"][data-version]')).toContainText('v1')
      await modal.getByLabel('关闭版本').click()
      await expect(page).not.toHaveURL(/saved=/)
    }
  } finally {
    await request.delete('/api/example', { headers })
  }
})
