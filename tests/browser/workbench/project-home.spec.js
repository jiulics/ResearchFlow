import { test, expect, createProject, submitEditor } from './research-fixtures.js'

const button = (page, name) => page.getByRole('button', { name, exact: true })
const projectId = async (card) => Number(await card.getAttribute('data-project-id'))

function watchBulkReads(page) {
  const full = []
  const listener = (request) => {
    const { pathname } = new URL(request.url())
    if (
      request.method() === 'GET' &&
      /^\/api\/(papers|projects|runs|documents|plots\/saved|planning\/tasks|servers.*)$/.test(
        pathname,
      )
    )
      full.push(pathname)
  }
  page.on('request', listener)
  return () => {
    page.off('request', listener)
    expect(full).toEqual([])
  }
}

test('associate a paper, resume the measured PDF page and track a project task', async ({
  page,
  title,
  paper,
}, info) => {
  const doneWatching = watchBulkReads(page)
  const project = await createProject(page, 'Vision ' + title)
  const id = await projectId(project)
  const path = '/#/projects/' + id
  await project.getByText('项目首页').click()
  const resources = page.getByRole('region', { name: '项目资料' })
  await button(resources, '关联文献').click()
  await resources.getByLabel('搜索项目文献').fill(title)
  await button(resources, '关联 ' + title).click()
  await expect(resources.getByRole('status')).toContainText('已关联')
  await button(resources, '返回已关联').click()
  await expect(resources.getByRole('link', { name: new RegExp(title) })).toBeVisible()
  doneWatching()
  await resources.getByRole('link', { name: new RegExp(title) }).click()
  await expect(page.locator('.rf-text')).toContainText('Introduction')
  const recorded = page.waitForResponse(
    (r) =>
      r.url().includes('/projects/reading/' + paper.id + '/') &&
      r.request().method() === 'PUT' &&
      r.request().postDataJSON().page === 2,
  )
  await page.getByLabel('下一页').click()
  expect((await recorded).ok()).toBe(true)
  await page.goto(path)
  const reading = page.getByRole('region', { name: '最近阅读' })
  await expect(reading).toContainText('2 / 3 页')
  const plan = page.getByRole('region', { name: '研究计划' })
  await plan.getByLabel('下一项研究任务').fill('Review ' + title)
  await plan.getByLabel('研究阶段').selectOption('分析')
  await plan.getByLabel('截止日期').fill('2030-04-15')
  await button(plan, '添加').click()
  const task = plan.locator('[data-task-id]').filter({ hasText: title })
  await expect(task).toContainText('分析')
  await task.getByLabel('编辑待办').click()
  await page
    .getByRole('dialog')
    .getByLabel('任务名称')
    .fill('Check ' + title)
  await submitEditor(page)
  await task.getByRole('checkbox', { name: 'Check ' + title }).check()
  await expect(page.getByLabel('项目完成情况')).toHaveAttribute('value', '1')
  await page.screenshot({ path: info.outputPath('project-wide.png') })
  await page.setViewportSize({ width: 390, height: 844 })
  await page.reload({ waitUntil: 'domcontentloaded' })
  await expect(task.getByRole('checkbox')).toBeChecked()
  await expect(reading).toContainText('2 / 3 页')
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBe(0)
  await page.screenshot({ path: info.outputPath('project-mobile.png'), fullPage: true })
  const verifyOverview = watchBulkReads(page)
  await page.goto('/#/overview')
  await expect(reading).toContainText(title)
  await page.getByLabel('筛选和指定项目').selectOption(String(id))
  await expect(task).toContainText('Check ' + title)
  verifyOverview()
  page.once('dialog', (dialog) => dialog.accept())
  await task.getByLabel('删除待办').click()
  await expect(task).toHaveCount(0)
  await reading.getByRole('link', { name: new RegExp(title) }).click()
  await expect(page.locator('.reader-view').getByLabel('页码', { exact: true })).toHaveValue('2')
})

test('project resource links keep document types and membership distinct', async ({
  page,
  request,
  title,
  paper,
}) => {
  const project = await createProject(page, 'Analysis ' + title)
  const id = await projectId(project)
  const docs = []
  try {
    for (const kind of ['note', 'report']) {
      const response = await request.post('/api/documents', {
        data: { title: kind + ' ' + title, kind, project_id: id },
      })
      expect(response.status()).toBe(201)
      docs.push(await response.json())
    }
    await project.getByLabel('编辑项目').click()
    const picker = page.locator('.relation-picker').filter({ hasText: '关联文献' })
    await picker.locator('summary').click()
    await picker.getByLabel('搜索关联文献').fill(title)
    await picker.getByRole('checkbox', { name: title }).check()
    await submitEditor(page)
    await expect(project).toContainText('1 篇文献')
    await project.getByText('项目首页').click()
    const resources = page.getByRole('region', { name: '项目资料' })
    page.once('dialog', (dialog) => dialog.accept())
    await resources.getByLabel('移出项目 ' + title).click()
    await expect(resources.getByRole('status')).toContainText('已移出')
    expect((await request.get('/api/papers/' + paper.id)).ok()).toBe(true)
    await button(resources, '笔记 1').click()
    await expect(resources.getByText(docs[0].title)).toBeVisible()
    await expect(resources.getByText(docs[1].title)).toHaveCount(0)
    await button(resources, '报告 1').click()
    await expect(resources.getByRole('link', { name: new RegExp(docs[1].title) })).toHaveAttribute(
      'href',
      new RegExp('/reports\\?id=' + docs[1].id + '$'),
    )
  } finally {
    for (const doc of docs) await request.delete('/api/documents/' + doc.id)
  }
})
