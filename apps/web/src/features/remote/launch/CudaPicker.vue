<script setup lang="ts">
import { ref, watch } from 'vue'
import { planCuda, type CudaMode, type CudaPlan } from './cuda'
import CudaSummary from './CudaSummary.vue'

defineProps<{ args: string[] }>()
const plan = defineModel<CudaPlan>({ required: true })
const mode = ref<CudaMode>('inherit')
const order = ref('')
watch([mode, order], ([value, ids]) => {
  plan.value = planCuda(value, ids)
})
</script>

<template>
  <div class="cuda-picker" :class="{ ordered: mode === 'ordered' }">
    <label>
      CUDA 可见设备
      <select v-model="mode">
        <option value="inherit">沿用远端用户服务设置</option>
        <option value="ordered">指定设备顺序</option>
        <option value="hidden">隐藏全部 CUDA 设备</option>
      </select>
    </label>
    <label v-if="mode === 'ordered'">
      设备编号（用逗号分隔）
      <input
        v-model="order"
        required
        placeholder="例如 2,0"
        autocomplete="off"
        :aria-invalid="!!plan.error"
        aria-describedby="cuda-plan"
      />
    </label>
    <div v-if="mode !== 'inherit' || plan.error" id="cuda-plan">
      <small v-if="plan.error" role="alert" class="notice error">{{ plan.error }}</small>
      <CudaSummary v-else :devices="plan.devices" :args="args" />
    </div>
  </div>
</template>

<style scoped>
.cuda-picker {
  display: grid;
  gap: 10px 12px;
  grid-template-columns: minmax(0, 1fr);
}
@media (min-width: 660px) {
  .cuda-picker.ordered {
    grid-template-columns: minmax(200px, 1fr) minmax(0, 2fr);
  }
}
#cuda-plan {
  grid-column: 1/-1;
  min-width: 0;
}
</style>
