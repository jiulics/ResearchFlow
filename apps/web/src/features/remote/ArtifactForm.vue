<script setup lang="ts">
import { ref } from 'vue'
import { send } from '../shared'
import { errorText } from '../../api/http'
const props = defineProps<{ serverId: number; jobId: string }>()
const path = ref('results.csv')
const dataset = ref('')
const evaluation = ref('')
const seed = ref<number | string>('')
const busy = ref(false),
  failure = ref(''),
  run = ref<number>()
async function collect() {
  busy.value = true
  failure.value = ''
  run.value = undefined
  try {
    const result = await send<{ id: number }>(
      '/servers/' + props.serverId + '/jobs/' + props.jobId + '/results',
      {
        path: path.value,
        dataset: dataset.value || null,
        evaluation: evaluation.value || null,
        seed: seed.value === '' ? null : Number(seed.value),
      },
    )
    run.value = result.id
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
      <div class="field-pair">
        <label>
          数据集
          <input v-model.trim="dataset" />
        </label>
        <label>
          训练种子
          <input type="number" min="0" step="1" v-model.number="seed" />
        </label>
      </div>
      <label>
        评估设置
        <input v-model.trim="evaluation" />
      </label>
      <div class="tools-row">
        <button class="btn" :disabled="busy">读取并导入实验</button>
        <RouterLink v-if="run" :to="'/experiments?run=' + run" class="text-button">
          打开实验 #{{ run }}
        </RouterLink>
      </div>
      <small>支持 CSV、JSONL 与 TensorBoard 日志。每次导入单独保留文件快照，最大 10 MiB。</small>
      <p class="notice error" v-if="failure">{{ failure }}</p>
    </form>
  </details>
</template>
