<script setup lang="ts">
import { intervals, type Style } from './models'
const mode = defineModel<Style['interval']>({ required: true })
const labels = { sd: 'SD', sem: 'SEM', ci95: '95% CI', none: '仅均值' }
const hints = {
  sd: '描述重复实验的离散程度，分母为 n − 1。',
  sem: '样本标准差除以 √n，反映均值估计的精度。',
  ci95: '按每个统计点的有效数 n，使用自由度 n − 1 的双侧 t 区间。',
  none: '只显示均值，不绘制阴影或误差线。',
}
</script>
<template>
  <div class="band-options">
    <div class="segment" role="group" aria-label="误差范围">
      <button
        v-for="(text, key) in labels"
        :key="key"
        type="button"
        :aria-label="intervals[key]"
        :title="intervals[key]"
        :aria-pressed="mode === key"
        :data-interval="key"
        @click="mode = key"
      >
        {{ text }}
      </button>
    </div>
    <div aria-live="polite" class="description">
      <strong>{{ intervals[mode] }}</strong>
      <small>{{ hints[mode] }}</small>
    </div>
  </div>
</template>
<style scoped>
.band-options {
  display: grid;
  gap: 10px;
}
.segment {
  display: grid;
  grid-template-columns: 0.8fr 0.9fr 1.2fr 1.1fr;
}
.segment button {
  font-size: 13px;
  padding: 8px 1px;
  white-space: nowrap;
}
.description {
  border-left: 3px solid var(--blue);
  padding: 2px 0 2px 10px;
  line-height: 1.55;
}
.description small {
  display: block;
  color: var(--body);
  margin-top: 2px;
  font-size: 13px;
}
</style>
