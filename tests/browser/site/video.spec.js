import { expect, test } from '@playwright/test'

test('offer a Windows release and load the film only on request', async ({ page }) => {
  const media = []
  page.on('request', (request) => {
    if (new URL(request.url()).pathname.endsWith('.mp4')) media.push(request.url())
  })
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/')
  await page.getByRole('link', { name: '下载桌面版' }).click()
  await expect(page).toHaveURL(/#start$/)
  await expect(page.locator('.release-links .primary')).toHaveAttribute(
    'href',
    'https://github.com/jiulics/ResearchFlow/releases/tag/v0.4.0',
  )
  expect(media).toEqual([])
  await page.getByRole('link', { name: '中文讲解 · 79 秒' }).click()
  const dialog = page.getByRole('dialog', { name: '产品演示' })
  await expect(dialog).toBeVisible()
  const player = dialog.locator('video')
  await expect(player).toHaveAttribute('src', /assets\/demo\.mp4\?audio=2$/)
  await expect(player).toHaveJSProperty('muted', false)
  await expect(player).toHaveJSProperty('defaultMuted', false)
  await expect(dialog.getByRole('link')).toHaveAttribute('download', 'ResearchFlow-demo.mp4')
  await page.keyboard.press('Escape')
  await expect(dialog).toBeHidden()
  await expect(page.locator('video')).toHaveJSProperty('paused', true)
  await expect(page).toHaveURL(/#start$/)
})

test('share the film in English with a working subtitle track', async ({ page }) => {
  await page.goto('/?lang=en#demo')
  const dialog = page.getByRole('dialog', { name: 'Product demo' })
  await expect(dialog).toBeVisible()
  const video = dialog.locator('video')
  await expect.poll(() => video.evaluate((el) => el.textTracks[0].mode)).toBe('showing')
  await expect.poll(() => video.evaluate((el) => el.textTracks[0].cues?.length)).toBe(12)
  await dialog.getByRole('button', { name: 'Close video' }).click()
  await expect(page).toHaveURL(/\?lang=en$/)
  await expect(dialog).toBeHidden()
})

test('a browser that blocks autoplay presents an unmuted play action', async ({ page }) => {
  await page.addInitScript(() => {
    window.playAttempts = []
    HTMLMediaElement.prototype.play = async function () {
      window.playAttempts.push(this.muted)
      if (window.playAttempts.length === 1)
        throw new DOMException('Gesture required', 'NotAllowedError')
    }
  })
  await page.goto('/#demo')
  const start = page.getByRole('button', { name: '点击播放中文讲解' })
  await expect(start).toBeVisible()
  await start.click()
  await expect(start).toBeHidden()
  expect(await page.evaluate(() => window.playAttempts)).toEqual([false, false])
})

test('the public download includes an AAC sound track and a video track', async ({ request }) => {
  const response = await request.get('/assets/demo.mp4?audio=2')
  expect(response.ok()).toBe(true)
  const bytes = await response.body()
  const metadata = bytes.subarray(0, bytes.indexOf('mdat'))
  expect(metadata.includes('soun')).toBe(true)
  expect(metadata.includes('mp4a')).toBe(true)
  expect(metadata.includes('vide')).toBe(true)
})
