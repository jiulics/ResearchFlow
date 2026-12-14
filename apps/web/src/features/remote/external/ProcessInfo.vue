<script setup lang="ts">
import { computed } from 'vue'
import { metric, rss, status, type Snapshot, type Watch } from './types'

const props = defineProps<{ record: Watch; history: Snapshot[] }>()
const sample = computed(() => props.record.latest)
const at = (value: string) => new Date(value).toLocaleString()
</script>

<template>
  <div class="stack observation">
    <div class="section-head">
      <strong role="status">PID {{ record.pid }} · {{ status(sample) }}</strong>
      <small>上次记录 {{ at(sample.sampled_at) }}</small>
    </div>
    <template v-if="sample.state === 'observed'">
      <div class="tools-row summary">
        <span>
          CPU
          <b>{{ metric(sample.cpu, '%') }}</b>
        </span>
        <span>
          常驻内存
          <b>{{ rss(sample) }}</b>
        </span>
        <span>
          线程
          <b>{{ sample.threads }}</b>
        </span>
      </div>
      <div v-if="sample.gpus?.length" class="stack">
        <span v-for="(gpu, index) in sample.gpus" :key="index">
          {{ gpu.uuid }} · 进程显存 {{ metric(gpu.used_mib, ' MiB') }}
        </span>
      </div>
      <small v-else>
        {{
          sample.gpus ? '采样时未匹配到此 PID 的 GPU 计算记录。' : '无法核实此 PID 的 GPU 关联。'
        }}
      </small>
      <small>CPU 以单核为 100%，仅统计当前 PID。</small>
    </template>
    <details v-if="history.length">
      <summary>观察历史 · {{ history.length }} 次</summary>
      <div class="records">
        <article v-for="(entry, i) in history.slice().reverse()" :key="i">
          <span>{{ at(entry.sampled_at) }} · {{ status(entry) }}</span>
          <small v-if="entry.state === 'observed'">
            CPU {{ metric(entry.cpu, '%') }} · 常驻内存 {{ rss(entry) }} · {{ entry.threads }} 线程
          </small>
          <small v-for="(gpu, index) in entry.gpus || []" :key="index">
            {{ gpu.uuid }} · {{ metric(gpu.used_mib, ' MiB') }}
          </small>
        </article>
      </div>
    </details>
  </div>
</template>

<style scoped>
.observation {
  font-size: 14px;
  overflow-wrap: anywhere;
  gap: 10px;
}
.summary {
  background: var(--soft);
  border-radius: 10px;
  padding: 12px 16px;
  gap: 24px;
}
.records {
  max-height: 225px;
  overflow: auto;
}
.records article {
  padding: 10px 0;
  border-bottom: 1px solid var(--edge);
}
</style>
