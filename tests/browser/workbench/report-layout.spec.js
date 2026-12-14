import { test, expect } from '@playwright/test'

test('preview keeps code and TeX separate and renders an editable comparison table', async ({
  page,
}) => {
  const requests = []
  page.on('request', (request) => {
    if (request.url().includes('/api/figures/147625')) requests.push(request.url())
  })
  await page.goto('/#/reports', { waitUntil: 'domcontentloaded' })
  const editor = page.getByLabel('Markdown 正文')
  await editor.fill(
    [
      '## 验证结果',
      '',
      '测试公式 $x_i + y_j$ 和行内代码 `$a_1$`。',
      '',
      '| Run | mAP |',
      '| :--- | ---: |',
      '| A | **0.7030** |',
      '',
      '```text',
      '$x + y$',
      '![Example](rf-image:147625)',
      '```',
    ].join('\n'),
  )
  await page.getByRole('button', { name: '预览', exact: true }).click()
  const view = page.locator('.rf-preview')
  await expect(view.getByRole('heading')).toHaveText('验证结果')
  await expect(view.locator('.katex')).toHaveCount(1)
  await expect(view.locator('.katex annotation')).toHaveText('x_i + y_j')
  await expect(view.locator('p code')).toHaveText('$a_1$')
  await expect(view.locator('pre code')).toContainText('![Example](rf-image:147625)')
  await expect(view.locator('pre code')).toContainText('$x + y$')
  await expect(view.locator('table td strong')).toHaveText('0.7030')
  await expect(view.locator('figure')).toHaveCount(0)
  expect(requests).toEqual([])
})
