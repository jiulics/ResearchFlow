import { $, $$ } from './dom.js'
import './dialogs.js'
import { drawPlot } from './chart.js'
import { enableLanguages, local } from './language.js'
import { renderWorkflow } from './workflow.js'
import { renderLibrary } from './library.js'

function menu(open) {
  $('.menu').setAttribute('aria-expanded', String(open))
  $('nav').classList.toggle('visible', open)
  if (open) $('nav a').focus()
}
$('.menu').addEventListener('click', () => menu(!$('nav').classList.contains('visible')))
document.addEventListener('click', (event) => {
  if (!event.target.closest('.menu')) menu(false)
})
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && $('nav').classList.contains('visible')) {
    menu(false)
    $('.menu').focus()
  }
})
function activeSection() {
  const end = window.scrollY + innerHeight >= document.documentElement.scrollHeight - 3
  const links = $$('nav a')
  const target = links.find(
    (a) => a.hash === location.hash && $(a.hash).getBoundingClientRect().top >= 0,
  )
  const active = end
    ? (target ?? (window.scrollY ? links.at(-1) : links[0]))
    : links.filter((a) => $(a.hash).getBoundingClientRect().top < innerHeight * 0.4).at(-1)
  links.forEach((a) => {
    if (a === active) a.setAttribute('aria-current', 'location')
    else a.removeAttribute('aria-current')
  })
}
$('.waves').innerHTML = Array.from(
  { length: 21 },
  (_, i) =>
    '<path d="M -40 ' +
    (410 + i * 6) +
    ' C 360 ' +
    (580 - i * 3) +
    ' 480 ' +
    (220 + i * 10) +
    ' 840 ' +
    (354 + i * 4) +
    ' S 1290 ' +
    (200 + i * 11) +
    ' 1500 ' +
    (48 + i * 11) +
    '"/>',
).join('')
window.addEventListener('scroll', activeSection, { passive: true })
window.addEventListener('hashchange', activeSection)
window.addEventListener('resize', activeSection)
activeSection()

const copyButton = $('#copy')
const commands = $('#commands')
let resetLabel
function restoreCopy() {
  copyButton.textContent = local('复制命令', 'Copy commands')
}
enableLanguages(() => {
  restoreCopy()
  renderLibrary()
  renderWorkflow()
  drawPlot()
  activeSection()
})
copyButton.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(commands.textContent)
    copyButton.textContent = local('已复制', 'Copied')
  } catch {
    const selection = window.getSelection()
    const range = document.createRange()
    range.selectNodeContents(commands)
    selection.removeAllRanges()
    selection.addRange(range)
    copyButton.textContent = local('已选中，请复制', 'Selected · copy manually')
  }
  clearTimeout(resetLabel)
  resetLabel = setTimeout(restoreCopy, 2400)
})
