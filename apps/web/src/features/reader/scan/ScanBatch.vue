<script setup lang="ts">
import { computed } from 'vue'
import { useScanBatch, type Scope } from './useScanBatch'

const props = defineProps<Scope>()
defineEmits<{ jump: [page: number] }>()
const {
  start,
  end,
  next,
  state,
  progress,
  problem,
  saved,
  skipped,
  notices,
  total,
  valid,
  running,
  run,
  clear,
} = useScanBatch(props)
const done = computed(() => next.value - start.value)
const locked = computed(() => running.value || state.value === 'paused')
</script>

<template>
  <details class="scan-batch">
    <summary>批量识别扫描页</summary>
    <div class="rf-stack">
      <small>在本机逐页识别中英文。跳过有文字层的页面和已保存的识别结果。</small>
      <div class="rf-actions page-range">
        <label>
          从第
          <input
            v-model.number="start"
            aria-label="识别起始页"
            type="number"
            min="1"
            :max="doc.numPages"
            :disabled="locked"
            @input="clear"
          />
        </label>
        <label>
          到第
          <input
            v-model.number="end"
            aria-label="识别结束页"
            type="number"
            min="1"
            :max="doc.numPages"
            :disabled="locked"
            @input="clear"
          />
          页
        </label>
      </div>
      <small v-if="!valid" role="alert">请输入 1 至 {{ doc.numPages }} 之间的起止页码。</small>
      <template v-if="state !== 'idle'">
        <progress aria-label="扫描页处理进度" :max="total" :value="done" />
        <small v-if="running">第 {{ Math.min(next, end) }} 页 · {{ progress }}</small>
        <small role="status">
          {{ state === 'done' ? '识别完成' : state === 'paused' ? '已暂停' : '已检查' }}
          {{ done }} / {{ total }} 页 · 保存 {{ saved }} 页 · 跳过 {{ skipped }} 页
        </small>
        <small v-if="problem" class="notice warning" role="alert">{{ problem }}</small>
        <details v-if="notices.length">
          <summary>待核对 {{ notices.length }} 页</summary>
          <button
            v-for="item in notices"
            :key="item.page"
            class="text-button"
            @click="$emit('jump', item.page)"
          >
            第 {{ item.page }} 页 · {{ item.message }}
          </button>
        </details>
      </template>
      <div class="rf-actions">
        <button
          v-if="running"
          class="btn"
          :disabled="state === 'pausing'"
          @click="state = 'pausing'"
        >
          {{ state === 'pausing' ? '本页完成后暂停…' : '暂停识别' }}
        </button>
        <button v-else class="btn" :disabled="!valid || scanning" @click="run">
          {{ state === 'paused' ? '继续识别' : '开始识别' }}
        </button>
        <button v-if="state === 'paused'" class="text-button" @click="clear">结束本轮</button>
      </div>
    </div>
  </details>
</template>

<style scoped>
.scan-batch {
  border-block: 1px solid var(--edge);
  padding: 0.65rem 0;
}
.scan-batch summary {
  cursor: pointer;
  font-size: 0.875rem;
  font-weight: 600;
}
.scan-batch .rf-stack {
  margin-top: 0.7rem;
  gap: 0.55rem;
}
.scan-batch progress {
  width: 100%;
}
.page-range label {
  display: flex;
  gap: 0.3rem;
  align-items: center;
  font-size: 0.81rem;
}
.page-range input {
  width: 4.6rem;
  padding: 0.3rem;
  font-variant-numeric: tabular-nums;
}
.scan-batch details button {
  display: block;
  margin-top: 0.4rem;
  text-align: left;
}
</style>
