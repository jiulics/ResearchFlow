import { $, $$ } from './dom.js'
import { metrics, runs } from './samples.js'
import { showSource } from './source.js'
import { local } from './language.js'

const plot = $('.canvas')
const epoch = $('#epoch')
const tooltip = $('.tooltip')
const metric = $('.metric select')
let selected = 0
let geometry

function plotBounds(width, height) {
  const compact = width < 385
  const left = compact ? 27 : 35
  const right = width - (compact ? 11 : 15)
  const bottom = height - 30
  const top = 14
  const maximum = metric.value === '0' ? 0.8 : 1
  const column = Number(metric.value) + 1
  const x = (index) => left + ((right - left) * index) / (runs[0].rows.length - 1)
  const y = (value) => bottom - ((bottom - top) * value) / maximum
  return { width, compact, left, right, bottom, top, maximum, x, y, column }
}

function axes({ left, right, bottom, compact, x, y, maximum }) {
  const grid = []
  for (let i = 0; i <= Math.round(maximum * 5); i++) {
    const tick = i / 5
    const pos = y(tick)
    const dash = i ? '4 4' : 'none'
    grid.push(`
      <line x1="${left}" x2="${right}" y1="${pos}" y2="${pos}" stroke="#dce4f0" stroke-dasharray="${dash}"/>
      <text x="${left - 9}" y="${pos + 4}" text-anchor="end">${tick.toFixed(1)}</text>`)
  }
  const ticks = compact ? [1, 25, 50, 75, 100] : [1, 20, 40, 60, 80, 100]
  for (const tick of ticks) {
    grid.push(`<text x="${x(tick - 1)}" y="${bottom + 20}" text-anchor="middle">${tick}</text>`)
  }
  return grid.join('')
}

function linePath({ rows }, { x, y, column }) {
  const points = rows.map((row, i) => `${x(i).toFixed(2)} ${y(row[column]).toFixed(2)}`)
  return 'M' + points.join(' L')
}

export function drawPlot() {
  if (!plot.clientWidth || !plot.clientHeight) return
  geometry = plotBounds(plot.clientWidth, plot.clientHeight)
  const { left, right, top, bottom } = geometry
  const [augment, baseline] = runs.map((run) => linePath(run, geometry))
  plot.innerHTML = `
    <defs>
      <linearGradient id="area" x2="0" y2="1">
        <stop stop-color="#3964ff" stop-opacity=".16"/>
        <stop offset="1" stop-color="#3964ff" stop-opacity=".01"/>
      </linearGradient>
    </defs>
    ${axes(geometry)}
    <path d="${augment} L ${right} ${bottom} H ${left} Z" fill="url(#area)"/>
    <g fill="none" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
      <path d="${baseline}" stroke="var(--teal)" stroke-dasharray="5 4"/>
      <path d="${augment}" stroke="var(--blue)"/>
    </g>
    <g id="cursor">
      <line y1="${top}" y2="${bottom}" stroke="#7386a9" stroke-dasharray="4 3"/>
      <circle r="5.5" fill="var(--blue)" stroke="white" stroke-width="2"/>
      <rect x="-5" width="10" height="10" rx="1" fill="var(--teal)" stroke="white" stroke-width="2"/>
    </g>`
  epoch.style.left = left + 'px'
  epoch.style.width = right - left + 'px'
  showPoint()
}

function positionTooltip(pos) {
  const { left, right, bottom, width } = geometry
  const tipWidth = tooltip.offsetWidth
  const tipX = pos + tipWidth + 12 <= right ? pos + 12 : Math.max(left, pos - tipWidth - 12)
  tooltip.style.left = tipX + 'px'
  tooltip.style.top = (pos > width * 0.4 ? bottom - tooltip.offsetHeight - 10 : 10) + 'px'
}

function showPoint() {
  const index = epoch.valueAsNumber - 1
  const { column, x, y } = geometry
  const values = runs.map((run) => run.rows[index][column])
  const pos = x(index)
  $('#cursor').setAttribute('transform', `translate(${pos} 0)`)
  $('#cursor circle').setAttribute('cy', y(values[0]))
  $('#cursor rect').setAttribute('y', y(values[1]) - 5)
  $('#point').textContent = epoch.value
  $$('.tooltip output').forEach((output, i) => {
    output.textContent = values[i]
  })
  positionTooltip(pos)
  $('#source-file').textContent = runs[selected].name + '/results.csv'
  $('#source-line').textContent = local(`第 ${index + 2} 行`, `Row ${index + 2}`)
  epoch.setAttribute(
    'aria-valuetext',
    local(
      `第 ${epoch.value} 轮，${metrics[column - 1]}，Augment ${values[0]}，Baseline ${values[1]}`,
      `Epoch ${epoch.value}, ${metrics[column - 1]}, Augment ${values[0]}, Baseline ${values[1]}`,
    ),
  )
  $('[data-source]').setAttribute(
    'aria-label',
    local(
      `查看来源，${runs[selected].name}，第 ${index + 2} 行`,
      `Trace ${runs[selected].name}, row ${index + 2}`,
    ),
  )
}

function selectRun(button) {
  selected = Number(button.dataset.run)
  $$('[data-run]').forEach((item) => item.setAttribute('aria-pressed', String(item === button)))
  showPoint()
}

epoch.addEventListener('input', showPoint)
metric.addEventListener('change', drawPlot)
$$('[data-run]').forEach((button) => button.addEventListener('click', () => selectRun(button)))
$('[data-source]').addEventListener('click', () => {
  showSource(runs[selected], epoch.valueAsNumber - 1, geometry.column)
})

new ResizeObserver(drawPlot).observe(plot)
drawPlot()
