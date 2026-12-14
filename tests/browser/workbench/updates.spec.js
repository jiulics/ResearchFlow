import { test, expect } from '@playwright/test'
import { createHash } from 'node:crypto'

const local = { current: '0.9.0', release_url: 'https://github.com/jiulics/ResearchFlow/releases' }
const empty = { ...local, latest: null, available: false }
const installer = Buffer.from('Synthetic checksum fixture, no executable code.')
const preview = {
  ...local,
  latest: '0.10.0',
  prerelease: true,
  available: true,
  release_url: local.release_url + '/tag/v0.10.0',
  installer: 'ResearchFlow_0.10.0_x64-setup.exe',
  sha256: createHash('sha256').update(installer).digest('hex'),
}

async function openUpdates(page, handle) {
  const checks = []
  await page.route('**/api/updates', (route) => route.fulfill({ json: local }))
  await page.route('**/api/updates/check', async (route) => {
    expect(route.request().method()).toBe('POST')
    checks.push(route.request().postDataJSON())
    await route.fulfill(await handle(checks.at(-1)))
  })
  await page.goto('/#/settings', { waitUntil: 'domcontentloaded' })
  const panel = page.locator('.update-settings')
  await expect(panel).toContainText('当前版本 v0.9.0')
  const toggle = panel.getByRole('checkbox', { name: '包含预览版' })
  await expect(toggle).not.toBeChecked()
  return {
    panel,
    checks,
    toggle,
    check: panel.getByRole('button', { name: '检查更新' }),
    url: panel.getByLabel('发布页网址', { exact: true }),
    hash: panel.getByLabel('SHA-256', { exact: true }),
  }
}

test('preview is opt-in and manual, with copy and local installer verification', async ({
  page,
}, info) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'clipboard', {
      value: {
        writeText: async (text) => {
          window.copied = text
        },
      },
    })
  })
  const { panel, checks, toggle, check, url, hash } = await openUpdates(page, (options) => ({
    json: options.include_prereleases ? preview : empty,
  }))
  expect(checks).toEqual([])
  await check.click()
  await expect(panel).toContainText('尚未找到公开正式版')
  await expect(panel).toContainText('可勾选「包含预览版」')
  await toggle.check()
  await expect(panel).not.toContainText('尚未找到公开正式版')
  expect(checks).toEqual([{}])
  await check.click()
  await expect(panel).toContainText('发现新版本 v0.10.0')
  await expect(panel).toContainText(preview.installer)
  await expect(url).toHaveValue(preview.release_url)
  await expect(hash).toHaveValue(preview.sha256)
  await panel.getByRole('button', { name: '复制发布页网址' }).click()
  await expect.poll(() => page.evaluate(() => window.copied)).toBe(preview.release_url)
  await panel.getByRole('button', { name: '复制 SHA-256' }).click()
  await expect.poll(() => page.evaluate(() => window.copied)).toBe(preview.sha256)
  await expect(panel.getByText('已复制', { exact: true })).toHaveCount(1)
  const file = panel.getByLabel('选择安装包在本机校验')
  const fixture = {
    name: preview.installer,
    mimeType: 'application/octet-stream',
    buffer: installer,
  }
  await file.setInputFiles(fixture)
  await expect(panel).toContainText('SHA-256 一致')
  await panel.screenshot({ path: info.outputPath('update-desktop.png') })
  await file.setInputFiles({ ...fixture, buffer: Buffer.from('different') })
  await expect(panel).toContainText('SHA-256 不一致')
  await toggle.uncheck()
  await expect(url).toHaveValue(local.release_url)
  await expect(file).toHaveCount(0)
  await expect(hash).toHaveCount(0)
  expect(checks).toEqual([{}, { include_prereleases: true }])
  await expect(panel.locator('a')).toHaveCount(0)
})

test('switching back ignores a late preview response', async ({ page }) => {
  let finish
  const gate = new Promise((resolve) => {
    finish = resolve
  })
  const { panel, checks, toggle, check, url } = await openUpdates(page, async (options) => {
    if (options.include_prereleases) await gate
    return { json: options.include_prereleases ? preview : empty }
  })
  await toggle.check()
  await check.click()
  await expect.poll(() => checks.length).toBe(1)
  await toggle.uncheck()
  await check.click()
  await expect(panel).toContainText('尚未找到公开正式版')
  const late = page.waitForResponse('**/api/updates/check')
  finish()
  await (await late).finished()
  await page.evaluate(
    () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))),
  )
  await expect(panel).toContainText('尚未找到公开正式版')
  await expect(url).toHaveValue(local.release_url)
  expect(checks).toEqual([{ include_prereleases: true }, {}])
})

test('missing assets and errors clear stale installer details', async ({ page }) => {
  const replies = [
    { json: { ...preview, missing_installer: '0.12.0' } },
    { json: { ...preview, sha256: null, prerelease: false } },
    { json: { ...preview, installer: null, sha256: null, available: false } },
    { status: 502, json: { detail: '无法获取 GitHub 发布信息，请稍后重试。' } },
  ]
  const { panel, toggle, check, url, hash } = await openUpdates(page, () => replies.shift())
  await toggle.check()
  await check.click()
  await expect(panel).toContainText('v0.12.0 暂无 Windows x64 安装包')
  await expect(hash).toHaveValue(preview.sha256)
  await check.click()
  await expect(panel).toContainText('未获取到安装包的 SHA-256')
  await expect(panel.getByText('正式版', { exact: true })).toBeVisible()
  await expect(hash).toHaveCount(0)
  await check.click()
  await expect(panel).toContainText('v0.10.0 暂无 Windows x64 安装包')
  await expect(panel).not.toContainText(preview.installer)
  await check.click()
  await expect(panel).toContainText('无法获取 GitHub 发布信息')
  await expect(url).toHaveValue(local.release_url)
  await expect(panel).not.toContainText('0.10.0')
  await expect(check).toBeEnabled()
})

test('mobile copy fallback selects the whole digest', async ({ page }, info) => {
  await page.setViewportSize({ width: 360, height: 800 })
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'clipboard', {
      value: {
        writeText: async () => {
          throw new Error('Denied')
        },
      },
    })
  })
  const { panel, toggle, check, hash } = await openUpdates(page, () => ({ json: preview }))
  await toggle.check()
  await check.click()
  await panel.getByRole('button', { name: '复制 SHA-256' }).click()
  await expect(panel).toContainText('请按 Ctrl+C 复制')
  await expect(hash).toBeFocused()
  expect(await hash.evaluate((field) => [field.selectionStart, field.selectionEnd])).toEqual([
    0, 64,
  ])
  expect(
    await panel.evaluate(
      (el) => el.scrollWidth <= el.clientWidth && el.getBoundingClientRect().right <= innerWidth,
    ),
  ).toBe(true)
  await panel.screenshot({ path: info.outputPath('update-mobile.png') })
})

test('older previews are identified without suggesting an update', async ({ page }) => {
  const { panel, toggle, check } = await openUpdates(page, () => ({
    json: { ...preview, current: '0.11.0', available: false },
  }))
  await toggle.check()
  await check.click()
  await expect(panel).toContainText('本机版本较新')
  await expect(panel).not.toContainText('发现新版本')
  await expect(panel.getByText('预览版', { exact: true })).toBeVisible()
})
