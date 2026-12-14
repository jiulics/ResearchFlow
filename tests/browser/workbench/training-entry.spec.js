import { test, expect } from '@playwright/test'

const source = { id: 'base', name: '合成基线', state: 'succeeded', files: {}, events: [], argv: [] }
const action = (page, name) => page.getByRole('button', { name, exact: true })

async function open(page) {
  const sent = []
  let failed = false
  await page.route('**/api/servers**', async (route) => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    const reply = (json) => route.fulfill({ json })
    if (path === '/api/servers')
      return reply([
        { id: 1, host: 'example.invalid', name: '合成主机', username: 'demo', port: 22 },
      ])
    if (path.endsWith('/samples')) return reply([])
    if (path.endsWith('/jobs')) {
      if (request.method() === 'GET') return reply([source])
      const form = await new Response(request.postDataBuffer(), {
        headers: request.headers(),
      }).formData()
      sent.push(JSON.parse(form.get('config')))
      return reply(source)
    }
    if (!path.endsWith('/preview')) throw new Error('Unexpected request ' + path)
    if (failed) return route.fulfill({ status: 422, json: { detail: '合成预览失败' } })
    const { files, base_id } = request.postDataJSON()
    const reuse = base_id && files['src/train.py'] ? ['src/train.py'] : []
    const upload = Object.keys(files)
      .sort()
      .filter((path) => !reuse.includes(path))
    return reply({ upload, reuse, added: upload, modified: [], removed: [], excluded: [] })
  })
  await page.goto('/#/servers', { waitUntil: 'domcontentloaded' })
  await page.getByText('提交新训练', { exact: true }).click()
  await page.getByLabel('任务名称').fill('入口复核')
  await action(page, '同步代码目录').click()
  return { sent, fail: (state) => (failed = state) }
}

async function directory(page, names) {
  await page.locator('[name=code-directory]').evaluate((input, paths) => {
    const data = new DataTransfer()
    for (const path of paths) {
      const file = new File(['# synthetic'], path.split('/').at(-1))
      Object.defineProperty(file, 'webkitRelativePath', { value: 'fixture/' + path })
      data.items.add(file)
    }
    input.files = data.files
    input.dispatchEvent(new Event('change'))
  }, names)
  await expect(page.getByText('正在计算文件哈希…')).toBeHidden()
}

test('changing the reference version keeps the chosen Python script by full path', async ({
  page,
}) => {
  const { sent } = await open(page)
  await directory(page, ['src/train.py', 'util.py', 'tools/train.py'])
  const entry = page.getByLabel('Python 入口')
  await entry.selectOption('src/train.py')
  await page.getByLabel('参照版本').selectOption(source.id)
  await expect(page.getByText('复用 src/train.py')).toBeVisible()
  await expect(entry).toHaveValue('src/train.py')
  const submit = action(page, '核对并提交')
  let message
  page.once('dialog', async (dialog) => {
    message = dialog.message()
    await dialog.accept()
  })
  await submit.click()
  await expect.poll(() => sent.length).toBe(1)
  expect(message).toContain('"src/train.py"')
  expect(sent[0].entry).toBe('src/train.py')
  await directory(page, ['tools/train.py'])
  await expect(entry).toHaveValue('')
  await expect(submit).toBeDisabled()
  await page.getByLabel('参照版本').selectOption('')
  await expect(entry).toHaveValue('')
  await expect(submit).toBeDisabled()
  await entry.selectOption('tools/train.py')
  await expect(submit).toBeEnabled()
})

test('a failed or empty directory preview blocks YOLO until the user explicitly fixes it', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const { sent, fail } = await open(page)
  await page.getByLabel('训练模板').selectOption('yolo')
  const submit = action(page, '核对并提交')
  await directory(page, ['settings.yaml'])
  await expect(submit).toBeEnabled()
  fail(true)
  await page.getByLabel('参照版本').selectOption(source.id)
  await expect(page.getByText('合成预览失败')).toBeVisible()
  await expect(submit).toBeDisabled()
  fail(false)
  await action(page, '重新预览').click()
  await expect(submit).toBeEnabled()
  await directory(page, ['data/skip.yaml'])
  await expect(submit).toBeDisabled()
  await action(page, '选择文件').click()
  await expect(submit).toBeEnabled()
  expect(sent).toEqual([])
})
