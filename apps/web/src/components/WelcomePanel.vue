<script setup lang="ts">
import {
  ArrowRight,
  ChartLine,
  FileText,
  FlaskConical,
  HardDrive,
  Layers,
  LocateFixed,
  Upload,
} from '@lucide/vue'
import { samples } from '../data/samples'
import { isExample } from '../api/workspaceMode'

defineProps<{ busy: boolean }>()
const emit = defineEmits<{ requestImport: []; loadSamples: [] }>()

// Only the two repository fixtures use this fixed column order, for the welcome illustration.
const previews = samples.map((sample) =>
  sample.csv
    .trim()
    .split('\n')
    .slice(1)
    .map(
      (line, i) =>
        (12 + i * 3.4).toFixed(1) + ',' + (153 - 183 * Number(line.split(',')[1])).toFixed(1),
    )
    .join(' '),
)
</script>

<template>
  <section class="welcome panel">
    <div class="welcome-copy">
      <p class="overline">
        <Layers />
        开始分析
      </p>
      <h1>从一份训练日志开始</h1>
      <p>导入 CSV、XLSX、JSONL 或 TensorBoard 日志，比较曲线并回查原始记录和文件哈希。</p>
      <div class="welcome-buttons">
        <button class="btn primary" :disabled="busy" @click="emit('requestImport')">
          <Upload />
          导入日志
        </button>
        <button id="load-samples" class="btn" :disabled="busy" @click="emit('loadSamples')">
          <FlaskConical />
          载入示例
        </button>
      </div>
      <RouterLink v-if="!isExample" class="text-button tour-link" to="/tour">
        体验完整项目 · 从读论文到写报告
        <ArrowRight />
      </RouterLink>
      <small>
        <HardDrive />
        实验记录保存在本机
      </small>
    </div>
    <div class="illustration" aria-hidden="true">
      <div class="miniature">
        <div class="preview-title">
          <ChartLine />
          mAP50-95
          <span>合成示例</span>
        </div>
        <svg viewBox="0 0 360 168" fill="none">
          <path
            d="M8 24H352 M8 64H352 M8 104H352 M8 144H352"
            stroke="#dbe4f4"
            stroke-dasharray="4 4"
          />
          <polyline
            :points="previews[0]"
            stroke="#2855eb"
            stroke-width="2.5"
            stroke-linejoin="round"
          />
          <polyline
            :points="previews[1]"
            stroke="#078779"
            stroke-width="2.5"
            stroke-dasharray="5 3"
            stroke-linejoin="round"
          />
        </svg>
        <div class="preview-file">
          <FileText />
          results.csv
          <ArrowRight />
          <LocateFixed />
          第 75 行
        </div>
      </div>
    </div>
  </section>
</template>
