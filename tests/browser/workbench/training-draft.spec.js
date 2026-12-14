import { once } from 'node:events'
import { createServer } from 'node:http'
import { expect, test as base } from '@playwright/test'

const action = (page, name) => page.getByRole('button', { name, exact: true })
const profile = { host: 'example.invalid', username: 'demo', name: 'Private workspace' }
const manual = 'data=private.yaml\nmodel=private.pt\nepochs=2'
const goal = '先做小批量试验，固定训练种子为 0。'

const test = base.extend({
  draft: async ({ page }, use) => {
    const api = page.request
    const original = await (await api.get('/api/model')).json()
    expect(original.key_saved).toBe(false)
    const data = {
      calls: [],
      submitted: 0,
      reply: {
        epochs: 20,
        batch_size: 8,
        learning_rate: 0.001,
        weight_decay: 0.1,
        seed: 0,
        image_size: 640,
      },
    }
    const server = createServer(async (req, res) => {
      const chunks = []
      for await (const chunk of req) chunks.push(chunk)
      const request = JSON.parse(Buffer.concat(chunks).toString())
      data.calls.push(request)
      const message = { content: JSON.stringify(data.reply) }
      res.writeHead(200, { 'content-type': 'application/json' })
      res.end(JSON.stringify({ choices: [{ message }] }))
    })
    server.listen(0, '127.0.0.1')
    await once(server, 'listening')
    const config = {
      url: 'http://127.0.0.1:' + server.address().port + '/v1',
      model: 'Synthetic draft model',
      glossary: 'private glossary',
    }
    const saved = await (await api.post('/api/servers', { data: profile })).json()
    try {
      expect((await api.put('/api/model', { data: config })).ok()).toBe(true)
      await page.route('**/api/servers/*/jobs', (route) => {
        if (route.request().method() === 'GET') return route.continue()
        data.submitted++
        return route.fulfill({ status: 409, json: { detail: 'Unexpected job' } })
      })
      await page.goto('/#/servers')
      await page.getByLabel('当前服务器').selectOption(String(saved.id))
      await page.getByText('提交新训练', { exact: true }).click()
      await page.getByLabel('任务名称').fill('Private job')
      await page.getByLabel('训练模板').selectOption('yolo')
      await page.getByLabel('程序名称或绝对路径').fill('/opt/private/yolo')
      await page.getByLabel('训练参数 · 每行一个参数').fill(manual)
      await page.getByText('AI 参数草稿', { exact: true }).click()
      await expect(page.getByText(config.model, { exact: true })).toBeVisible()
      await expect(page.getByText(config.url, { exact: true })).toBeVisible()
      await page.getByLabel('实验目标', { exact: true }).fill(goal)
      expect(data.calls).toEqual([])
      await use({ data, config })
    } finally {
      server.close()
      server.closeAllConnections()
      await api.put('/api/model', { data: original })
      await api.delete('/api/servers/' + saved.id)
      expect(data.submitted).toBe(0)
    }
  },
})

test('only the goal and template are sent and edited values still need human submission', async ({
  page,
  draft,
}) => {
  const args = page.getByLabel('训练参数 · 每行一个参数')
  const apply = action(page, '应用所选参数')
  await action(page, '拟一份参数').click()
  await expect(apply).toBeEnabled()
  const { calls } = draft.data
  expect(calls).toHaveLength(1)
  expect(calls[0].model).toBe(draft.config.model)
  const messages = calls[0].messages
  expect(messages).toHaveLength(2)
  expect(JSON.parse(messages[1].content)).toEqual({ goal, template: 'yolo' })
  expect(JSON.stringify(messages)).not.toMatch(/example\.invalid|private/i)
  await expect(args).toHaveValue(manual)
  await expect(page.getByLabel('草稿 · 训练轮数')).toBeDisabled()
  await page.getByLabel('草稿 · 批量大小').fill('16')
  const size = page.getByLabel('草稿 · 图像边长')
  await size.fill('641')
  await expect(apply).toBeDisabled()
  await size.fill('640')
  await page.getByRole('checkbox', { name: /权重衰减/ }).uncheck()
  await apply.click()
  await expect(args).toHaveValue(manual + '\nbatch=16\nlr0=0.001\nseed=0\nimgsz=640')
  const confirmation = page.waitForEvent('dialog')
  const click = action(page, '核对并提交').click()
  const dialog = await confirmation
  expect(dialog.message()).toContain('/opt/private/yolo')
  expect(dialog.message()).toContain('batch=16')
  await dialog.dismiss()
  await click
})

test('a changed destination needs a new click and a command in a draft is rejected', async ({
  page,
  draft,
}) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const { data, config } = draft
  const changed = { ...config, model: 'Replacement model' }
  await page.request.put('/api/model', { data: changed })
  const generate = action(page, '拟一份参数')
  await generate.click()
  await expect(page.getByRole('alert')).toContainText('模型或服务地址已更新')
  await expect(page.getByText(changed.model, { exact: true })).toBeVisible()
  expect(data.calls).toHaveLength(0)
  data.reply = { epochs: 5, executable: 'unwanted' }
  await generate.click()
  await expect(page.getByRole('alert')).toContainText('模型返回的参数格式')
  await expect(page.getByLabel('训练参数 · 每行一个参数')).toHaveValue(manual)
  await expect(action(page, '应用所选参数')).toHaveCount(0)
  await page.getByLabel('训练模板').selectOption('python')
  data.reply = { seed: 0, epochs: 4, learning_rate: 0.01 }
  await generate.click()
  await expect(action(page, '应用所选参数')).toBeEnabled()
  const workspace = page.locator('.remote-workspace')
  expect(await workspace.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
  await action(page, '应用所选参数').click()
  await expect(page.getByLabel('训练参数 · 每行一个参数')).toHaveValue(
    '--epochs\n4\n--lr\n0.01\n--seed\n0',
  )
})
