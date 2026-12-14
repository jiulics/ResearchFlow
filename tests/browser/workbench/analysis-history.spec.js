import { expect, test } from '@playwright/test'

test('search beyond 100 analyses, follow an old link, and remove it from the filtered list', async ({
  page,
  request,
}, info) => {
  test.setTimeout(95_000)
  const created = []
  try {
    for (let i = 0; i < 102; i++) {
      const body = {
        question: '历史问答样本 ' + String(i).padStart(3, '0'),
        training_log:
          i === 0 ? 'Only first Ｓｅｅｄ_４２％' : 'Review ' + i + ' ' + 'x'.repeat(1750),
      }
      const response = await request.post('/api/assistant', { data: body })
      expect(response.ok()).toBeTruthy()
      created.push((await response.json()).id)
    }
    const hits = []
    page.on('request', (r) => {
      const { pathname } = new URL(r.url())
      if (pathname.startsWith('/api/assistant')) hits.push(pathname)
    })
    const catalog = page.getByRole('region', { name: '分析记录' })
    const search = catalog.getByLabel('搜索分析记录')
    await page.goto('/#/assistant?analysis=' + created[0])
    await expect(page.getByRole('heading', { name: '历史问答样本 000' })).toBeVisible()
    await expect(page.locator('.rf-preview')).toContainText('Only first')
    expect(hits).toContain('/api/assistant/' + created[0])
    expect(hits).not.toContain('/api/assistant')
    await search.fill('历史问答样本')
    const nav = catalog.getByRole('navigation', { name: '分析记录分页' })
    await expect(nav).toContainText('第 1 / 6 页')
    await nav.getByRole('button', { name: '下一页' }).click()
    await expect(nav).toContainText('第 2 / 6 页')
    await catalog.getByRole('button', { name: /历史问答样本 081/ }).click()
    await expect(page.getByRole('heading', { name: '历史问答样本 081' })).toBeVisible()
    await search.fill('seed_42%')
    await catalog.getByRole('button', { name: /历史问答样本 000/ }).click()
    await expect(page.locator('.rf-preview')).toContainText('Only first')
    await page.screenshot({ path: info.outputPath('search.png') })
    page.once('dialog', (dialog) => dialog.accept())
    await page.getByRole('button', { name: '删除分析记录' }).click()
    await expect(catalog).toContainText('没有匹配的提问或回答')
    created.shift()
  } finally {
    for (const id of created) await request.delete('/api/assistant/' + id)
  }
})
