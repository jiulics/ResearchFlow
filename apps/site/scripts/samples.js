const metrics = ['mAP50-95', 'mAP50', 'Precision']
const headers = ['epoch', 'metrics/mAP50-95(B)', 'metrics/mAP50(B)', 'metrics/precision(B)']

// Deterministic synthetic observations, shared by the plot, CSV download and trace.
function syntheticRun(name, variant) {
  let state = variant ? 198 : 72
  function random() {
    state = (Math.imul(1664525, state) + 1013904223) >>> 0
    return state / 4294967296 - 0.5
  }
  const rows = Array.from({ length: 100 }, (_, i) => {
    const epoch = i + 1
    const trend = 1 - Math.exp(-epoch / (variant ? 24 : 22))
    const noise = (0.08 - 0.055 * trend) * random() + 0.008 * Math.sin(epoch / 3)
    const score = 0.074 + trend * (variant ? 0.545 : 0.645) + noise
    const ap50 = score + 0.09 + 0.072 * trend + random() * 0.022
    const precision = score + 0.147 + random() * (0.165 - 0.105 * trend)
    return [String(epoch), ...[score, ap50, precision].map((value) => value.toFixed(4))]
  })
  const csv = [headers, ...rows].map((row) => row.join(',')).join('\n') + '\n'
  return { name, rows, csv }
}

const runs = [syntheticRun('Augment', false), syntheticRun('Baseline', true)]

export { metrics, headers, runs }
