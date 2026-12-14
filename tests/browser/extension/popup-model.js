// Exercise keyboard and clipboard UX with real extension files and only synthetic page content.
import assert from 'node:assert/strict'
import { join } from 'node:path'

const title = 'Synthetic bilingual title 合成题名 '.repeat(19)
const source = 'https://journal.example.org/page?arnumber=73&utm_medium=example'
const pdf = 'https://journal.example.org/stamp?arnumber=73'
const assets = new Set([
  'popup.html',
  'popup.css',
  'connection.css',
  'popup.js',
  'connection.js',
  'extract.js',
])

function isolatedChrome({ title, source, pdf }) {
  const model = (window.captureModel = { mode: 'offline', messages: [], copied: '' })
  Object.defineProperty(navigator, 'clipboard', {
    value: {
      writeText: async (text) => {
        model.copied = text
      },
    },
  })
  Object.assign(window.chrome, {
    tabs: { query: async () => [{ id: 8, url: source }] },
    scripting: {
      executeScript: async ({ func }) => {
        const dom = new DOMParser().parseFromString(
          '<title>' + title + '</title><meta name="citation_pdf_url" content="' + pdf + '">',
          'text/html',
        )
        return [{ result: func(dom, source) }]
      },
    },
    runtime: {
      id: 'a'.repeat(32),
      async sendNativeMessage(host, payload) {
        if (host !== 'org.researchflow.capture') throw new Error('Unexpected host')
        model.messages.push(payload)
        if (model.mode === 'offline') throw new Error('No host installed')
        if (model.mode === 'legacy') return { ok: false }
        return payload.action === 'status'
          ? { ok: true, status: 'ready', pdf_links: true }
          : { ok: true, id: 'test' }
      },
    },
  })
}

export async function exercisePopup(context, directory) {
  const page = await context.newPage()
  await page.setViewportSize({ width: 424, height: 600 })
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  await page.route('**/*', (route) => {
    const name = new URL(route.request().url()).pathname.slice(1)
    return assets.has(name) ? route.fulfill({ path: join(directory, name) }) : route.abort()
  })
  let visits = 0
  const visit = (route) => {
    visits++
    return route.fulfill({ status: 200, contentType: 'text/html', body: 'Synthetic PDF preview' })
  }
  await context.route(pdf, visit)
  try {
    await page.addInitScript(isolatedChrome, { title, source, pdf })
    await page.goto('http://127.0.0.1:17949/popup.html')
    const label = page.locator('#connection')
    const send = page.locator('#send')
    await page.locator('#send:not(:disabled)').waitFor()
    assert.equal(await label.getAttribute('data-state'), 'offline')
    assert.deepEqual(await page.evaluate(() => window.captureModel.messages), [
      { action: 'status' },
    ])
    assert.equal(await page.locator('[name=title]').inputValue(), title.trim())
    assert.equal(
      await page.evaluate(() => document.querySelector('#review').checkValidity()),
      false,
    )
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 424)
    assert.equal(visits, 0)
    await page.keyboard.press('Tab')
    await page.keyboard.press('Enter')
    assert.equal(await page.locator('#help').evaluate((node) => node.open), true)
    await page.locator('.setup summary').press('Enter')
    const other = page.locator('#other-id')
    await other.fill('invalid ID')
    assert.ok(await page.locator('#copy').isDisabled())
    await other.fill('b'.repeat(32))
    await page.locator('#copy').press('Enter')
    assert.equal(
      await page.evaluate(() => window.captureModel.copied),
      '.\\researchflow-service.exe --register-browser ' + 'a'.repeat(32) + ' ' + 'b'.repeat(32),
    )
    await page.evaluate(() => {
      window.captureModel.mode = 'legacy'
    })
    await page.locator('#check').press('Enter')
    await page.locator('#connection[data-state=legacy]').waitFor()
    assert.ok(await page.locator('[name=pdf_url]').isDisabled())
    await page.evaluate(() => {
      window.captureModel.mode = 'ready'
    })
    await page.locator('#check').press('Enter')
    await page.locator('#connection[data-state=ready]').waitFor()
    await page.locator('#help > summary').press('Enter')
    await page.locator('[name=title]').fill('Synthetic 合成题名')
    await page.locator('[name=authors]').fill('First Author\nSecond Author')
    assert.equal(await page.locator('[name=url]').inputValue(), source.split('&')[0])
    const tab = context.waitForEvent('page')
    await page.locator('#pdf-link').press('Enter')
    const opened = await tab
    await opened.waitForLoadState()
    assert.equal(opened.url(), pdf)
    assert.equal(visits, 1)
    await opened.close()
    await page.locator('[name=pdf_url]').press('Space')
    await send.press('Enter')
    await page.getByText('已发送到本机', { exact: true }).waitFor()
    const messages = await page.evaluate(() => window.captureModel.messages)
    assert.deepEqual(messages.slice(0, -1), Array(3).fill({ action: 'status' }))
    assert.equal(messages.at(-1).pdf_url, pdf)
    assert.deepEqual(messages.at(-1).authors, ['First Author', 'Second Author'])
    assert.deepEqual(errors, [])
  } finally {
    await context.unroute(pdf, visit)
    await page.close()
  }
}
