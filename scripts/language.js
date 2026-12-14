import { $, $$ } from './dom.js'

export function local(chinese, english) {
  return document.documentElement.lang === 'en' ? english : chinese
}

// Chinese content remains in the static page. Translate only the relevant text nodes,
// retaining SVG icons, chart inputs and the current interactive state.
const english = {
  title: 'ResearchFlow · Experiment comparison and provenance',
  '.skip': 'Skip to content',
  'nav a[href="#intro"]': 'Overview',
  'nav a[href="#library"]': 'Reading',
  'nav a[href="#workflow"]': 'Workflow',
  'nav a[href="#start"]': 'Quick start',
  '.kicker': 'Local-first research workspace',
  '#headline span:nth-of-type(1)': 'Trace every result',
  '#headline span:nth-of-type(2)': 'to its ',
  '#headline span:nth-of-type(3)': 'source',
  '.lead': [
    'Compare two YOLO runs on one chart.',
    ' Select a point to see its CSV row, column and value.',
  ],
  '.actions button': 'Try demo',
  '.actions a': 'Download',
  '.workbench h2': 'Compare runs',
  '.sample': 'Synthetic',
  '[data-source]': 'Trace',
  '#workflow-title': 'Keep papers, runs and reports in one project',
  '.steps article:nth-child(1) h3': 'Organize your research',
  '.steps article:nth-child(1) p':
    'Group PDFs and runs by project. Filter papers by tag, run local English and Chinese OCR on scans and keep annotations linked to page numbers.',
  '.steps article:nth-child(2) h3': 'Check training results',
  '.steps article:nth-child(2) p':
    'Configure read-only server monitoring over SSH. Import training logs, align runs by epoch and export results with source rows, columns and SHA-256 hashes.',
  '.steps article:nth-child(3) h3': 'Write with evidence',
  '.steps article:nth-child(3) p':
    'Search papers and runs locally. Translation and AI drafting require your own model. Include citations and figures in Word or PDF reports.',
  '#start-title': 'Get started on Windows',
  '.release-links .primary': 'Download Windows x64 preview',
  '.release-links .video-link': 'Watch demo · English subtitles',
  '.film-play': 'Play with Mandarin audio',
  '.setup p:not(.eyebrow)':
    'Download the standalone desktop preview or run from source with Git, Node.js, uv and WebView2 using PowerShell.',
  '.setup .text-link': 'Read the setup guide',
  'footer a:last-child': 'Back to top ↑',
  '.tips':
    'Drag the chart cursor or use the arrow keys to choose an epoch. Pick a run, then select Trace to inspect the original row.',
  '#source-title': 'Metric source',
  '#film-title': 'Product demo',
  '#film a': 'Download MP4',
  '#source dt:nth-of-type(1)': 'File',
  '#source dt:nth-of-type(2)': 'Location',
  '#source dt:nth-of-type(3)': 'Column',
  '#source dt:nth-of-type(4)': 'Dataset',
  '#source dt:nth-of-type(5)': 'Seed',
  '#source dt:nth-of-type(6)': 'Evaluation',
  '#source dd:nth-of-type(4)': 'Orchard-demo · validation set',
  '#source dd:nth-of-type(6)': 'Object detection · 640 × 640 input',
  '#save': 'Download CSV',
}

const labels = {
  nav: 'Main navigation',
  '.github': 'Open the repository on GitHub in a new tab',
  '.menu': 'Navigation menu',
  '.workbench': 'Interactive experiment comparison',
  '.expand': 'Expand demo',
  '.quit': 'Close demo',
  '.runs': 'Select a run to trace',
  '.metric select': 'Change metric',
  '#epoch': 'Select an epoch with the left and right arrow keys',
  '#example': 'Synthetic experiments',
  '#source [data-close]': 'Close metric source',
  '#film [data-close]': 'Close video',
  '.snippet': 'Original synthetic CSV row',
}

function localizedText() {
  const updates = []
  for (const [selector, text] of Object.entries(english)) {
    for (const element of $$(selector)) {
      const nodes = [...element.childNodes].filter(
        (node) => node.nodeType === Node.TEXT_NODE && node.data.trim(),
      )
      nodes.forEach((node, index) => {
        const original = node.data
        const translation = Array.isArray(text) ? text[index] : text
        updates.push(() => {
          node.data = local(original, translation)
        })
      })
    }
  }
  function attribute(selector, key, value) {
    const element = $(selector)
    const original = element.getAttribute(key)
    updates.push(() => element.setAttribute(key, local(original, value)))
  }
  for (const [selector, label] of Object.entries(labels)) attribute(selector, 'aria-label', label)
  attribute('.expand', 'title', 'Expand demo')
  attribute('[data-run="0"]', 'title', 'Trace Augment')
  attribute('[data-run="1"]', 'title', 'Trace Baseline')
  attribute(
    'meta[name="description"]',
    'content',
    'Keep papers, notes and runs on your computer. Compare YOLO training curves and trace points back to the original CSV.',
  )
  return () => updates.forEach((update) => update())
}

export function enableLanguages(onChange) {
  const render = localizedText()
  const button = $('#language')
  function setLanguage(english) {
    document.documentElement.lang = english ? 'en' : 'zh-CN'
    button.lang = english ? 'zh-CN' : 'en'
    button.textContent = local('EN', '中文')
    button.setAttribute('aria-label', local('Switch to English', '切换到中文'))
    render()
    onChange()
  }
  const address = new URL(location.href)
  setLanguage(address.searchParams.get('lang') === 'en')
  button.addEventListener('click', () => {
    const english = document.documentElement.lang !== 'en'
    const url = new URL(location.href)
    if (english) url.searchParams.set('lang', 'en')
    else url.searchParams.delete('lang')
    history.replaceState(null, '', url)
    setLanguage(english)
  })
}
