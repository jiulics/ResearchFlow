import { test, expect } from '@playwright/test'

const button = (scope, name) => scope.getByRole('button', { name, exact: true })
const profile = { id: 9, host: 'example.invalid', username: 'demo', port: 22, name: '模拟服务器' }
const job = {
  id: 'a0102030'.repeat(4),
  name: '合成训练',
  template: 'python',
  state: 'submitted',
  created_at: '2026-01-01T00:00:00Z',
  directory: '/work/ResearchFlow/jobs/synthetic',
  argv: ['python3', '-u', 'train.py', '--device', '0'],
  files: { 'train.py': 'a'.repeat(64), 'config.yaml': 'b'.repeat(64) },
  events: [],
}
const previous = {
  ...job,
  id: 'b4030201'.repeat(4),
  state: 'failed',
  context: { environment: { system: 'Linux', python: '3.10' } },
}

async function mock(page, jobs = []) {
  const sent = []
  await page.route('**/api/servers**', async (route) => {
    const req = route.request()
    const path = new URL(req.url()).pathname
    const reply = (json) => route.fulfill({ json })
    if (path === '/api/servers') return reply([profile])
    if (path.endsWith('/samples')) return reply([])
    if (path.endsWith('/preview')) {
      expect(req.postDataJSON().base_id).toBe(previous.id)
      return reply({
        upload: [],
        reuse: ['train.py'],
        added: [],
        modified: [],
        excluded: [],
        removed: [],
      })
    }
    if (path.endsWith('/jobs')) {
      if (req.method() === 'GET') return reply(jobs)
      const form = await new Response(req.postDataBuffer(), { headers: req.headers() }).formData()
      expect(form.get('confirmed')).toBe('submit')
      sent.push(JSON.parse(form.get('config')))
      return reply(job)
    }
    if (path.endsWith('/refresh')) {
      jobs[0].context.launch.unit_executable = '/opt/synthetic/bin/python3'
      jobs[0].state = 'failed'
      return reply(jobs[0])
    }
    if (path.endsWith('/retry')) {
      sent.push(req.postDataJSON())
      return reply(job)
    }
    throw new Error('Unexpected operation ' + path)
  })
  await page.goto('/#/servers')
  await expect(page.getByLabel('当前服务器')).toHaveValue('9')
  return sent
}

async function decide(action, accept = true) {
  const asking = action.page().waitForEvent('dialog')
  const pending = action.click()
  const dialog = await asking
  const message = dialog.message()
  if (accept) await dialog.accept()
  else await dialog.dismiss()
  await pending
  await expect(action).toBeEnabled()
  return message
}

async function mobile(page) {
  const workspace = page.locator('.remote-workspace')
  expect(await workspace.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
}

test('CUDA 顺序、非法编号与现有 YOLO 参数在确认时可核对', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const sent = await mock(page)
  await page.getByText('提交新训练', { exact: true }).click()
  await page.getByLabel('任务名称').fill('合成训练')
  await page.getByLabel('训练模板').selectOption('yolo')
  await page.getByLabel('训练参数 · 每行一个参数').fill('epochs=2\ndevice=0')
  const submit = button(page, '核对并提交')
  await page.getByLabel('CUDA 可见设备').selectOption('ordered')
  const ids = page.getByLabel('设备编号（用逗号分隔）')
  const all = Array.from({ length: 128 }, (_, i) => i)
  const invalid = ['', '1,1', '00,0', '1,,2', '-1', '+3', '2.0', '3e2', '0x2', '2147483648']
  for (const bad of [...invalid, [...all, 128].join(',')]) {
    await ids.fill(bad)
    await expect(submit).toBeDisabled()
    await expect(ids).toHaveAttribute('aria-invalid', 'true')
  }
  await ids.fill(all.join(','))
  await expect(submit).toBeEnabled()
  await expect(page.getByRole('list', { name: '预期逻辑卡序' }).getByRole('listitem')).toHaveCount(
    128,
  )
  await mobile(page)
  await ids.fill('2， 0')
  await expect(page.getByText('cuda:0 → 编号 2')).toBeVisible()
  await expect(page.getByText('cuda:1 → 编号 0')).toBeVisible()
  await expect(page.getByText(/训练参数中包含 device/)).toBeVisible()
  expect(await decide(submit, false)).toContain('CUDA_VISIBLE_DEVICES=2,0')
  expect(sent).toEqual([])
  expect(await decide(submit)).toContain('cuda:1 → 编号 0')
  await expect.poll(() => sent.length).toBe(1)
  expect(sent[0]).toMatchObject({
    arguments: ['epochs=2', 'device=0'],
    cuda_visible_devices: [2, 0],
  })
})

test('Python 提交区分继承、指定和隐藏，切换不会沿用失效输入', async ({ page }) => {
  const sent = await mock(page)
  await page.getByText('提交新训练', { exact: true }).click()
  await page.getByLabel('任务名称').fill('CPU 训练')
  await page
    .getByLabel('代码和配置文件')
    .setInputFiles({ name: 'train.py', mimeType: 'text/plain', buffer: Buffer.from('print(1)') })
  const mode = page.getByLabel('CUDA 可见设备')
  const submit = button(page, '核对并提交')
  expect(await decide(submit)).toContain('沿用远端用户服务设置')
  await mode.selectOption('ordered')
  await page.getByPlaceholder('例如 2,0').fill('2147483647,0')
  await decide(submit)
  await page.getByPlaceholder('例如 2,0').fill('1,1')
  await mode.selectOption('hidden')
  expect(await decide(submit)).toContain('隐藏全部 CUDA 设备')
  await mode.selectOption('inherit')
  await decide(submit)
  await expect
    .poll(() => sent.map((item) => item.cuda_visible_devices))
    .toEqual([null, [2147483647, 0], [], null])
})

test('任务来源保留旧 SSH 记录，核验程序路径后可复核重试设置', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const context = {
    launch: { requested: 'python3', unit_executable: null, cuda_visible_devices: [2, 0] },
    environment: { system: 'Linux', kernel: '6.1', machine: 'x86_64' },
    code_source: { base_job_id: previous.id, reused_paths: ['train.py'] },
  }
  const sent = await mock(page, [{ ...job, context }, previous])
  const row = page.locator('#job-' + job.id)
  await row.getByText(/参数与状态记录/).click()
  const info = row.getByRole('region', { name: '启动记录' })
  await expect(info).toContainText('python3')
  await expect(info).toContainText('尚无匹配记录')
  await expect(info).toContainText('cuda:0 → 编号 2')
  await expect(row).toContainText('复用 · train.py')
  await expect(row).toContainText('本机上传 · config.yaml')
  await button(row, '刷新状态').click()
  await expect(info).toContainText('/opt/synthetic/bin/python3')
  await mobile(page)
  const retry = button(row, '重试')
  expect(await decide(retry, false)).toContain('CUDA_VISIBLE_DEVICES=2,0')
  expect(sent).toEqual([])
  expect(await decide(retry)).toContain('"--device","0"')
  await expect.poll(() => sent).toEqual([{ confirmed: true }])
  await row.getByRole('link', { name: '任务 ' + previous.id }).click()
  const legacy = page.locator('#job-' + previous.id)
  await expect(legacy).toHaveAttribute('aria-current', 'true')
  await legacy.getByText(/参数与状态记录/).click()
  await expect(legacy).toContainText('旧任务未记录')
  await expect(legacy).toContainText('提交时的 SSH 环境')
  await expect(legacy).toContainText('system=Linux · python=3.10')
  await expect(legacy).not.toContainText('CUDA_VISIBLE_DEVICES')
  await mobile(page)
})

test('复用目录时先核对来源任务和文件数量', async ({ page }) => {
  const sent = await mock(page, [previous])
  await page.getByText('提交新训练', { exact: true }).click()
  await page.getByLabel('任务名称').fill('目录复用')
  await button(page, '同步代码目录').click()
  await page.getByLabel('参照版本').selectOption(previous.id)
  await page.locator('[name=code-directory]').evaluate((input) => {
    const data = new DataTransfer()
    const file = new File(['print(1)'], 'train.py')
    Object.defineProperty(file, 'webkitRelativePath', { value: 'fixture/train.py' })
    data.items.add(file)
    input.files = data.files
    input.dispatchEvent(new Event('change'))
  })
  await expect(page.getByText('复用 train.py')).toBeVisible()
  const message = await decide(button(page, '核对并提交'), false)
  expect(message).toContain('从任务 ' + previous.id + ' 复用 1 个文件')
  expect(sent).toEqual([])
})
