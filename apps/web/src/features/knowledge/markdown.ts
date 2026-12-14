import DOMPurify from 'dompurify'
import katex from 'katex'
import { Marked, type Token } from 'marked'

type Section = { id: number; caption: string; html: string }
type Formula = { tex: string; display: boolean }

function literal(text: string) {
  return text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
}

function engine(formulas: Formula[]) {
  return new Marked({
    renderer: {
      html: ({ text }) => literal(text),
      image: ({ text }) => literal(text),
    },
    extensions: [
      {
        name: 'equation',
        level: 'inline',
        start: (source) => source.indexOf('$'),
        tokenizer(source) {
          const match = /^(\$\$|\$)(?!\$)([^$]+?)\1/.exec(source)
          if (!match) return
          const [raw, delimiter, text] = match
          return { type: 'equation', raw, text, display: delimiter === '$$' }
        },
        renderer(token) {
          const index = formulas.push({ tex: token.text, display: token.display }) - 1
          return '<span data-equation="' + index + '"></span>'
        },
      },
    ],
  })
}

// Insert KaTeX only into the designated elements, never into text or HTML attributes.
function render(html: string, formulas: Formula[]) {
  const root = DOMPurify.sanitize(html, {
    RETURN_DOM: true,
    FORBID_TAGS: ['img', 'video', 'audio', 'source', 'style', 'svg', 'form', 'input'],
    FORBID_ATTR: ['style', 'srcset'],
  })
  if (!root) return ''
  root.querySelectorAll<HTMLElement>('span[data-equation]').forEach((element) => {
    const value = formulas[Number(element.dataset.equation)]
    if (value)
      katex.render(value.tex, element, {
        throwOnError: false,
        trust: false,
        displayMode: value.display,
      })
  })
  return root.innerHTML
}

function figure(block: Token) {
  if (block.type !== 'paragraph' || block.tokens?.length !== 1) return
  const child = block.tokens[0]
  if (child.type !== 'image') return
  const match = /^rf-image:(\d+)$/.exec(child.href)
  if (match) return { id: Number(match[1]), caption: child.text, html: '' }
}

export function preview(body: string) {
  const formulas: Formula[] = []
  const markdown = engine(formulas)
  const sections: Section[] = []
  const batch: Token[] = []
  function flush() {
    if (!batch.length) return
    const html = render(markdown.parser(batch), formulas)
    sections.push({ id: 0, caption: '', html })
    batch.length = 0
  }
  for (const block of markdown.lexer(body)) {
    const image = figure(block)
    if (!image) batch.push(block)
    else {
      flush()
      sections.push(image)
    }
  }
  flush()
  return sections
}
