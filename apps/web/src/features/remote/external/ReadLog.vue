<script setup lang="ts">
import { nextTick, onMounted, ref, watch } from 'vue'
import { endStates, type Chunk, type Watch } from './types'

const props = defineProps<{ record: Watch; output: string; chunk?: Chunk }>()
const panel = ref<HTMLPreElement>()
const messages = {
  rotated: '日志已轮转，显示新文件末尾。',
  rewritten: '日志内容已重写，重新读取末尾。',
  truncated: '日志已截短，重新读取末尾。',
  initial: '首次读取最多显示末尾 16 KiB。',
}
function scroll() {
  if (panel.value) panel.value.scrollTop = panel.value.scrollHeight
}
onMounted(scroll)
watch(
  () => props.output,
  () => {
    const node = panel.value
    if (
      node &&
      (props.chunk?.reset_reason || node.scrollHeight - node.scrollTop - node.clientHeight < 30)
    )
      void nextTick(scroll)
  },
)
</script>

<template>
  <div class="stack">
    <code>{{ record.log_path }}</code>
    <small v-if="record.latest.log_status === 'unreadable'">
      无法读取。请核对文件归属、权限和路径，目录与文件均须使用真实路径。
    </small>
    <small v-else-if="record.latest.log_status === 'missing'">
      指定日志尚未出现，稍后可再次核对。
    </small>
    <small v-else-if="!chunk && endStates.includes(record.latest.state)">
      本次观察已结束，日志正文未保存在本地。
    </small>
    <small v-else-if="!chunk">点击「核对状态与日志」读取末尾。</small>
    <small v-else-if="record.latest.state !== 'observed'">以下是上次核对时的日志。</small>
    <small
      v-else-if="chunk.reset_reason && (chunk.reset_reason !== 'initial' || chunk.cursor >= 16384)"
    >
      {{ messages[chunk.reset_reason] }}
    </small>
    <template v-if="chunk">
      <small>
        已读至 {{ chunk.cursor.toLocaleString() }} 字节{{ chunk.more ? ' · 尚有后续内容' : '' }}
      </small>
      <pre ref="panel" tabindex="0" aria-label="外部训练日志">{{ output || '日志暂为空' }}</pre>
    </template>
  </div>
</template>

<style scoped>
.stack {
  gap: 8px;
}
</style>
