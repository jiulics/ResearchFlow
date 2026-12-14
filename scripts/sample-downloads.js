import { $ } from './dom.js'
import { local } from './language.js'

const examples = [
  { file: 'bilingual', label: ['双语论文', 'Bilingual paper'] },
  { file: 'example', label: ['实验简报', 'Sample report'] },
]

export function buildSamples(wrapper) {
  const releases = $('.release-links .primary').href.replace('/tag/', '/download/')
  const files = document.createElement('div')
  files.className = 'sample-files'
  for (const item of examples) {
    const group = document.createElement('div')
    group.setAttribute('role', 'group')
    group.setAttribute('aria-labelledby', 'sample-' + item.file)
    const title = document.createElement('span')
    title.id = 'sample-' + item.file
    group.append(title)
    for (const [label, extension] of [
      ['PDF', 'pdf'],
      ['Word', 'docx'],
    ]) {
      const link = document.createElement('a')
      link.href = releases + '/ResearchFlow-' + item.file + '.' + extension
      link.textContent = label + ' ↓'
      group.append(link)
    }
    files.append(group)
  }
  wrapper.after(files)
}

export function labelSamples() {
  for (const { file, label } of examples) {
    const title = $('#sample-' + file)
    title.textContent = local(...label)
    title.parentElement.querySelectorAll('a').forEach((link) => {
      const format = link.textContent.split(' ')[0]
      link.setAttribute(
        'aria-label',
        local(
          '下载' + label[0] + ' ' + format,
          'Download ' + label[1].toLowerCase() + ' as ' + format,
        ),
      )
    })
  }
}
