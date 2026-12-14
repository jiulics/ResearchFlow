import { test, expect, metric } from './fixtures.js'

const ask = '这两次实验的最后一轮相差多少？'
const answer = (page) => page.getByRole('region', { name: '最终轮对比' })
const action = (page, name) => page.getByRole('button', { name, exact: true })

async function compare(page, names) {
  await page.goto('/#/assistant')
  await page.locator('summary').filter({ hasText: '实验 ·' }).click()
  for (const name of names) await page.getByRole('checkbox', { name, exact: true }).check()
  await page.getByLabel('分析指标').selectOption(metric)
  await page.getByPlaceholder('检索论文中的方法', { exact: false }).fill(ask)
  await action(page, '本地检索').click()
  await expect(answer(page)).toBeVisible()
}

test('compare final epochs in selection order, revisit the raw row and delete the history', async ({
  page,
  pair,
  app,
}) => {
  await compare(page, ['Augment', 'Baseline'])
  const result = answer(page)
  await expect(result.locator('strong')).toHaveText('0.1166')
  const primary = result.getByRole('button').first()
  await expect(primary).toContainText('0.7264')
  await expect(primary).toContainText('记录 101')
  await primary.click()
  await expect(app.source).toBeVisible()
  await expect(page.locator('#source-line')).toHaveText('第 101 行')
  await expect(page.locator('#source-hash')).toContainText(pair.augment.hash)
  await page.keyboard.press('Escape')
  await page.goto('/#/assistant')
  await page.reload()
  const item = page.getByRole('button').filter({ hasText: ask }).first()
  await item.click()
  await expect(result.locator('strong')).toHaveText('0.1166')
  await page.getByText('展开计算过程和原始读数').click()
  await expect(page.getByText('0.7264 − 0.6098 = 0.1166', { exact: false })).toBeVisible()
  page.once('dialog', (dialog) => dialog.accept())
  await action(page, '删除分析记录').click()
  await expect(answer(page)).toBeHidden()
  await page.reload()
  await expect(page.getByLabel('选择项目')).toBeVisible()
  await expect(item).toHaveCount(0)
})

test('missing final value stays missing on a small screen', async ({ page, sparse }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await compare(page, ['Sparse', 'Augment'])
  const result = answer(page)
  await expect(result.locator('strong')).toHaveText('—')
  await expect(result).toContainText('最终轮读数缺失')
  await expect(result.getByRole('link').first()).toHaveAttribute(
    'href',
    new RegExp('run=' + sparse.id + '&.*epoch=100$'),
  )
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  page.once('dialog', (dialog) => dialog.accept())
  await action(page, '删除分析记录').click()
  await expect(result).toBeHidden()
})
