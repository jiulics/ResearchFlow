<script setup lang="ts">
import type { Run } from '../../types/experiment'
import type { Preview } from './models'
import SampleFields from './SampleFields.vue'

defineProps<{ rows: Preview['statistics']; runs: Run[] }>()
</script>

<template>
  <details class="plot-conditions">
    <summary>核对统计样本</summary>
    <section v-for="(row, index) in rows" :key="index">
      <h3>{{ row.label }} · 纳入 {{ row.n }} / {{ row.members.length }} 次训练</h3>
      <p v-for="reason in row.reasons" :key="reason">{{ reason }}</p>
      <div class="condition-grid">
        <article v-for="member in row.members" :key="member.id">
          <strong>{{ runs.find((run) => run.id === member.id)?.name ?? '#' + member.id }}</strong>
          <small v-if="member.included === false">本次无有效值，未纳入</small>
          <small v-else-if="member.step != null">取值轮次 {{ member.step }}</small>
          <dl>
            <SampleFields :sample="member" />
          </dl>
        </article>
      </div>
    </section>
  </details>
</template>

<style scoped>
.plot-conditions {
  margin-block: 12px;
  font-size: 13px;
}
summary {
  cursor: pointer;
  font-weight: 600;
  color: var(--blue);
  padding-block: 6px;
}
h3 {
  font-size: 14px;
  margin: 12px 0 6px;
}
p {
  margin: 0 0 4px;
  line-height: 1.6;
}
.condition-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(205px, 100%), 1fr));
  gap: 8px;
  margin-top: 8px;
}
article {
  background: var(--soft);
  border-radius: 10px;
  padding: 12px;
  min-width: 0;
  overflow-wrap: anywhere;
}
small {
  margin-top: 4px;
  display: block;
}
dl {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 6px 12px;
  margin: 12px 0 0;
}
dl :deep(dt) {
  opacity: 0.72;
}
dl :deep(dd) {
  margin: 0;
  text-align: right;
  font-variant-numeric: tabular-nums;
}
</style>
