<script setup lang="ts">
import { ref } from 'vue'
import { send } from '../shared'
import { errorText } from '../../api/http'
import ArtifactFields from './ArtifactFields.vue'
import type { JobResult } from './types'
const props = defineProps<{ serverId: number; jobId: string }>()
const emit = defineEmits<{ archived: [result: JobResult] }>()
const path = ref('results.csv')
const fields = ref<InstanceType<typeof ArtifactFields>>()
const busy = ref(false),
  failure = ref(''),
  run = ref<number>()
async function collect() {
  busy.value = true
  failure.value = ''
  run.value = undefined
  try {
    const selected = path.value
    const result = await send<{ id: number; sha256: string }>(
      '/servers/' + props.serverId + '/jobs/' + props.jobId + '/results',
      {
        path: selected,
        ...fields.value?.values(),
      },
    )
    run.value = result.id
    emit('archived', { run_id: result.id, relative_path: selected, sha256: result.sha256 })
  } catch (e) {
    failure.value = errorText(e)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <details>
    <summary>导入训练结果</summary>
    <form class="stack" @submit.prevent="collect">
      <label>
        任务目录内的日志路径
        <input v-model.trim="path" required placeholder="例如 runs/detect/train/results.csv" />
      </label>
      <ArtifactFields ref="fields" />
      <div class="tools-row">
        <button class="btn" :disabled="busy">读取并导入实验</button>
        <RouterLink v-if="run" :to="'/experiments?run=' + run" class="text-button">
          打开实验 #{{ run }}
        </RouterLink>
      </div>
      <small>
        支持 CSV、XLSX、JSONL、NDJSON 和 TensorBoard。每次从远端读取完整文件，最大 10 MiB。
      </small>
      <p class="notice error" v-if="failure">{{ failure }}</p>
    </form>
  </details>
</template>
