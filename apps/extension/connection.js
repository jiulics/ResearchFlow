const host = 'org.researchflow.capture'
const help = document.querySelector('#help')
const state = document.querySelector('#connection')
const feedback = document.querySelector('#feedback')
const copy = document.querySelector('#copy')
const check = document.querySelector('#check')
const command = document.querySelector('#command')
const other = document.querySelector('#other-id')

function updateCommand() {
  const extra = other.value.trim()
  const valid = !extra || /^[a-p]{32}$/.test(extra)
  copy.disabled = !valid
  feedback.textContent = valid ? '' : '扩展 ID 应为 32 位 a 到 p 的小写字母。'
  const ids = new Set([chrome.runtime.id])
  if (extra && valid) ids.add(extra)
  command.textContent = '.\\researchflow-service.exe --register-browser ' + [...ids].join(' ')
}

async function copyCommand() {
  try {
    await navigator.clipboard.writeText(command.textContent)
    feedback.textContent = '命令已复制，在安装目录的 PowerShell 中粘贴并回车。'
  } catch {
    command.focus()
    window.getSelection().selectAllChildren(command)
    feedback.textContent = '命令已选中，请按 Ctrl+C 复制。'
  }
}

function show(value, text) {
  state.dataset.state = value
  state.textContent = text
  const legacy = value === 'legacy'
  const box = document.querySelector('[name="pdf_url"]')
  box.disabled = legacy
  if (legacy) box.checked = false
  document.querySelector('#pdf-note').textContent = legacy ? '更新研流桌面版后可保存链接。' : ''
}

export function disconnected() {
  show('offline', '未连接 · 设置')
}

export function nativeMessage(data) {
  return chrome.runtime.sendNativeMessage(host, data)
}

export async function checkConnection() {
  check.disabled = true
  show('checking', '检测连接…')
  try {
    const reply = await nativeMessage({ action: 'status' })
    if (reply?.status === 'ready' && reply.ok && reply.pdf_links) {
      show('ready', '已连接本机')
      feedback.textContent = '连接成功，可发送到本机收件箱。'
    } else {
      show('legacy', '请更新桌面版')
      feedback.textContent = '本机程序未确认支持原文链接。可发送书目或更新桌面版。'
    }
  } catch {
    disconnected()
    feedback.textContent = '检测不到本机收件程序，请核对安装目录和扩展 ID。'
  } finally {
    check.disabled = false
  }
}

export function showHelp() {
  help.open = true
  copy.focus()
}

other.addEventListener('input', updateCommand)
copy.addEventListener('click', copyCommand)
check.addEventListener('click', checkConnection)
updateCommand()
