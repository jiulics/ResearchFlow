import { createHash } from 'node:crypto'
import { mkdir, writeFile, utimes } from 'node:fs/promises'
import { join } from 'node:path'
import { expect, test } from '@playwright/test'

const head = 'epoch,time,loss\n'
const a = 'private-a/results.csv'
const b = 'private-b/results.csv'

async function write(page, path, text, replace = false) {
  await page.evaluate(
    async ({ path, text, replace }) => {
      const store = await navigator.storage.getDirectory()
      let folder = await store.getDirectoryHandle('private-runs', { create: true })
      const parts = path.split('/')
      const name = parts.pop()
      for (const part of parts) folder = await folder.getDirectoryHandle(part, { create: true })
      if (replace) await folder.removeEntry(name)
      const handle = await folder.getFileHandle(name, { create: true })
      const target = await handle.createWritable()
      await target.write(text)
      await target.close()
    },
    { path, text, replace },
  )
}

async function open(page) {
  await page.goto('/#/experiments')
  await page.locator('#open-live').click()
}

test('训练目录只跟踪选中的日志，切换同名实验并按原始完整字节归档', async ({ page, request }) => {
  const posts = []
  const errors = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('request', (req) => {
    if (req.method() === 'POST' && req.url().endsWith('/api/runs')) posts.push(req)
  })
  await page.addInitScript(() => {
    // Chromium may omit multipart bytes from Playwright request events.
    const send = window.fetch
    window.fetch = (url, options) => {
      if (String(url).endsWith('/api/runs') && options?.body instanceof FormData) {
        window.snapshotFields = Object.fromEntries(
          Array.from(options.body, ([key, value]) => [
            key,
            value instanceof File ? { name: value.name, path: value.webkitRelativePath } : value,
          ]),
        )
      }
      return send.call(window, url, options)
    }
    window.showDirectoryPicker = async ({ mode }) => {
      if (mode !== 'read') throw new Error('Expected read-only directory access')
      const store = await navigator.storage.getDirectory()
      return store.getDirectoryHandle('private-runs')
    }
  })
  await open(page)
  await write(page, a, head + '1,1,0.7\n2,2,')
  await write(page, b, head + '0,0,0.25\n')
  await write(page, 'ignored.txt', 'ignored')
  await write(page, 'weights/results.csv', 'not a log')
  await write(page, 'dataset/metrics.csv', 'not a log')
  await write(page, '.cache/results.csv', 'not a log')
  await page.locator('#live-directory').click()
  const summary = page.locator('.log-directory summary')
  const list = page.locator('.directory-items button')
  await expect(summary).toContainText('2 份候选日志')
  await expect(page.locator('#live-status')).toHaveText('等待选择')
  await expect(page.locator('#live-chart')).toHaveCount(0)
  const search = page.getByLabel('搜索实验目录或日志')
  await search.fill('Private-A')
  await expect(list).toHaveCount(1)
  await search.clear()
  await list.filter({ hasText: a }).click()
  await expect(page.locator('#live-pending')).toBeVisible()
  await expect(page.locator('#live-value')).toHaveText('0.7000')
  await write(page, b, head + '0,0,0.4\n7,5,0.3\n')
  await write(page, 'extra/metrics.csv', head + '1,1,0.1\n')
  await write(page, a, head + '1,1,0.7\n2,2,0.5\n')
  await expect(page.locator('#live-progress')).toContainText('新增 1 轮', { timeout: 7000 })
  await expect(page.locator('#live-epoch')).toHaveText('2')
  await summary.click()
  await expect(summary).toContainText('2 份候选日志')
  await page.getByRole('button', { name: '重新扫描' }).click()
  await expect(summary).toContainText('3 份候选日志')
  await expect(list.filter({ hasText: 'extra/' })).toContainText('新发现')
  await expect(list.filter({ hasText: b })).toContainText('已变化')
  await list.filter({ hasText: b }).click()
  await expect(page.locator('.live-file-info strong')).toHaveText(b)
  await expect(page.locator('#live-epoch')).toHaveText('7')
  await expect(page.locator('#live-value')).toHaveText('0.3000')
  await expect(page.locator('#live-count')).toHaveText('2')
  const final = head + '0,0,0\n'
  await write(page, b, final + '1,3,', true)
  await page.getByLabel('立即刷新日志').click()
  await expect(page.locator('#live-progress')).toContainText('截断')
  await expect(page.locator('#live-value')).toHaveText('0.0000')
  expect(posts).toHaveLength(0)
  await page.locator('#live-import').click()
  await expect(page.locator('.snapshot-info')).toContainText(b)
  await expect(page.locator('[name=snapshot-name]')).not.toHaveValue(/private-/)
  const posted = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url().endsWith('/api/runs'),
  )
  await page.locator('.editor-dialog [type=submit]').click()
  const run = await (await posted).json()
  try {
    expect(run).toMatchObject({
      filename: 'results.csv',
      row_count: 1,
      sha256: createHash('sha256').update(final).digest('hex'),
    })
    expect(posts).toHaveLength(1)
    const fields = await page.evaluate(() => window.snapshotFields)
    expect(fields).toEqual({ file: { name: 'results.csv', path: '' }, name: run.name })
    expect(run.name).not.toContain('private-')
    expect(errors).toEqual([])
  } finally {
    if (run.id) await request.delete('/api/runs/' + run.id)
  }
})

test('文件夹选择兼容手动刷新、近期修改筛选与窄屏', async ({ page }, info) => {
  await page.addInitScript(() => {
    Object.defineProperty(window, 'showDirectoryPicker', { value: undefined })
    Object.defineProperty(window, 'showOpenFilePicker', { value: undefined })
  })
  const root = info.outputPath('synthetic-training')
  for (const name of ['first', 'second', 'weights']) {
    await mkdir(join(root, name), { recursive: true })
    await writeFile(join(root, name, 'metrics.csv'), head + '0,0,0.2\n')
  }
  await utimes(join(root, 'first', 'metrics.csv'), new Date(0), new Date(0))
  await page.setViewportSize({ width: 390, height: 844 })
  await open(page)
  async function folder(button) {
    const dialog = page.waitForEvent('filechooser')
    await button.click()
    await (await dialog).setFiles(root)
  }
  await folder(page.locator('#live-directory'))
  const list = page.locator('.directory-items button')
  await expect(list).toHaveCount(2)
  await expect(list.first()).toContainText('second/metrics.csv')
  await page.getByLabel('近 5 分钟修改').check()
  await expect(list).toHaveCount(1)
  const monitor = page.locator('.live-monitor')
  expect(await monitor.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
  await list.first().click()
  await expect(page.locator('#live-status')).toHaveText('手动刷新')
  await expect(page.locator('#live-value')).toHaveText('0.2000')
  await writeFile(join(root, 'second', 'metrics.csv'), head + '1,2,0.15\n')
  await page.locator('.log-directory summary').click()
  await folder(page.getByRole('button', { name: '重新选择文件夹' }))
  await expect(page.locator('#live-chart')).toHaveCount(0)
  await list.filter({ hasText: 'second/metrics.csv' }).click()
  await expect(page.locator('#live-value')).toHaveText('0.1500')
  await expect(page.locator('#live-pause')).toHaveCount(0)
  await page.keyboard.press('Escape')
  await expect(monitor).toHaveCount(0)
})
