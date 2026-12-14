import { test, expect } from '@playwright/test'
import { createHash } from 'node:crypto'

const job = {
  id: 'job-virtual-100',
  name: '合成拟合',
  state: 'running',
  template: 'python',
  created_at: '2026-10-01T10:00:00Z',
  directory: '/work/ResearchFlow/jobs/job-virtual-100',
  argv: ['python3', 'fit.py'],
  files: {},
  results: [],
  events: [],
}
const hash = (data) => createHash('sha256').update(data).digest('hex')
const initial = 'epoch,loss,time\r\n1,0.5,3\r\n2,0.4,6\r\n'
const more = initial + '3,0.3,9\r\n'
const path = 'runs/detect/train/results.csv'

function sample(data, complete, offset, reset_reason = null, state = 'running') {
  const stamp = hash(data)
  const file_id = hash(reset_reason === 'rotated' ? 'second' : 'first')
  const receipt = {
    length: Buffer.byteLength(complete),
    sha256: hash(complete),
    file_id,
    signature: hash(stamp),
    observed_at: '2026-10-01T10:03:00Z',
  }
  return {
    status: 'ok',
    job: { ...job, state },
    stamp,
    file_id,
    reset_reason,
    receipt,
    cursor: Buffer.byteLength(data),
    size: Buffer.byteLength(data),
    block: Buffer.from(data).subarray(offset).toString('base64'),
  }
}

async function open(page, samples) {
  const calls = [],
    archives = []
  await page.clock.install()
  await page.route('**/api/servers**', async (route) => {
    const request = route.request()
    const url = new URL(request.url()).pathname
    if (url === '/api/servers')
      return route.fulfill({
        json: [{ id: 1, name: '回环', username: 'demo', host: '127.0.0.1', port: 22 }],
      })
    if (url.endsWith('/jobs')) return route.fulfill({ json: [job] })
    if (url.endsWith('/samples') || url.endsWith('/watches')) return route.fulfill({ json: [] })
    if (url.endsWith('/metrics')) {
      calls.push(request.postDataJSON())
      const next = samples.shift()
      if (!next) return route.fulfill({ status: 502, json: { detail: '合成断线' } })
      return route.fulfill({ json: next })
    }
    if (url.endsWith('/snapshot')) {
      const body = new Response(request.postDataBuffer(), { headers: request.headers() })
      const form = await body.formData()
      const data = Buffer.from(await form.get('file').arrayBuffer())
      archives.push({ data, config: JSON.parse(form.get('config')) })
      return route.fulfill({ status: 201, json: { id: 101, sha256: hash(data) } })
    }
    throw new Error('Unexpected action ' + url)
  })
  await page.goto('/#/servers')
  await page.getByRole('button', { name: '查看指标曲线' }).click()
  const modal = page.getByRole('dialog', { name: '远程训练曲线' })
  await expect(modal).toBeVisible()
  expect(calls).toHaveLength(0)
  await modal.getByLabel('指标 CSV 相对路径').fill(path)
  await modal.getByText('读取并跟踪').click()
  return { modal, calls, archives }
}

test('增量接收 CSV，断线后核对断点，锁定时仅归档完整记录', async ({ page }) => {
  const first = sample(initial + '3,0', initial, 0, 'initial')
  const next = sample(more + '4,0.', more, first.cursor)
  const { modal, calls, archives } = await open(page, [first, null, next])
  await expect(modal.locator('#live-count')).toHaveText('2')
  await expect(modal.locator('#live-pending')).toContainText('3 字节')
  await expect(modal.getByRole('img', { name: /loss 训练曲线/ })).toBeVisible()
  await modal.getByText('耗时', { exact: true }).click()
  await page.clock.fastForward(10001)
  await expect(modal.getByRole('alert')).toContainText('合成断线')
  await expect(modal.locator('#live-count')).toHaveText('2')
  await page.clock.fastForward(10001)
  await expect(modal.locator('#live-count')).toHaveText('3')
  await expect(modal.getByRole('img', { name: /loss 训练曲线，横轴 time/ })).toBeVisible()
  await expect(modal.locator('#live-pending')).toContainText('4 字节')
  const { cursor, stamp, file_id } = first
  expect(calls).toEqual([
    { path },
    { path, cursor, stamp, file_id },
    { path, cursor, stamp, file_id },
  ])
  await modal.getByText('锁定并导入').click()
  const locked = page.getByRole('dialog', { name: '导入已锁定的曲线' })
  await expect(locked).toContainText(hash(more))
  await locked.getByLabel('训练种子').fill('0')
  await locked.getByLabel('数据集').fill('合成数据')
  await locked.getByLabel('评估设置').fill('holdout')
  await page.clock.fastForward(30001)
  await locked.getByText('确认导入').click()
  await expect(modal.getByRole('link', { name: '打开实验 #101' })).toBeVisible()
  expect(archives).toEqual([
    {
      data: Buffer.from(more),
      config: { path, receipt: next.receipt, seed: 0, dataset: '合成数据', evaluation: 'holdout' },
    },
  ])
  await modal.getByLabel('关闭训练曲线').click()
  await page.getByText('参数与状态记录', { exact: false }).click()
  await expect(page.getByRole('link', { name: '实验 #101' })).toHaveAttribute(
    'href',
    /experiments\?run=101/,
  )
  await page.clock.fastForward(30001)
  expect(calls).toHaveLength(3)
})

test('移动端轮转清空旧记录，成功结束可识别未换行的最后一轮', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const last = 'epoch,准确率\n8,0.87'
  const { modal, calls } = await open(page, [
    sample(more, more, 0, 'initial'),
    sample(last, last, 0, 'rotated', 'succeeded'),
  ])
  await expect(modal.locator('#live-count')).toHaveText('3')
  await modal.getByLabel('立即刷新指标').click()
  await expect(modal.getByRole('status')).toContainText('文件已轮转')
  await expect(modal.locator('#live-count')).toHaveText('1')
  await expect(modal.locator('#live-epoch')).toHaveText('8')
  await expect(modal.getByLabel('实时指标')).toHaveValue('准确率')
  expect(await modal.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
  await page.clock.fastForward(60001)
  expect(calls).toHaveLength(2)
  await modal.getByLabel('指标 CSV 相对路径').fill('../results.csv')
  await expect(modal.locator('#live-chart')).toHaveCount(0)
  await modal.getByText('读取并跟踪').click()
  await expect(modal.getByRole('alert')).toContainText('相对路径')
  expect(calls).toHaveLength(2)
})
