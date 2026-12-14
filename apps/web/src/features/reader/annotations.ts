import type { Mark } from './pdf'

export const colors: Record<string, string> = {
  '#ffe58f': '浅黄',
  '#8ef0c3': '薄荷',
  '#a8caff': '湖蓝',
  '#ffb0cd': '浅粉',
}
export const kinds: Record<string, string> = {
  highlight: '高亮',
  underline: '下划线',
  note: '笔记',
}

export function byPage(a: Mark, b: Mark) {
  if (a.page !== b.page) return a.page - b.page
  const y = (mark: Mark) => mark.rects[0]?.[1] ?? 1
  return y(a) - y(b) || a.id - b.id
}

export function inView(viewport: HTMLElement, mark: Mark) {
  const sheet = viewport.querySelector<HTMLElement>('[data-sheet="' + mark.page + '"]')
  const region = sheet?.querySelector<HTMLElement>('[data-annotation="' + mark.id + '"]')
  if (!region?.offsetHeight) return
  const target = region.getBoundingClientRect()
  const frame = viewport.getBoundingClientRect()
  viewport.scrollTo({
    top:
      viewport.scrollTop + target.top - frame.top + target.height / 2 - viewport.clientHeight * 0.4,
    left:
      viewport.scrollLeft + target.left - frame.left + target.width / 2 - viewport.clientWidth / 2,
  })
}
