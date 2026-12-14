<script setup lang="ts">
import SourceDialog from '../../components/dialogs/SourceDialog.vue'
import { computed, ref } from 'vue'
import { ArrowUpRight } from '@lucide/vue'
import type { Analysis } from './types'

const props = defineProps<{ item: Analysis }>()
const detail = ref<InstanceType<typeof SourceDialog>>()
function inspect(source: Analysis['evidence'][number]) {
  const reading = source.reading
  if (reading && reading.epoch !== null)
    detail.value?.open(
      { id: source.id, name: reading.name, sha256: reading.sha256 },
      reading.epoch,
      reading.metric,
    )
}
const rows = computed(() =>
  props.item.details.comparisons?.map((pair) => ({
    ...pair,
    observations: [pair.left, pair.right].map((ref) => ({
      ref,
      source: props.item.evidence[ref - 1]!,
    })),
  })),
)
</script>
<template>
  <section v-if="rows?.length" class="comparison" aria-label="最终轮对比">
    <article v-for="row in rows" :key="row.right" class="rf-card">
      <header>
        <span>最终轮差值 · [{{ row.left }}] − [{{ row.right }}]</span>
        <strong>{{ row.delta ?? '—' }}</strong>
      </header>
      <div class="readings">
        <div v-for="{ ref, source } in row.observations" :key="ref" class="result">
          <button
            :disabled="source.reading?.epoch == null"
            @click="inspect(source)"
            title="查看原始记录"
          >
            <span>
              [{{ ref }}] {{ source.reading?.name }}
              <ArrowUpRight aria-hidden="true" />
            </span>
            <b>{{ source.reading?.value ?? '缺失' }}</b>
            <small>{{ source.reading?.metric }}</small>
            <small v-if="source.reading && source.reading.epoch !== null">
              第 {{ source.reading.epoch }} 轮
              <template v-if="source.reading.line">· 记录 {{ source.reading.line }}</template>
              <template v-if="source.reading.column">· 位置 {{ source.reading.column }}</template>
            </small>
            <small v-else>未记录该指标</small>
          </button>
          <RouterLink :to="source.path">打开实验曲线 →</RouterLink>
        </div>
      </div>
      <p v-if="row.notes.length">{{ row.notes.join(' · ') }}</p>
    </article>
    <SourceDialog ref="detail" />
  </section>
</template>
<style scoped>
.comparison,
.readings {
  display: grid;
  gap: 10px;
}
.comparison .rf-card {
  background: var(--tint);
  font-variant-numeric: tabular-nums;
}
header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
}
strong {
  font-size: 24px;
  line-height: 1.3;
  color: var(--blue);
}
.readings {
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 185px), 1fr));
}
.result {
  display: grid;
  border-radius: 8px;
  background: var(--surface);
  padding: 12px;
  border: 1px solid var(--edge);
}
.result button {
  display: grid;
  background: transparent;
  color: var(--blue);
  text-align: left;
  line-height: 1.65;
  font-size: 14px;
  padding: 0;
  border: 0;
}
.result button:hover:not(:disabled) b {
  color: var(--blue);
  text-decoration: underline;
}
.result a {
  font-size: 12px;
  margin-top: 6px;
}
.result button span {
  font-weight: 600;
}
svg {
  width: 14px;
  height: 14px;
  vertical-align: middle;
}
b {
  font-size: 20px;
  color: var(--ink);
}
small {
  color: var(--body);
}
p {
  margin: 10px 0 0;
}
</style>
