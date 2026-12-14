import { computed, onBeforeUnmount, onMounted, ref, shallowReactive, type Ref } from 'vue'

type Options = { zoom: number; fit: boolean; mode: string; page: number }
const gap = 12

export function usePageWidth(root: Ref<HTMLElement | undefined>, props: Options) {
  const width = ref(0)
  const pages = shallowReactive(new Map<number, number>())

  function measure(page: number, size: number) {
    pages.set(page, size)
  }
  const frame = new ResizeObserver(([entry]) => {
    width.value = Math.floor(entry.contentRect.width)
  })
  onMounted(() => {
    if (root.value) frame.observe(root.value)
  })
  onBeforeUnmount(() => frame.disconnect())

  function scale(page: number) {
    if (!props.fit || !width.value) return props.zoom
    const spread = props.mode === '双页'
    const space = spread ? (width.value - gap) / 2 : width.value
    const original = pages.get(page)
    // Widths are in the rotated PDF viewport, before device pixel scaling.
    return Math.min(3, Math.max(1, space) / (original ?? 595))
  }

  const current = computed(() => scale(props.page))
  return { scale, measure, width, current, gap }
}
