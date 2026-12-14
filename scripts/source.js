import { $ } from './dom.js'
import { metrics, headers } from './samples.js'

const source = $('#source')
const download = $('#save')

function appendRow(container, values, column) {
  values.forEach((value, index) => {
    if (index) container.append(',', document.createElement('wbr'))
    if (index === column) {
      const highlight = document.createElement('mark')
      highlight.textContent = value
      container.append(highlight)
    } else {
      container.append(value)
    }
  })
}

function renderRecord(name, row, index, column) {
  $('.result').textContent = `${name} · ${metrics[column - 1]} = ${row[column]}`
  $('#origin').textContent = `${name}/results.csv`
  $('#location').textContent = `第 ${index + 2} 行 · 第 ${column + 1} 列 · Epoch ${row[0]}`
  $('#column').textContent = headers[column]
  const lines = $('#line')
  lines.replaceChildren()
  appendRow(lines, headers, column)
  lines.append('\n')
  appendRow(lines, row, column)
}

async function fileDigest(csv) {
  if (!window.crypto?.subtle) return '请通过 HTTPS 校验'
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(csv))
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('')
}

export async function showSource({ name, rows, csv }, index, column) {
  renderRecord(name, rows[index], index, column)
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  download.download = name.toLowerCase() + '-results.csv'
  download.href = url
  $('#hash').textContent = '计算中…'
  source.showModal()
  const digest = await fileDigest(csv)
  if (download.href === url) $('#hash').textContent = digest
}

source.addEventListener('close', () => URL.revokeObjectURL(download.href))
