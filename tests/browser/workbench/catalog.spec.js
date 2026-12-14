import { readFile } from 'node:fs/promises'
import { test, expect, createProject, submitEditor, paperFile } from './research-fixtures.js'

test('edit, archive and restore a project from the trash', async ({ page, title }) => {
  const project = await createProject(page, title)
  await project.getByLabel('编辑项目').click()
  await page.locator('[name=project-description]').fill('Revised project summary')
  await submitEditor(page)
  await expect(project).toContainText('Revised project summary')
  await project.getByTitle('归档项目').click()
  await expect(project).toHaveCount(0)
  await page.getByRole('button', { name: '已归档', exact: true }).click()
  await project.getByTitle('取消归档').click()
  await expect(project).toHaveCount(0)
  await page.getByRole('button', { name: '进行中', exact: true }).click()
  page.once('dialog', (dialog) => dialog.accept())
  await project.getByTitle('移至回收站').click()
  await expect(project).toHaveCount(0)
  await page.getByRole('button', { name: '回收站', exact: true }).click()
  await project.getByLabel('恢复项目').click()
  await expect(project).toHaveCount(0)
  await page.getByRole('button', { name: '进行中', exact: true }).click()
  await expect(project).toContainText('Revised project summary')
})

test('add a reference to a project, folder and tag, then search by DOI', async ({
  page,
  title,
}) => {
  const names = ['项目 ', '文件夹 ', '标签 '].map((prefix) => prefix + title)
  await createProject(page, names[0])
  await page.goto('/#/library')
  for (const [kind, name] of [
    ['文件夹', names[1]],
    ['标签', names[2]],
  ]) {
    await page.getByLabel('新建' + kind).click()
    await page.locator('[name=category-name]').fill(name)
    await submitEditor(page)
    await expect(page.locator('.category-link').filter({ hasText: name })).toBeVisible()
  }
  await page.locator('#new-paper').click()
  await page.locator('[name=paper-title]').fill(title)
  await page.locator('[name=paper-authors]').fill('Lin\nWang')
  const doi = '10.5555/' + title.split(' ')[1]
  await page.locator('input[name=doi]').fill(doi)
  for (const name of names) {
    const picker = page.locator('.relation-picker').filter({ hasText: name })
    await picker.locator('summary').click()
    await picker.getByRole('checkbox', { name }).check()
  }
  await submitEditor(page)
  const ref = page.locator('[data-paper-id]').filter({ hasText: title })
  await expect(ref).toContainText(names[2])
  await page.reload()
  for (const name of names) {
    await page.locator('.collections').getByRole('button', { name, exact: true }).click()
    await expect(ref).toContainText('Lin、Wang')
  }
  await page.locator('#paper-search').fill('unrelated')
  await expect(ref).toHaveCount(0)
  await page.locator('#paper-search').fill(doi)
  await expect(ref).toContainText(doi)
  await page.goto('/#/projects')
  await expect(page.locator('[data-project-id]').filter({ hasText: names[0] })).toContainText(
    '1 篇文献',
  )
})

test('add a PDF revision, recover the original bytes and restore the reference', async ({
  page,
  paper,
  title,
}) => {
  await paper.row.locator('.reference-title').click()
  const dialog = page.locator('.paper-files')
  const revised = paperFile(title, 'v2')
  await dialog.locator('[name=version]').setInputFiles(revised)
  await expect(dialog.locator('.section-head').filter({ hasText: revised.name })).toContainText(
    '当前版本',
  )
  const pending = page.waitForEvent('download')
  await dialog
    .locator('.section-head')
    .filter({ hasText: paper.file.name })
    .getByTitle('下载 PDF')
    .click()
  const bytes = await readFile(await (await pending).path())
  expect(bytes.equals(paper.file.buffer)).toBe(true)
  await dialog.getByLabel('关闭').click()
  page.once('dialog', (dialog) => dialog.accept())
  await paper.row.getByTitle('移至回收站').click()
  await expect(paper.row).toHaveCount(0)
  await page.locator('[data-view=trash]').click()
  await paper.row.getByRole('button', { name: '恢复' }).click()
  await expect(paper.row).toHaveCount(0)
  await page.locator('[data-view=all]').click()
  await paper.row.locator('.reference-title').click()
  await expect(dialog.getByTitle('下载 PDF')).toHaveCount(2)
})

test('syncing an empty browser inbox leaves the library unchanged', async ({ page, title }) => {
  await page.goto('/#/library')
  await page.locator('[data-view=inbox]').click()
  await page.getByRole('button', { name: '同步扩展收藏' }).click()
  await expect(page.locator('.page-message')).toContainText('已同步 0 篇收藏')
  await expect(page.locator('[data-paper-id]').filter({ hasText: title })).toHaveCount(0)
})
