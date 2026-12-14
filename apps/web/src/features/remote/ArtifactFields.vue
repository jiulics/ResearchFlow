<script setup lang="ts">
import { ref } from 'vue'
const dataset = ref('')
const evaluation = ref('')
const seed = ref<number | string>('')
defineExpose({
  values: () => ({
    dataset: dataset.value || null,
    evaluation: evaluation.value || null,
    seed: seed.value === '' ? null : Number(seed.value),
  }),
})
</script>

<template>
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
</template>
