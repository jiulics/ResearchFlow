<script setup lang="ts">
import { computed } from 'vue'
import { labels, type Preview } from './preview'

const props = defineProps<{ preview: Preview }>()
const kinds = Object.keys(labels) as (keyof typeof labels)[]
const rows = computed(() =>
  kinds.map((key) => ({ label: labels[key], ...props.preview.counts[key] })),
)
const trashed = computed(() =>
  rows.value
    .filter((row) => row.trashed)
    .map((row) => row.label + ' ' + row.trashed)
    .join('、'),
)
</script>

<template>
  <div class="tag-impact">
    <p>
      将
      <i class="color-dot" :style="{ backgroundColor: preview.source.color }"></i>
      <strong>{{ preview.source.name }}</strong>
      合并到
      <i class="color-dot" :style="{ backgroundColor: preview.target.color }"></i>
      <strong>{{ preview.target.name }}</strong>
    </p>
    <table aria-label="标签合并预览">
      <thead>
        <tr>
          <th scope="col">资料</th>
          <th scope="col">来源</th>
          <th scope="col">目标</th>
          <th scope="col">重复</th>
          <th scope="col">合并后</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="row.label">
          <th scope="row">{{ row.label }}</th>
          <td>{{ row.source }}</td>
          <td>{{ row.target }}</td>
          <td>{{ row.overlap }}</td>
          <td>{{ row.merged }}</td>
        </tr>
      </tbody>
    </table>
    <p v-if="trashed" class="footnote">来源中含回收站资料（{{ trashed }}），恢复后沿用目标标签。</p>
    <p v-if="preview.counts.collections.overlap" class="footnote">
      同时要求这两个标签的收藏夹，合并后只要求目标标签。
    </p>
    <p class="footnote">
      重复关联只保留一次。来源标签会移除，目标的名称和颜色保留。旧版本原文不变，合并无法直接撤销。
    </p>
  </div>
</template>

<style scoped>
.tag-impact {
  display: grid;
  gap: 10px;
  min-width: 0;
  line-height: 1.6;
  font-size: 14px;
}
.color-dot {
  margin-right: 5px;
}
table {
  width: 100%;
  table-layout: fixed;
  border-collapse: collapse;
  font-size: 13px;
  font-variant-numeric: tabular-nums;
}
th,
td {
  text-align: right;
  padding: 5px 7px;
  border-bottom: 1px solid var(--edge);
}
th:first-child {
  width: 28%;
  text-align: left;
}
thead {
  background: var(--soft);
  color: var(--muted);
}
td:last-child {
  font-weight: 600;
  color: var(--blue);
}
@media (max-width: 480px) {
  th,
  td {
    padding-inline: 2px;
  }
  table {
    font-size: 12px;
  }
}
</style>
