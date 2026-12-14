<script setup lang="ts">
import { ScanEye } from '@lucide/vue'
import AttachForm from './AttachForm.vue'
import ProcessInfo from './ProcessInfo.vue'
import ReadLog from './ReadLog.vue'
import { useWatches } from './useWatches'
import { endStates } from './types'

const props = defineProps<{ serverId: number }>()
const {
  items,
  current,
  history,
  output,
  chunk,
  busy,
  error,
  automatic,
  adding,
  toggle,
  addMode,
  attach,
  refresh,
  remove,
  choose,
} = useWatches(props.serverId)
</script>

<template>
  <details class="panel watch" @toggle="toggle(($event.target as HTMLDetailsElement).open)">
    <summary>
      <ScanEye />
      接入外部训练 · 只读
    </summary>
    <div class="stack content" :aria-busy="busy">
      <p v-if="error" role="alert" class="notice error">{{ error }}</p>
      <AttachForm
        v-if="adding"
        :busy="busy"
        :cancelable="!!items.length"
        @attach="attach"
        @cancel="addMode(false)"
      />
      <template v-else-if="current">
        <div class="tools-row watch-controls">
          <select
            aria-label="选择外部训练"
            :value="current.id"
            :disabled="busy"
            @change="choose(Number(($event.target as HTMLSelectElement).value))"
          >
            <option v-for="item in items" :key="item.id" :value="item.id">
              {{ item.name }} · PID {{ item.pid }}
            </option>
          </select>
          <button class="btn" :disabled="busy" @click="addMode(true)">接入另一个进程</button>
          <button class="btn" :disabled="busy" @click="remove">移除观察</button>
        </div>
        <ProcessInfo :record="current" :history="history" />
        <div v-if="!endStates.includes(current.latest.state)" class="tools-row">
          <button class="btn primary" :disabled="busy" @click="refresh">
            {{ current.log_path ? '核对状态与日志' : '核对进程状态' }}
          </button>
          <label v-if="['observed', 'disconnected'].includes(current.latest.state)" class="auto">
            <input type="checkbox" v-model="automatic" />
            每 10 秒跟踪此进程
          </label>
        </div>
        <ReadLog
          v-if="current.log_path"
          :key="current.id"
          :record="current"
          :chunk="chunk"
          :output="output"
        />
      </template>
      <small v-if="busy" role="status">正在读取…</small>
    </div>
  </details>
</template>

<style scoped>
.content {
  margin-top: 16px;
  min-width: 0;
}
.watch select {
  max-width: min(100%, 24rem);
}
@media (max-width: 540px) {
  .watch-controls {
    display: grid;
    grid-template-columns: 1fr 1fr;
  }
  .watch-controls select {
    grid-column: 1/-1;
    width: 100%;
  }
  .watch-controls button {
    padding-inline: 6px;
  }
}
</style>
