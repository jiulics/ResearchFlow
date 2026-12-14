import assert from 'node:assert/strict'
import { once } from 'node:events'
import { readFile, mkdtemp } from 'node:fs/promises'
import { createServer } from 'node:http'
import { join, resolve } from 'node:path'
import { chromium } from 'playwright'
import { openPopup, until } from './popup.js'
import { exercisePopup } from './popup-model.js'

const [folder, directory, channel, mode] = process.argv.slice(2)
assert.ok(['chromium', 'msedge'].includes(channel))
assert.ok(['preview', 'registered', 'unregistered'].includes(mode))
if (mode !== 'preview') {
  assert.equal(process.env.GITHUB_ACTIONS, 'true')
  assert.equal(process.env.RF_RUNNER_ENVIRONMENT, 'github-hosted')
  assert.equal(process.env.RUNNER_OS, 'Windows')
}
const extension = resolve(folder)
const manifest = JSON.parse(await readFile(join(extension, 'manifest.json'), 'utf8'))
const pdf = 'https://journal.example.org/stamp?arnumber=73&format=pdf'
const synthetic = `<!doctype html><meta charset="utf-8"><title>Fallback</title>
<meta name="citation_title" content="Synthetic 合成测试">
<meta name="citation_author" content="First Synthetic">
<meta name="citation_author" content="Second Synthetic">
<meta name="citation_conference_title" content="Demo Conference">
<meta name="citation_publication_date" content="2024/12/01">
<meta name="citation_doi" content="https://doi.org/10.1234/demo.123">
<meta name="citation_arxiv_id" content="arXiv:2401.00001v2">
<meta name="citation_pdf_url" content="${pdf}&utm_source=demo#page=3">
<meta name="citation_abstract" content="Synthetic abstract.">`
const server = createServer((_, res) => {
  res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' })
  res.end(synthetic)
})
const profile = await mkdtemp(join(resolve(directory), 'rf-chrome-'))
let browser
try {
  server.listen(0, '127.0.0.1')
  await once(server, 'listening')
  const url = `http://127.0.0.1:${server.address().port}/paper`
  const fullURL = url + '?remove=synthetic#fragment'
  browser = await chromium.launchPersistentContext(profile, {
    headless: true,
    channel,
    downloadsPath: profile,
    args: [
      '--enable-unsafe-extension-debugging',
      '--disable-extensions-except=' + extension,
      '--load-extension=' + extension,
      '--disable-background-networking',
      '--disable-sync',
      '--disable-component-update',
      '--no-first-run',
      '--no-default-browser-check',
    ],
  })
  const page = browser.pages()[0] || (await browser.newPage())
  await page.goto(fullURL)
  await page.bringToFront()
  const root = await browser.browser().newBrowserCDPSession()
  const item = await until(async () => {
    const { extensions } = await root.send('Extensions.getExtensions')
    return extensions.find((item) => item.name === manifest.name && item.enabled)
  }, 'Unpacked extension was not enabled')
  assert.equal(item.version, manifest.version)
  const evaluate = await openPopup(root, item.id, fullURL)
  const fields = "Object.fromEntries(new FormData(document.querySelector('#review')))"
  assert.equal((await evaluate(fields)).pdf_url, undefined)
  assert.equal(await evaluate("document.querySelector('#pdf-link').href"), pdf)
  assert.equal(await evaluate("document.querySelector('#pdf-link').target"), '_blank')
  assert.equal(
    await evaluate("document.querySelector('#command').textContent.endsWith(chrome.runtime.id)"),
    true,
  )
  await evaluate("document.querySelector('[name=pdf_url]').click()")
  const data = await evaluate(fields)
  assert.deepEqual(data, {
    title: 'Synthetic 合成测试',
    authors: 'First Synthetic\nSecond Synthetic',
    journal: 'Demo Conference',
    year: '2024',
    doi: '10.1234/demo.123',
    arxiv_id: '2401.00001v2',
    abstract: 'Synthetic abstract.',
    pdf_url: pdf,
    url,
  })
  if (mode === 'preview') {
    await exercisePopup(browser, extension)
  } else {
    const state = await evaluate("document.querySelector('#connection').dataset.state")
    assert.equal(state, mode === 'registered' ? 'ready' : 'offline')
    await evaluate("document.querySelector('#send').click()")
    if (mode === 'registered') {
      const status = await until(
        () =>
          evaluate(`document.querySelector('#send').textContent.includes('已发送')
        ? 'sent' : (!document.querySelector('#send').disabled && document.querySelector('#status').textContent)`),
        'Native host timed out',
      )
      assert.equal(status, 'sent')
      // Repeat the actual message through Chromium, without modifying the popup code.
      const duplicate = await evaluate(`chrome.runtime.sendNativeMessage('org.researchflow.capture',
        ${JSON.stringify({ ...data, authors: data.authors.split('\n'), year: Number(data.year) })})`)
      assert.equal(duplicate.ok, true)
    } else {
      await until(
        () => evaluate("document.querySelector('#help').open"),
        'Host remained available after unregister',
      )
      assert.match(
        await evaluate("document.querySelector('#status').textContent"),
        /无法连接本机研流/,
      )
      assert.ok(
        (await evaluate("document.querySelector('#command').textContent")).endsWith(item.id),
      )
    }
  }
  console.log(JSON.stringify({ id: item.id, url }))
} finally {
  await browser?.close()
  server.close()
}
