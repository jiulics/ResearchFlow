// Measure wrapped lines with the textarea's actual content width, including a visible scrollbar.
function lineTop(field: HTMLTextAreaElement, index: number) {
  const mirror = document.createElement('div')
  const style = getComputedStyle(field)
  Object.assign(mirror.style, {
    position: 'fixed',
    top: '0',
    left: '0',
    visibility: 'hidden',
    pointerEvents: 'none',
    boxSizing: 'border-box',
    width: field.clientWidth + 'px',
    padding: style.padding,
    font: style.font,
    lineHeight: style.lineHeight,
    letterSpacing: style.letterSpacing,
    wordSpacing: style.wordSpacing,
    whiteSpace: style.whiteSpace,
    wordBreak: style.wordBreak,
    overflowWrap: style.overflowWrap,
    tabSize: style.tabSize,
  })
  const marker = document.createElement('span')
  marker.textContent = field.value.slice(index, index + 1)
  mirror.append(field.value.slice(0, index), marker, field.value.slice(index + 1))
  document.body.append(mirror)
  const y = marker.getBoundingClientRect().top - mirror.getBoundingClientRect().top
  mirror.remove()
  return y
}

export function selectText(field: HTMLTextAreaElement, start: number, end: number) {
  field.focus({ preventScroll: true })
  field.setSelectionRange(start, end)
  if (field.scrollHeight > field.clientHeight) {
    field.scrollTop = Math.max(0, lineTop(field, start) - field.clientHeight / 2)
  }
  field.scrollIntoView({ block: 'nearest', inline: 'nearest' })
}
