import { $, $$ } from './dom.js'
import { local } from './language.js'

const views = [
  {
    file: 'reading',
    caption: ['第 1 页 · 第 6 段', 'Page 1 · Paragraph 6'],
    alt: [
      '原文中的验证集和训练种子已高亮，右侧显示同一段的中文译文。',
      'The highlighted paragraph on the validation split and training seed is paired with its Chinese translation.',
    ],
  },
  {
    file: 'results',
    caption: ['第 74 轮 · mAP50-95', 'Epoch 74 · mAP50-95'],
    alt: [
      '两条训练曲线在第 74 轮对应 0.7030 和 0.5916，均可查看来源。',
      'At epoch 74, the two curves show 0.7030 and 0.5916 with links to the source rows.',
    ],
  },
  {
    file: 'report',
    caption: ['第 100 轮 · 相差 0.1166', 'Epoch 100 · Difference of 0.1166'],
    alt: [
      '报告预览包含第 100 轮的指标对照表、文献引用和两次实验的训练曲线。',
      'A report with an epoch 100 comparison table, a paper reference and the two training curves.',
    ],
  },
]

const cards = $$('.steps article')
let selected = 0

function buildShowcase() {
  const section = $('.steps')
  const wrapper = document.createElement('div')
  wrapper.className = 'showcase'
  section.before(wrapper)
  wrapper.append(section)
  wrapper.insertAdjacentHTML(
    'beforeend',
    `<figure id="product-view">
       <a target="_blank" rel="noopener">
         <img loading="lazy" width="1360" height="1040" alt="">
         <span></span>
       </a>
       <figcaption aria-live="polite"></figcaption>
     </figure>`,
  )
  const assets =
    'https://github.com/jiulics/ResearchFlow/releases/download/v0.3.0/ResearchFlow-example'
  wrapper.insertAdjacentHTML(
    'afterend',
    `<div class="sample-files">
        <span></span>
        <a href="${assets}.pdf">PDF ↓</a>
        <a href="${assets}.docx">Word ↓</a>
     </div>`,
  )
  cards.forEach((card, index) => {
    const heading = card.querySelector('h3')
    const control = document.createElement('button')
    control.setAttribute('aria-controls', 'product-view')
    control.append(...heading.childNodes)
    heading.append(control)
    control.addEventListener('click', () => {
      selected = index
      renderWorkflow()
    })
  })
}

export function renderWorkflow() {
  if (!$('#product-view')) buildShowcase()
  cards.forEach((card, index) => {
    card.classList.toggle('current', index === selected)
    card.querySelector('button').setAttribute('aria-pressed', String(index === selected))
  })
  $('.sample-files span').textContent = local('下载示例简报', 'Download sample report')
  const view = views[selected]
  const link = $('#product-view a')
  link.href = './assets/workbench/' + view.file + '.png'
  const image = link.querySelector('img')
  image.src = link.href
  image.alt = local(...view.alt)
  link.querySelector('span').textContent = local('查看原图 ↗', 'Full size ↗')
  $('#product-view figcaption').textContent =
    local('工作台截图 · 合成示例', 'App screenshot · Synthetic data') +
    '  /  ' +
    local(...view.caption)
}
