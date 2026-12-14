import { $, $$ } from './dom.js'
import { local } from './language.js'
import { runs } from './samples.js'
import { showSource } from './source.js'

// Only authored demo copy and the matching local CSV fixtures are used here.
const papers = [
  {
    title: 'Augmentation in Orchard Images',
    topic: ['果园图像增强', 'Image augmentation'],
    page: 4,
    section: '3.2',
    heading: 'Training protocol',
    quote: 'We augmented the training images only.',
    text: 'The validation set stayed fixed so that both runs could be compared on the same images.',
    translation: '我们只对训练图像做增强。验证集保持不变，确保两次实验在相同的图像上评估。',
    note: [
      '对照第 74 轮的增强实验，检查数据集与输入尺寸是否一致。',
      'Check the dataset and input size for the augmented run at epoch 74.',
    ],
    run: 0,
  },
  {
    title: 'A Reference Run for Fruit Detection',
    topic: ['果实检测基线', 'Detection baseline'],
    page: 6,
    section: '4.1',
    heading: 'Reference settings',
    quote: 'The reference run used a training seed of 42.',
    text: 'We logged validation metrics after every epoch and kept the input resolution at 640 × 640.',
    translation:
      '基线实验的训练种子为 42。每轮训练结束时记录验证指标，输入分辨率固定为 640 × 640。',
    note: [
      '核对基线实验的训练种子。单次训练无法说明不同种子下的波动。',
      'Check the baseline seed. One run cannot establish how results vary across seeds.',
    ],
    run: 1,
  },
]
const epoch = 74
let selected = 0
let bilingual = true

function updateReading() {
  const paper = papers[selected]
  const run = runs[paper.run]
  $$('[data-paper]').forEach((button, index) => {
    button.setAttribute('aria-pressed', String(index === selected))
  })
  $('#page-number').textContent = local(`第 ${paper.page} 页`, `Page ${paper.page}`)
  $('#paper-heading').textContent = paper.section + '   ' + paper.heading
  $('#paper-quote').textContent = paper.quote
  $('#paper-text').textContent = paper.text
  $('#translation').textContent = paper.translation
  $('#translation').hidden = !bilingual
  $('#bilingual').setAttribute('aria-pressed', String(bilingual))
  $('#note-text').textContent = local(...paper.note)
  $('#linked-value').textContent = `${run.name} · mAP50-95 ${run.rows[epoch - 1][1]}`
}

function paperButton(paper, index) {
  return `<button data-paper="${index}" type="button">
    <svg class="icon" aria-hidden="true"><use href="./assets/icons.svg#file" /></svg>
    <span>${local(...paper.topic)}<small lang="en">${paper.title}</small></span>
  </button>`
}

export function renderLibrary() {
  $('#library').innerHTML = `
    <p class="eyebrow" lang="en">Paper library</p>
    <h2 id="library-title">${local('从一条阅读批注，回到对应的实验', 'Trace a reading note back to a run')}</h2>
    <p class="library-intro">${local(
      '选择一篇文献，切换双语对照，再从批注核对第 74 轮的原始指标。',
      'Choose a paper, toggle the translation and follow the note to check the original metric at epoch 74.',
    )}</p>
    <div class="reader">
      <div class="paper-list" role="group" aria-label="${local('选择合成文献', 'Select a synthetic paper')}">
        <div class="collection">
          <strong>Orchard-demo</strong>
          <span class="sample">${local('合成示例', 'Synthetic')}</span>
        </div>
        ${papers.map(paperButton).join('')}
      </div>
      <div class="paper-pane">
        <div class="paper-tools">
          <span id="page-number"></span>
          <button id="bilingual" type="button">${local('双语对照', 'Bilingual')}<span aria-hidden="true"></span></button>
        </div>
        <div aria-live="polite">
          <div class="excerpt" lang="en">
            <h3 id="paper-heading"></h3>
            <p><mark id="paper-quote"></mark> <span id="paper-text"></span></p>
          </div>
          <p id="translation" lang="zh-CN"></p>
          <div class="paper-note">
            <strong>${local('阅读批注', 'Reading note')}</strong>
            <p id="note-text"></p>
            <button id="linked-source" class="text-link">
              <span id="linked-value"></span>
              <span>${local('核对来源', 'View source')} <svg class="icon" aria-hidden="true"><use href="./assets/icons.svg#arrow"/></svg></span>
            </button>
          </div>
        </div>
      </div>
    </div>
    <p class="library-caption">${local(
      '文献、批注和实验均为合成示例。译文已预置，演示只在浏览器中运行，不调用模型。',
      'The papers, notes and runs are synthetic. This browser demo uses prewritten translations and makes no model calls.',
    )}</p>`
  $$('[data-paper]').forEach((button, index) => {
    button.addEventListener('click', () => {
      selected = index
      updateReading()
    })
  })
  $('#bilingual').addEventListener('click', () => {
    bilingual = !bilingual
    updateReading()
  })
  $('#linked-source').addEventListener('click', () => {
    showSource(runs[papers[selected].run], epoch - 1, 1)
  })
  updateReading()
}
