import { readPaper } from './extract.js'
import { checkConnection, disconnected, nativeMessage, showHelp } from './connection.js'

const form = document.querySelector('#review')
const send = document.querySelector('#send')
const status = document.querySelector('#status')
const title = form.elements.namedItem('title')
const count = document.querySelector('#title-count')

function checkTitle() {
  const size = Array.from(title.value.trim()).length
  const invalid = size > 500
  count.textContent = invalid ? '请缩短标题 · ' + size + ' / 500' : ''
  title.setCustomValidity(invalid ? '标题最多为 500 个字符。' : '')
  title.rows = size > 72 ? 3 : 2
}

async function metadata(tab) {
  try {
    const [response] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: readPaper,
    })
    if (response?.result) return response.result
  } catch {
    // Chromium may display the selected PDF in its internal viewer.
  }
  if (!tab.url || !/\.pdf$/i.test(new URL(tab.url).pathname)) return {}
  return readPaper(
    {
      title: tab.title || '',
      contentType: 'application/pdf',
      querySelectorAll: () => [],
      querySelector: () => null,
    },
    tab.url,
  )
}

async function preview() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true })
    const { pdf_url: original, ...fields } = await metadata(tab)
    if (!fields.url) throw new Error('No page information')
    for (const [key, value] of Object.entries(fields)) {
      form.elements.namedItem(key).value = Array.isArray(value) ? value.join('\n') : value
    }
    if (original) {
      form.elements.namedItem('pdf_url').value = original
      document.querySelector('#pdf-link').href = original
      document.querySelector('#pdf-address').textContent = original
      document.querySelector('#original').hidden = false
    }
    checkTitle()
    status.textContent = '请核对书目信息。只发送已选内容，不下载全文。'
  } catch {
    status.textContent = '此页面无法读取，可手动填写后发送。'
  }
}

form.addEventListener('submit', async (event) => {
  event.preventDefault()
  if (send.disabled) return
  const data = Object.fromEntries(new FormData(form))
  data.title = data.title.trim()
  if (!data.title) {
    status.textContent = '请填写标题。'
    title.focus()
    return
  }
  data.authors = data.authors
    .split(/\r?\n/)
    .map((name) => name.trim())
    .filter(Boolean)
  data.year = data.year ? Number(data.year) : null
  send.disabled = true
  status.textContent = '正在发送到本机…'
  try {
    const reply = await nativeMessage(data)
    if (!reply?.ok) {
      status.textContent = reply?.error || '本机收件箱未接收记录，请检查配置。'
      send.disabled = false
      return
    }
    send.textContent = '已发送到本机'
    status.textContent = '打开研流「文献中心 → 收件箱」，点击「同步扩展收藏」。'
  } catch {
    disconnected()
    showHelp()
    status.textContent = '无法连接本机研流，请先按上方说明注册浏览器。'
    send.disabled = false
  }
})
title.addEventListener('input', checkTitle)
Promise.all([preview(), checkConnection()]).then(() => {
  send.disabled = false
})
