<script setup lang="ts">
import { ref, computed } from 'vue'
import { Database } from '@lucide/vue'
import type { Run } from '../../types/experiment'
import type { Series } from './models'
import { isSample } from '../../data/samples'
const props = defineProps<{ runs: Run[]; grouped: boolean }>()
const list = defineModel<Series[]>({ required: true })
const emit = defineEmits<{ toggle: [id: number] }>()
const search = ref('')
const choices = computed(() =>
  props.runs.filter((r) =>
    (r.name + ' ' + (r.dataset ?? '')).toLowerCase().includes(search.value.toLowerCase()),
  ),
)
function checked(id: number) {
  return list.value.some((s) => s.id === id)
}
function combine() {
  for (const item of list.value) item.group = 'Group A'
}
</script>
<template>
  <section class="panel plot-panel">
    <div class="section-head">
      <h2>
        <Database />
        选择实验
      </h2>
      <small>{{ list.length }} / 8</small>
    </div>
    <input
      v-if="runs.length > 6"
      v-model="search"
      type="search"
      aria-label="筛选实验"
      placeholder="搜索实验或数据集"
    />
    <div class="plot-options">
      <label v-for="r in choices" :key="r.id" class="plot-item">
        <input
          type="checkbox"
          :checked="checked(r.id)"
          :data-plot-run="r.id"
          :disabled="list.length >= 8 && !checked(r.id)"
          @change="emit('toggle', r.id)"
        />
        <span>
          {{ r.name }} · #{{ r.id }}
          <small v-if="isSample(r)">合成示例</small>
        </span>
      </label>
      <small v-if="!choices.length">没有匹配的实验</small>
    </div>
    <div v-if="list.length" class="plot-names">
      <p class="footnote">
        {{ grouped ? '相同组名合并统计，留空则单独显示。' : '图例名称可按需修改。' }}
      </p>
      <button
        v-if="grouped && list.length > 1 && list.every((item) => !item.group)"
        class="btn"
        id="plot-combine"
        @click="combine"
      >
        将所选实验设为同组
      </button>
      <label v-for="s in list" :key="s.id">
        #{{ s.id }}
        <input
          v-if="grouped"
          type="text"
          v-model="s.group"
          :data-plot-group="s.id"
          :aria-label="'实验 ' + s.id + ' 组名'"
          placeholder="输入组名"
          maxlength="80"
        />
        <input
          v-else
          type="text"
          v-model="s.label"
          :aria-label="'实验 ' + s.id + ' 图例名称'"
          :placeholder="runs.find((r) => r.id === s.id)?.name"
          maxlength="80"
        />
      </label>
    </div>
  </section>
</template>
