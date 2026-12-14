<script setup lang="ts">
import { Database, FlaskConical, Trash2 } from '@lucide/vue'
import { isSample, containsAllSamples } from '../data/samples'
import type { Run } from '../types/experiment'

defineProps<{ runs: Run[]; ids: number[]; busy: boolean }>()
const emit = defineEmits<{ toggle: [run: Run]; requestDelete: [run: Run]; loadSamples: [] }>()
</script>

<template>
  <aside class="panel library">
    <div class="library-title">
      <Database />
      <h2>实验记录</h2>
      <span>{{ runs.length }}</span>
    </div>
    <p class="footnote">可同时对比两次实验。新选择会替换最早选中的实验。</p>
    <ul>
      <li v-for="run in runs" :key="run.id" :class="{ chosen: ids.includes(run.id) }">
        <label>
          <input
            type="checkbox"
            :data-run-id="run.id"
            :checked="ids.includes(run.id)"
            :disabled="busy"
            @change="emit('toggle', run)"
          />
          <span class="run-text">
            <strong :title="run.name">{{ run.name }}</strong>
            <span class="run-meta">
              #{{ run.id }} · {{ run.row_count }} 轮
              <span v-if="isSample(run)" class="sample">合成示例</span>
            </span>
            <span class="run-dataset">{{ run.dataset ?? '未填写数据集' }}</span>
          </span>
        </label>
        <button
          :data-remove-id="run.id"
          class="icon trash"
          :disabled="busy"
          :aria-label="'删除 ' + run.name"
          title="删除实验"
          @click="emit('requestDelete', run)"
        >
          <Trash2 />
        </button>
      </li>
    </ul>
    <button
      v-if="!containsAllSamples(runs)"
      id="load-samples"
      class="text-button"
      :disabled="busy"
      @click="emit('loadSamples')"
    >
      <FlaskConical />
      载入合成示例
    </button>
  </aside>
</template>
