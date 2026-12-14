import { readPaper } from './extract.js'

const form = document.querySelector('#review')
const send = form.querySelector('button')
const status = document.querySelector('#status')
document.querySelector('#command').textContent =
  '.\\researchflow-service.exe --register-browser ' + chrome.runtime.id

async function preview() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true })
    const [response] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: readPaper,
    })
    if (!response?.result) throw new Error('No page information')
    for (const [key, value] of Object.entries(response.result)) {
      form.elements.namedItem(key).value = Array.isArray(value) ? value.join('\n') : value
    }
    status.textContent = '请核对字段。网址已去掉查询参数和片段。只发送表单内容，不下载全文。'
  } catch {
    status.textContent = '此页面无法读取，可手动填写后发送。'
  }
  send.disabled = false
}

form.addEventListener('submit', async (event) => {
  event.preventDefault()
  if (send.disabled) return
  const data = Object.fromEntries(new FormData(form))
  data.title = data.title.trim()
  if (!data.title) {
    status.textContent = '请填写标题。'
    return
  }
  data.authors = data.authors
    .split(/\r?\n/)
    .map((name) => name.trim())
    .filter(Boolean)
  data.year = data.year ? Number(data.year) : null
  send.disabled = true
  try {
    const reply = await chrome.runtime.sendNativeMessage('org.researchflow.capture', data)
    if (!reply?.ok) {
      status.textContent = reply?.error || '本机收件箱未接收记录，请检查配置。'
      send.disabled = false
      return
    }
    send.textContent = '已发送到本机'
    status.textContent = '打开研流文献库，导入浏览器收藏后即可查看。'
  } catch {
    document.querySelector('#help').open = true
    status.textContent = '无法连接本机研流，请先按下方说明注册浏览器。'
    send.disabled = false
  }
})
preview()
