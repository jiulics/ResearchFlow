import { $, $$ } from './dom.js'
import { drawPlot } from './chart.js'
import './video.js'

const example = $('#example')
const preview = $('#preview')
const workbench = $('.workbench')
let opener

$$('[data-open]').forEach((button) =>
  button.addEventListener('click', () => {
    opener = button
    preview.style.height = preview.offsetHeight + 'px'
    $('#stage').append(workbench)
    example.showModal()
    drawPlot()
    $('#epoch').focus({ preventScroll: true })
  }),
)
example.addEventListener('close', () => {
  preview.append(workbench)
  preview.style.height = ''
  drawPlot()
  opener?.focus({ preventScroll: true })
})
$$('[data-close]').forEach((button) =>
  button.addEventListener('click', () => button.closest('dialog').close()),
)
$$('dialog').forEach((dialog) =>
  dialog.addEventListener('click', (event) => {
    if (event.target !== dialog) return
    const bounds = dialog.getBoundingClientRect()
    if (
      event.clientX < bounds.left ||
      event.clientX > bounds.right ||
      event.clientY < bounds.top ||
      event.clientY > bounds.bottom
    )
      dialog.close()
  }),
)
