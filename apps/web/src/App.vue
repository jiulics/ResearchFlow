<script setup lang="ts">
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import {
  ArrowRight, ChartLine, ChevronLeft, ChevronRight, Database, Download, FileText, FlaskConical,
  HardDrive, Info, Layers, LocateFixed, Plus, RefreshCw, Trash2, Upload, X,
} from '@lucide/vue'
import type { Run } from './api'
import { errorText } from './api'
import { isSample, samples } from './samples'
import { displayValue, useWorkspace } from './workspace'
import ImportDialog from './ImportDialog.vue'
import SourceDialog from './SourceDialog.vue'

const TrainingChart = defineAsyncComponent(() => import('./TrainingChart.vue'))
const {
  active, runs, ids, ready, busy, error, metric, epoch, common, warning, epochs, rows, index,
  toggle, imported, loadSamples, remove, download, reload,
} = useWorkspace()

const importer = ref<InstanceType<typeof ImportDialog>>()
const source = ref<InstanceType<typeof SourceDialog>>()
const deletion = ref<HTMLDialogElement>()
const pending = ref<Run>()
const deleting = ref(false)
const deleteError = ref('')
const jumpError = ref('')
const cards = computed(() => active.value.map((run, i) => ({
  run, value: rows.value[i].get(epoch.value)?.values[metric.value],
})))
const missing = computed(() =>
  rows.value.some(map => map.size !== epochs.value.length || Array.from(map.values()).some(row => row.values[metric.value] === null)) ||
  epochs.value.some((n, i) => i > 0 && n > epochs.value[i - 1] + 1))

// Only the two repository fixtures use this fixed column order, for the welcome illustration.
const previews = samples.map(sample => sample.csv.trim().split('\n').slice(1)
  .map((line, i) => (12 + i * 3.4).toFixed(1) + ',' + (153 - 183 * Number(line.split(',')[1])).toFixed(1)).join(' '))

function jump(event: Event) {
  const input = event.target as HTMLInputElement
  if (epochs.value.includes(input.valueAsNumber)) {
    epoch.value = input.valueAsNumber
    jumpError.value = ''
  } else {
    jumpError.value = '所选实验没有记录这一轮，请改用滑块选择已有轮次。'
    input.value = String(epoch.value)
  }
}
watch([epoch, ids], () => { jumpError.value = '' })

function askDelete(run: Run) {
  pending.value = run
  deleteError.value = ''
  deletion.value?.showModal()
}
async function confirmDelete() {
  if (!pending.value || deleting.value) return
  deleting.value = true
  try {
    await remove(pending.value)
    deletion.value?.close()
  } catch (e) {
    deleteError.value = errorText(e)
  } finally {
    deleting.value = false
  }
}
</script>

<template>
  <header>
    <div class="wrap app-bar">
      <div class="brand"><img src="./mark.svg" width="34" height="34" alt="">ResearchFlow<span>研流</span></div>
      <div class="storage"><HardDrive />本地工作台</div>
      <button class="icon" title="刷新实验列表" aria-label="刷新实验列表" :disabled="busy" @click="reload"><RefreshCw /></button>
      <button id="open-import" class="btn primary" :disabled="busy || !ready" @click="importer?.open()"><Plus />导入实验</button>
    </div>
  </header>
  <main class="wrap">
    <p v-if="error" class="notice error" role="alert">
      {{ error }}
      <button class="text-button" :disabled="busy" @click="reload">重试</button>
    </p>
    <p v-if="!ready && busy" role="status" class="loading">正在读取本地实验…</p>
    <section v-else-if="ready && !runs.length" class="welcome panel">
      <div class="welcome-copy">
        <p class="overline"><Layers />开始分析</p>
        <h1>从一份训练日志开始</h1>
        <p>导入 YOLO 的 <code>results.csv</code>，对比两次实验的训练曲线。点击指标，即可核对原始行、列和文件哈希。</p>
        <div class="welcome-buttons">
          <button class="btn primary" :disabled="busy" @click="importer?.open()"><Upload />导入 CSV</button>
          <button id="load-samples" class="btn" :disabled="busy" @click="loadSamples"><FlaskConical />载入合成示例</button>
        </div>
        <small><HardDrive />实验快照保存在本机。示例会添加两份合成 CSV。</small>
      </div>
      <div class="illustration" aria-hidden="true">
        <div class="miniature">
          <div class="preview-title"><ChartLine /> mAP50-95 <span>合成示例</span></div>
          <svg viewBox="0 0 360 168" fill="none">
            <path d="M8 24H352 M8 64H352 M8 104H352 M8 144H352" stroke="#dbe4f4" stroke-dasharray="4 4" />
            <polyline :points="previews[0]" stroke="#2855eb" stroke-width="2.5" stroke-linejoin="round" />
            <polyline :points="previews[1]" stroke="#078779" stroke-width="2.5" stroke-dasharray="5 3" stroke-linejoin="round" />
          </svg>
          <div class="preview-file"><FileText /> results.csv <ArrowRight /><LocateFixed /> 第 75 行</div>
        </div>
      </div>
    </section>
    <div v-else-if="ready" class="layout">
      <aside class="panel library">
        <div class="library-title"><Database /><h2>实验记录</h2><span>{{ runs.length }}</span></div>
        <p class="footnote">最多对比两次实验。勾选第三项会替换最早选中的实验。</p>
        <ul>
          <li v-for="run in runs" :key="run.id" :class="{ chosen: ids.includes(run.id) }">
            <label>
              <input type="checkbox" :data-run-id="run.id" :checked="ids.includes(run.id)" :disabled="busy" @change="toggle(run)">
              <span class="run-text">
                <strong :title="run.name">{{ run.name }}</strong>
                <span class="run-meta">#{{ run.id }} · {{ run.row_count }} 轮 <span v-if="isSample(run)" class="sample">合成示例</span></span>
                <span class="run-dataset">{{ run.dataset ?? '未填写数据集' }}</span>
              </span>
            </label>
            <button :data-remove-id="run.id" class="icon trash" :disabled="busy" :aria-label="'删除 ' + run.name" title="删除实验" @click="askDelete(run)"><Trash2 /></button>
          </li>
        </ul>
        <button v-if="!samples.every(sample => runs.some(run => run.sha256 === sample.hash && run.name === sample.name))"
          id="load-samples" class="text-button" :disabled="busy" @click="loadSamples"><FlaskConical />载入合成示例</button>
      </aside>
      <section class="comparison">
        <div class="comparison-title">
          <h1>{{ active.length === 1 ? '实验详情' : '实验对比' }}</h1>
          <button id="export" class="btn" :disabled="busy || !metric" title="导出当前指标和实验元数据" @click="download"><Download />导出 CSV</button>
        </div>
        <p v-if="warning" id="compare-warning" class="notice warning" role="status"><Info />{{ warning }}</p>
        <section v-if="!active.length" class="panel no-chart"><Layers /><h2>选择实验</h2><p>勾选一条实验记录查看详情，或选择两条记录进行对比。</p></section>
        <section v-else-if="!common.length" class="panel no-chart"><ChartLine /><h2>没有共同指标</h2><p>两次实验的列名不同，请单独查看，或选择有同名指标的实验。</p></section>
        <section v-else class="panel chart-panel">
          <div class="chart-head">
            <h2><ChartLine />训练曲线</h2>
            <select id="metric" v-model="metric" aria-label="切换指标" :title="metric">
              <option v-for="m in common" :key="m" :value="m">{{ m }}</option>
            </select>
          </div>
          <div class="legend">
            <span v-for="run in active" :key="run.id"><i class="line"></i><b :title="run.name">{{ run.name }}</b><small>#{{ run.id }}</small></span>
          </div>
          <TrainingChart :runs="active" :epochs="epochs" :epoch="epoch" :metric="metric" @pick="epoch = $event" />
          <div class="epoch-controls">
            <label for="epoch">Epoch</label>
            <input id="epoch" type="number" :value="epoch" min="0" step="1" @change="jump" @keydown.enter.prevent="jump">
            <button class="icon" aria-label="上一轮" :disabled="index === 0" @click="epoch = epochs[index - 1]"><ChevronLeft /></button>
            <input class="slider" type="range" :value="index" min="0" :max="epochs.length - 1" :disabled="epochs.length === 1"
              :aria-valuetext="'Epoch ' + epoch" aria-label="选择已记录轮次" @input="epoch = epochs[($event.target as HTMLInputElement).valueAsNumber]">
            <button class="icon" aria-label="下一轮" :disabled="index === epochs.length - 1" @click="epoch = epochs[index + 1]"><ChevronRight /></button>
          </div>
          <p v-if="jumpError" class="notice error" role="alert">{{ jumpError }}</p>
          <p v-if="missing" class="footnote"><Info />缺失值和未记录的轮次会断开曲线。滑块仅包含已记录的轮次。</p>
          <div class="cards" aria-live="polite">
            <button v-for="{ run, value } in cards" :key="run.id" :data-source-id="run.id" class="value-card"
              :disabled="value === undefined" @click="source?.open(run, epoch, metric)">
              <span><small>{{ run.name }} · #{{ run.id }}</small><strong>{{ displayValue(value) }}</strong></span>
              <span v-if="value !== undefined" class="trace">查看来源<ArrowRight /></span>
            </button>
          </div>
        </section>
        <section v-if="active.length" class="panel metadata">
          <h2><FileText />实验信息</h2>
          <div class="meta-grid">
            <dl v-for="run in active" :key="run.id">
              <dt>实验</dt><dd><strong>{{ run.name }} · #{{ run.id }}</strong> <span v-if="isSample(run)" class="sample">合成示例</span></dd>
              <dt>数据集</dt><dd>{{ run.dataset ?? '未填写' }}</dd>
              <dt>训练种子</dt><dd>{{ run.seed ?? '未填写' }}</dd>
              <dt>评估设置</dt><dd>{{ run.evaluation ?? '未填写' }}</dd>
              <dt>原始文件</dt><dd>{{ run.filename }}</dd>
            </dl>
          </div>
        </section>
        <p v-if="active.length" class="footnote"><Info />导出表格含文件名、实验元数据与文件哈希，分享前请核对内容。</p>
      </section>
    </div>
  </main>
  <ImportDialog ref="importer" @imported="imported" />
  <SourceDialog ref="source" />
  <dialog ref="deletion" id="delete-dialog" aria-labelledby="delete-title" @cancel="deleting && $event.preventDefault()">
    <div class="modal-head">
      <Trash2 /><h2 id="delete-title">删除实验</h2>
      <button class="icon" :disabled="deleting" aria-label="关闭删除确认" @click="deletion?.close()"><X /></button>
    </div>
    <div class="modal-content">
      <p>确定删除「{{ pending?.name }} · #{{ pending?.id }}」的本地快照？此操作无法撤销，原始 CSV 文件会保留。</p>
      <p v-if="deleteError" class="notice error" role="alert">{{ deleteError }}</p>
    </div>
    <div class="modal-actions">
      <button class="btn" :disabled="deleting" @click="deletion?.close()">取消</button>
      <button id="confirm-delete" class="btn danger" :disabled="deleting" @click="confirmDelete">确认删除</button>
    </div>
  </dialog>
</template>
