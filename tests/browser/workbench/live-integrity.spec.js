import { createHash } from 'node:crypto'
import { expect, test } from '@playwright/test'

async function replace(page, text, name = 'results.csv') {
  await page.evaluate(
    async ({ text, name }) => {
      const dir = await navigator.storage.getDirectory()
      const file = await dir.getFileHandle(name, { create: true })
      const stream = await file.createWritable()
      await stream.write(text)
      await stream.close()
    },
    { name, text },
  )
}

test('暂停后归档保留中段改写和同次新增轮次，不拼接旧文件', async ({ page, request }) => {
  await page.addInitScript(() => {
    const files = ['warmup.csv', 'results.csv']
    window.showOpenFilePicker = async () => {
      const dir = await navigator.storage.getDirectory()
      return [await dir.getFileHandle(files.shift())]
    }
  })
  await page.goto('/#/experiments')
  const live = (id) => page.locator('#live-' + id)
  await page.locator('#open-live').click()
  await replace(page, 'epoch,x\n0,1\n', 'warmup.csv')
  await live('choose').click()
  await expect(live('value')).toHaveText('1.0000')
  await replace(page, 'epoch,x\n0,2\n', 'warmup.csv')
  await page.getByLabel('立即刷新日志').click()
  await expect(live('value')).toHaveText('2.0000')

  const first =
    'epoch,score,loss\n' + Array.from({ length: 700 }, (_, i) => i + ',1,0.10\n').join('')
  await replace(page, first)
  await live('choose').click()
  await expect(live('epoch')).toHaveText('699')
  await live('metric').selectOption('loss')
  await expect(live('value')).toHaveText('0.1000')
  const updated = first.replace('\n350,1,0.10\n', '\n350,1,0.95\n') + '700,1,0.50\n'
  await replace(page, updated + '701,1,0.')
  await expect(live('epoch')).toHaveText('700', { timeout: 7000 })
  await expect(live('metric')).toHaveValue('loss')
  await expect(live('value')).toHaveText('0.5000')
  await expect(live('pending')).toBeVisible()
  await live('pause').click()
  await expect(live('status')).toHaveText('已暂停')
  await replace(page, 'epoch,loss\n0,0.30\n')
  await live('import').click()
  await page.locator('[name=snapshot-name]').fill('Paused snapshot')
  const posted = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url().endsWith('/api/runs'),
  )
  await page.getByRole('button', { name: '确认导入' }).click()
  const run = await (await posted).json()
  try {
    expect(run.filename).toBe('results.csv')
    expect(run.row_count).toBe(701)
    const original = await request.get('/api/runs/' + run.id + '/original')
    const bytes = await original.body()
    expect(bytes.toString().split('\n')[351]).toBe('350,1,0.95')
    expect(bytes).toEqual(Buffer.from(updated))
    expect(run.sha256).toBe(createHash('sha256').update(updated).digest('hex'))
  } finally {
    if (run.id) await request.delete('/api/runs/' + run.id)
  }
})

test('暂停取消导入前的在途复核，迟到的读取不能打开旧快照', async ({ page }) => {
  await page.addInitScript(() => {
    const log = (value) =>
      new File(['epoch,loss\n0,' + value + '\n'], 'run.csv', { lastModified: 1 })
    let current = log('0.10')
    const reader = {
      getFile() {
        if (!window.delayRefresh) return Promise.resolve(current)
        return new Promise((resolve) => {
          window.finishRefresh = () => {
            window.delayRefresh = false
            current = log('0.95')
            resolve(current)
          }
        })
      },
    }
    window.showOpenFilePicker = async () => [reader]
  })
  await page.goto('/#/experiments')
  await page.locator('#open-live').click()
  await page.locator('#live-choose').click()
  await expect(page.locator('#live-value')).toHaveText('0.1000')
  const save = page.locator('#live-import')
  await save.evaluate((button) => {
    button.addEventListener('click', () => (window.delayRefresh = true), {
      capture: true,
      once: true,
    })
  })
  await save.click()
  await expect(save).toBeDisabled()
  await page.locator('#live-pause').click()
  await page.evaluate(async () => {
    window.finishRefresh()
    await new Promise(requestAnimationFrame)
  })
  await expect(page.locator('[name=snapshot-name]')).toHaveCount(0)
  await expect(page.locator('#live-value')).toHaveText('0.1000')
  await page.locator('#live-pause').click()
  await expect(page.locator('#live-value')).toHaveText('0.9500')
  await save.click()
  await expect(page.locator('[name=snapshot-name]')).toBeVisible()
})
