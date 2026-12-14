import { $ } from './dom.js'
import { metrics, headers } from './samples.js'
import { local } from './language.js'

document.body.insertAdjacentHTML(
  'beforeend',
  `
    <dialog id="example" aria-label="合成实验示例">
      <div id="stage"></div>
      <div class="tips">拖动曲线上的竖线，选择实验名称，再点「查看来源」核对原始行。也可以用方向键调整训练轮次。</div>
    </dialog>
    <dialog id="source" aria-labelledby="source-title">
      <div class="topbar">
        <svg class="icon" aria-hidden="true"><use href="./assets/icons.svg#target" /></svg>
        <h2 id="source-title">指标来源</h2>
        <span class="sample">合成示例</span>
        <button class="square" data-close aria-label="关闭指标来源">
          <svg class="icon" aria-hidden="true"><use href="./assets/icons.svg#close" /></svg>
        </button>
      </div>
      <div class="details">
        <p class="result"></p>
        <dl>
          <dt>文件</dt>
          <dd id="origin"></dd>
          <dt>位置</dt>
          <dd id="location"></dd>
          <dt>指标列</dt>
          <dd id="column"></dd>
          <dt>数据集</dt>
          <dd>Orchard-demo · 验证集</dd>
          <dt>训练种子</dt>
          <dd>42</dd>
          <dt>评估设置</dt>
          <dd>目标检测 · 输入尺寸 640 × 640</dd>
          <dt>SHA-256</dt>
          <dd id="hash"></dd>
        </dl>
        <div class="snippet" tabindex="0" role="region" aria-label="合成 CSV 原始行">
          <code id="line"></code>
        </div>
        <a class="button primary" id="save"
          ><svg class="icon" aria-hidden="true"><use href="./assets/icons.svg#download" /></svg>下载 CSV</a
        >
      </div>
    </dialog>
`,
)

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
  $('#location').textContent = local(
    `第 ${index + 2} 行 · 第 ${column + 1} 列 · Epoch ${row[0]}`,
    `Row ${index + 2} · Column ${column + 1} · Epoch ${row[0]}`,
  )
  $('#column').textContent = headers[column]
  const lines = $('#line')
  lines.replaceChildren()
  appendRow(lines, headers, column)
  lines.append('\n')
  appendRow(lines, row, column)
}

async function fileDigest(csv) {
  if (!window.crypto?.subtle) return local('请通过 HTTPS 校验', 'Use HTTPS to verify')
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(csv))
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('')
}

export async function showSource({ name, rows, csv }, index, column) {
  renderRecord(name, rows[index], index, column)
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  download.download = name.toLowerCase() + '-results.csv'
  download.href = url
  $('#hash').textContent = local('计算中…', 'Computing…')
  source.showModal()
  const digest = await fileDigest(csv)
  if (download.href === url) $('#hash').textContent = digest
}

source.addEventListener('close', () => URL.revokeObjectURL(download.href))
