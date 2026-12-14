<script setup lang="ts">
import { nextTick, onMounted, ref, watch } from 'vue'
import type { LogView } from './follow'

const props = defineProps<{ output: LogView; following: boolean; done: boolean }>()
const emit = defineEmits<{ toggle: [] }>()
const panel = ref<HTMLPreElement>()

function scrollToEnd() {
  const element = panel.value
  if (element) element.scrollTop = element.scrollHeight
}
watch(
  () => props.output.log,
  () => {
    const element = panel.value
    if (element && element.scrollHeight - element.clientHeight - element.scrollTop < 30)
      void nextTick(scrollToEnd)
  },
)
onMounted(scrollToEnd)
</script>
<template>
  <div class="section-head">
    <small>
      训练日志 · 已读到第 {{ output.cursor.toLocaleString() }} 字节
      <template v-if="output.more">· 还有新内容</template>
    </small>
    <label v-if="!done || output.more || output.waiting" class="auto">
      <input type="checkbox" :checked="following" @change="emit('toggle')" />
      每 10 秒跟踪状态与日志
    </label>
  </div>
  <p v-if="output.waiting" class="notice warning" role="status">
    {{ following ? '保留上次进度，等待重新连接。' : '上次读取未完成，再次读取可从当前位置继续。' }}
  </p>
  <pre ref="panel" tabindex="0" aria-label="训练日志">{{ output.log || '暂无日志' }}</pre>
</template>
