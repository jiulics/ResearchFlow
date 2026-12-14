<script setup lang="ts">
import { ref } from 'vue'
import { ChevronLeft, ChevronRight, ChevronDown, RefreshCw, ListChecks } from '@lucide/vue'
import { filters, states, useReview, type ReviewProps } from './pageReview'
import './review.css'

const props = defineProps<ReviewProps>()
const emit = defineEmits<{ jump: [page: number, scan: boolean]; fill: []; refresh: [] }>()
const panel = ref<HTMLDetailsElement>()
const { expanded, working, filter, counts, filtered, visibleRows, offset, size } = useReview(props)
function toggle() {
  expanded.value = !!panel.value?.open
  if (expanded.value) emit('refresh')
}
function openPage(number: number) {
  if (panel.value) panel.value.open = false
  const hasTranslation = props.rows.some((row) => row.page === number && !row.source_changed)
  const scan = !hasTranslation && props.rejected.some((item) => item.page === number && item.scan)
  emit('jump', number, scan)
}
</script>
<template>
  <details ref="panel" class="translation-review" @toggle="toggle">
    <summary>
      <ListChecks />
      全文核对
      <span>{{ rows.length }} / {{ pages }} 页已译</span>
      <ChevronDown />
    </summary>
    <div v-if="expanded" class="review-content">
      <div class="review-title">
        <span>{{ working ? '正在核对已保存译文…' : '按已保存译文核对' }}</span>
        <button
          class="text-button"
          type="button"
          aria-label="刷新全文核对"
          @click="emit('refresh')"
        >
          <RefreshCw />
          刷新
        </button>
      </div>
      <div class="review-filters" role="group" aria-label="核对范围">
        <button
          v-for="key in filters"
          :key="key"
          :aria-pressed="filter === key"
          @click="filter = key"
        >
          {{ states[key] }} {{ counts[key] }}
        </button>
      </div>
      <div :aria-busy="working" class="review-pages">
        <button
          v-for="entry of visibleRows"
          :key="entry.page"
          :aria-current="entry.page === page ? 'page' : undefined"
          @click="openPage(entry.page)"
        >
          <span>
            第 {{ entry.page }} 页
            <strong :class="entry.state">{{ states[entry.state] }}</strong>
          </span>
          <small>{{ entry.hint }}</small>
        </button>
        <small v-if="!visibleRows.length && !working">这个范围内没有页面。</small>
      </div>
      <div v-if="filtered.length > size" class="review-page-nav">
        <button
          class="btn"
          :disabled="offset === 0"
          aria-label="上一组核对页"
          @click="offset -= size"
        >
          <ChevronLeft />
        </button>
        <span>
          {{ offset + 1 }}–{{ Math.min(offset + size, filtered.length) }} / {{ filtered.length }}
        </span>
        <button
          class="btn"
          :disabled="offset + size >= filtered.length"
          aria-label="下一组核对页"
          @click="offset += size"
        >
          <ChevronRight />
        </button>
      </div>
      <template v-if="counts.missing + counts.changed">
        <button class="btn" :disabled="disabled || working" @click="emit('fill')">
          逐段补译缺页
        </button>
        <small>仅将未译页和原文更新页交给所选模型，保留其他页的译文。扫描页请先识别文字。</small>
      </template>
    </div>
  </details>
</template>
