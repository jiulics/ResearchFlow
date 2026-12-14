<script setup lang="ts">
import { ChevronLeft, ChevronRight, Minus, Plus, MoveHorizontal } from '@lucide/vue'

const props = defineProps<{ page: number; pages: number; scale: number }>()
const emit = defineEmits<{ jump: [number] }>()
const mode = defineModel<string>('mode', { required: true })
const fit = defineModel<boolean>('fit', { required: true })
const zoom = defineModel<number>('zoom', { required: true })

function setZoom(value: number) {
  fit.value = false
  zoom.value = Math.min(3, Math.max(0.125, value))
}

function turn(event: Event) {
  const input = event.target as HTMLInputElement
  const page = input.valueAsNumber
  if (Number.isInteger(page) && page >= 1 && page <= props.pages) emit('jump', page)
  else input.value = String(props.page)
}

function changeLayout(event: Event) {
  if ((event.target as HTMLSelectElement).value === '双页') fit.value = true
}
</script>
<template>
  <div class="reader-group" role="group" aria-label="翻页">
    <button class="icon" aria-label="上一页" :disabled="page === 1" @click="emit('jump', page - 1)">
      <ChevronLeft />
    </button>
    <input type="number" aria-label="页码" min="1" :max="pages" :value="page" @change="turn" />
    / {{ pages }}
    <button
      class="icon"
      aria-label="下一页"
      :disabled="page === pages"
      @click="emit('jump', page + 1)"
    >
      <ChevronRight />
    </button>
  </div>
  <div class="reader-group" role="group" aria-label="页面缩放">
    <button
      class="icon"
      aria-label="缩小"
      :disabled="scale <= 0.125"
      @click="setZoom(scale - 0.125)"
    >
      <Minus />
    </button>
    <button class="btn reset-zoom" title="恢复原始大小" @click="setZoom(1)">
      {{ Math.round(scale * 100) }}%
    </button>
    <button class="icon" aria-label="放大" :disabled="scale >= 3" @click="setZoom(scale + 0.125)">
      <Plus />
    </button>
    <button
      class="icon"
      :aria-pressed="fit"
      aria-label="适合宽度"
      title="适合宽度"
      @click="fit ? setZoom(1) : (fit = true)"
    >
      <MoveHorizontal />
    </button>
  </div>
  <select class="btn" aria-label="阅读模式" v-model="mode" @change="changeLayout">
    <option>单页</option>
    <option>双页</option>
    <option>连续</option>
  </select>
</template>
<style scoped>
.reader-group {
  display: inline-flex;
  gap: 4px;
  align-items: center;
  white-space: nowrap;
}

.reset-zoom {
  min-width: 3.8rem;
  font-variant-numeric: tabular-nums;
}
.icon[aria-pressed='true'] {
  color: var(--blue);
  background: var(--soft);
  box-shadow: inset 0 0 0 1px currentColor;
}
@media (max-width: 440px) {
  .reader-group {
    gap: 2px;
    font-size: 12px;
  }
  .reader-group .icon {
    width: 31px;
    min-width: 31px;
  }
  .reader-group input {
    width: 50px;
    padding: 4px;
  }
  .reader-group .reset-zoom {
    min-width: 48px;
    padding-inline: 5px;
  }
}
</style>
