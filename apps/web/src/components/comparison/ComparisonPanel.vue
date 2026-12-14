<script setup lang="ts">
import { computed, defineAsyncComponent, ref } from 'vue'
import { ArrowRight, ChartLine, Download, Info, Layers } from '@lucide/vue'
import type { Detail } from '../../types/experiment'
import { comparisonWarning, displayValue } from '../../utils/comparison'
import RunMetadata from './RunMetadata.vue'
import EpochControls from './EpochControls.vue'
import SourceDialog from '../dialogs/SourceDialog.vue'

const TrainingChart = defineAsyncComponent(() => import('./TrainingChart.vue'))
const props = defineProps<{ active: Detail[]; busy: boolean; common: string[]; epochs: number[] }>()
const emit = defineEmits<{ download: [] }>()
const metric = defineModel<string>('metric', { required: true })
const epoch = defineModel<number>('epoch', { required: true })
const source = ref<InstanceType<typeof SourceDialog>>()

const warning = computed(() => comparisonWarning(props.active))
const rows = computed(() =>
  props.active.map((run) => new Map(run.rows.map((row) => [row.epoch, row]))),
)
const cards = computed(() =>
  props.active.map((run, i) => ({
    run,
    value: rows.value[i].get(epoch.value)?.values[metric.value],
  })),
)
const missing = computed(
  () =>
    props.active.some(
      (run) =>
        run.rows.length !== props.epochs.length ||
        run.rows.some((row) => row.values[metric.value] === null),
    ) || props.epochs.some((n, i) => i > 0 && n > props.epochs[i - 1] + 1),
)
</script>

<template>
  <section class="comparison">
    <div class="comparison-title">
      <h1>{{ active.length === 1 ? '实验详情' : '实验对比' }}</h1>
      <button
        id="export"
        class="btn"
        :disabled="busy || !metric"
        title="导出当前指标和实验元数据"
        @click="emit('download')"
      >
        <Download />
        导出 CSV
      </button>
    </div>
    <p v-if="warning" id="compare-warning" class="notice warning" role="status">
      <Info />
      {{ warning }}
    </p>
    <section v-if="!active.length" class="panel no-chart">
      <Layers />
      <h2>选择实验</h2>
      <p>勾选一条实验记录查看详情，或选择两条记录进行对比。</p>
    </section>
    <section v-else-if="!common.length" class="panel no-chart">
      <ChartLine />
      <h2>没有共同指标</h2>
      <p>两次实验的列名不同，请单独查看，或选择有同名指标的实验。</p>
    </section>
    <section v-else class="panel chart-panel">
      <div class="chart-head">
        <h2>
          <ChartLine />
          训练曲线
        </h2>
        <select id="metric" v-model="metric" aria-label="切换指标" :title="metric">
          <option v-for="m in common" :key="m" :value="m">{{ m }}</option>
        </select>
      </div>
      <div class="legend">
        <span v-for="run in active" :key="run.id">
          <i class="line"></i>
          <b :title="run.name">{{ run.name }}</b>
          <small>#{{ run.id }}</small>
        </span>
      </div>
      <TrainingChart
        :runs="active"
        :epochs="epochs"
        :epoch="epoch"
        :metric="metric"
        @pick="epoch = $event"
      />
      <EpochControls v-model="epoch" :epochs="epochs" />
      <p v-if="missing" class="footnote">
        <Info />
        曲线断点表示缺失值或未记录的轮次。
      </p>
      <div class="cards" aria-live="polite">
        <button
          v-for="{ run, value } in cards"
          :key="run.id"
          :data-source-id="run.id"
          class="value-card"
          :disabled="value === undefined"
          @click="source?.open(run, epoch, metric)"
        >
          <span>
            <small>{{ run.name }} · #{{ run.id }}</small>
            <strong>{{ displayValue(value) }}</strong>
          </span>
          <span v-if="value !== undefined" class="trace">
            查看来源
            <ArrowRight />
          </span>
        </button>
      </div>
    </section>
    <RunMetadata v-if="active.length" :active="active" />
  </section>
  <SourceDialog ref="source" />
</template>
