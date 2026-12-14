<script setup lang="ts">
import { ref } from 'vue'
import ImportDialog from '../../components/dialogs/ImportDialog.vue'
import { Download, ChartSpline, Plus } from '@lucide/vue'
import { usePlot } from './usePlot'
import { formats, kinds, reduced, supportsIntervals } from './models'
import IntervalOptions from './IntervalOptions.vue'
import PlotHistory from './PlotHistory.vue'
import Appearance from './Appearance.vue'
import PublicationStyles from './PublicationStyles.vue'
import SeriesPicker from './SeriesPicker.vue'
import PlotResult from './PlotResult.vue'
import './plots.css'
const importer = ref<InstanceType<typeof ImportDialog>>()
const {
  imported,
  runs,
  series,
  style,
  metric,
  format,
  busy,
  saving,
  failure,
  saveError,
  preview,
  common,
  toggle,
  exportFile,
  restore,
  plot,
} = usePlot()
</script>
<template>
  <div class="page-heading">
    <h1>科研绘图</h1>
    <div class="page-actions">
      <button class="btn" id="plot-import" @click="importer?.open()">
        <Plus />
        导入数据
      </button>
      <PlotHistory :plot="plot" :ready="!!preview && !busy" :runs="runs" @restore="restore" />
      <select id="plot-format" v-model="format" aria-label="导出格式">
        <option v-for="f in formats" :key="f" :value="f">{{ f.toUpperCase() }}</option>
      </select>
      <select v-if="format === 'png' || format === 'tiff'" v-model="style.dpi" aria-label="分辨率">
        <option v-for="n in [96, 150, 300, 600]" :key="n" :value="n">{{ n }} DPI</option>
      </select>
      <button
        id="plot-export"
        class="btn primary"
        :disabled="!preview || busy || saving"
        @click="exportFile"
      >
        <Download />
        {{ saving ? '导出中…' : '导出' }}
      </button>
    </div>
  </div>
  <p v-if="saveError || failure" role="alert" class="notice error page-message">
    {{ saveError || failure }}
  </p>
  <div v-if="!runs.length" class="panel empty">
    <ChartSpline />
    从实验记录开始绘图。
    <RouterLink class="text-button" to="/experiments">前往实验中心</RouterLink>
  </div>
  <div v-else class="plot-layout">
    <aside class="stack">
      <section class="panel plot-panel">
        <div class="segment plot-kinds">
          <button
            v-for="(name, key) in kinds"
            :key="key"
            :aria-pressed="style.kind === key"
            @click="style.kind = key"
          >
            {{ name }}
          </button>
        </div>
        <label>
          共同指标
          <select id="plot-metric" v-model="metric" :disabled="!common.length">
            <option v-for="m in common" :key="m" :value="m">{{ m }}</option>
          </select>
        </label>
        <label v-if="reduced(style.kind)">
          取值规则
          <select id="plot-summary" v-model="style.summary">
            <option value="last">最后有效值</option>
            <option value="epoch">指定轮次</option>
            <option value="mean">全程均值</option>
            <option value="max">最大值</option>
            <option value="min">最小值</option>
          </select>
        </label>
        <label v-if="reduced(style.kind) && style.summary === 'epoch'">
          Epoch / Step
          <input type="number" min="0" step="1" v-model.number="style.epoch" />
        </label>
        <label class="plot-item">
          <input type="checkbox" id="plot-grouped" v-model="style.grouped" />
          按组统计重复实验
        </label>
        <IntervalOptions
          v-if="style.grouped && supportsIntervals(style.kind)"
          v-model="style.interval"
        />
        <label class="plot-item">
          <input type="checkbox" id="plot-normalize" v-model="style.normalize" />
          按实验进行 Min–Max 归一化
        </label>
        <label>
          滑动平均窗口
          <input
            type="number"
            min="1"
            max="101"
            id="plot-smoothing"
            v-model.number="style.smoothing"
          />
        </label>
        <small class="footnote">窗口为 1 时关闭平滑。缺失或轮次间断时重新计算窗口。</small>
      </section>
      <SeriesPicker v-model="series" :runs="runs" :grouped="style.grouped" @toggle="toggle" />
      <PublicationStyles v-model="style" />
      <Appearance v-model="style" />
    </aside>
    <div class="plot-view">
      <PlotResult v-if="preview" :plot="plot" :runs="runs" :result="preview" />
      <p v-else class="panel empty" role="status">
        <ChartSpline />
        {{
          busy
            ? '正在生成图表…'
            : failure
              ? '请检查绘图参数'
              : series.length
                ? '所选实验没有共同指标'
                : '请选择一至八次实验'
        }}
      </p>
    </div>
  </div>
  <ImportDialog ref="importer" @imported="imported" />
</template>
