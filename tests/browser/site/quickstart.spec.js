import { test, expect } from '@playwright/test'

const expected = [
  'git clone https://github.com/jiulics/ResearchFlow.git',
  'cd ResearchFlow',
  '.\\start.cmd',
].join('\n')

test('copy the three Windows quickstart commands in order', async ({ page }) => {
  await page.addInitScript(() => {
    window.copiedCommands = []
    Object.defineProperty(navigator, 'clipboard', {
      value: {
        writeText: async (text) => {
          window.copiedCommands.push(text)
        },
      },
    })
  })
  await page.goto('/')
  const copy = page.locator('#copy')
  await copy.click()
  await expect(copy).toHaveText('已复制')
  expect(await page.evaluate(() => window.copiedCommands)).toEqual([expected])
})

test('select the same commands when clipboard permission is unavailable', async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'clipboard', {
      value: {
        writeText: async () => {
          throw new DOMException('Denied', 'NotAllowedError')
        },
      },
    })
  })
  await page.goto('/')
  const copy = page.locator('#copy')
  await copy.click()
  await expect(copy).toHaveText('已选中，请复制')
  expect(await page.evaluate(() => window.getSelection().toString())).toBe(expected)
})
