<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Download, FolderOpen } from '@lucide/vue'
import { request, errorText } from '../../api/http'
import type { Run } from '../../types/experiment'
import { kinds, intervals, supportsIntervals, type Version } from './models'
const props = defineProps<{ version: Version; runs: Run[] }>()
defineEmits<{ restore: [] }>()
const error = ref('')
const url = ref('')
const config = computed(() => props.version.config)
const available = computed(() =>
  props.version.sources.every((source) =>
    props.runs.some((run) => run.id === source.id && run.sha256 === source.sha256),
  ),
)
const name = computed(() =>
  `${props.version.name}-v${props.version.version}.png`.replace(/[\\/:*?"<>|]/g, '_'),
)
watch(
  () => props.version.id,
  async (id, _, cleanup) => {
    error.value = ''
    const controller = new AbortController()
    cleanup(() => {
      controller.abort()
      if (url.value) URL.revokeObjectURL(url.value)
      url.value = ''
    })
    try {
      const res = await request('/plots/saved/' + id + '/image', { signal: controller.signal })
      const image = await res.blob()
      if (!controller.signal.aborted) url.value = URL.createObjectURL(image)
    } catch (e) {
      if (!controller.signal.aborted) error.value = errorText(e)
    }
  },
  { immediate: true },
)
</script>
<template>
  <div class="stack">
    <div class="tools-row">
      <button id="plot-restore" class="btn" :disabled="!available" @click="$emit('restore')">
        <FolderOpen />
        打开此版本
      </button>
      <a v-if="url" :href="url" class="text-button" :download="name">
        <Download />
        原图 PNG
      </a>
    </div>
    <p v-if="error" class="notice error" role="alert">{{ error }}</p>
    <img
      v-else-if="url"
      class="plot-archive-image"
      :src="url"
      :alt="version.name + ' 第 ' + version.version + ' 版'"
    />
    <small v-else>正在读取图像…</small>
    <p v-if="!available" class="notice warning">部分来源实验已变更或删除，可查看原图及来源记录。</p>
    <p class="footnote">
      {{ kinds[config.kind] }} · {{ config.metric }} · {{ config.width }} × {{ config.height }} in ·
      {{ config.dpi }} DPI
      <span v-if="config.grouped && supportsIntervals(config.kind)">
        · {{ intervals[config.interval ?? 'sd'] }}
      </span>
      <span v-if="config.normalize">· Min–Max 归一化</span>
      <span v-if="config.smoothing > 1">· 滑动平均 {{ config.smoothing }} 轮</span>
    </p>
    <details v-for="s in version.sources" :key="s.id">
      <summary>{{ s.name }} · {{ s.n }} 个有效值</summary>
      <dl class="record">
        <dt>文件</dt>
        <dd>{{ s.filename }}</dd>
        <dt>轮次</dt>
        <dd>{{ s.first ?? '—' }} 至 {{ s.last ?? '—' }}</dd>
        <dt>数据集</dt>
        <dd>{{ s.dataset || '—' }}</dd>
        <dt>种子</dt>
        <dd>{{ s.seed ?? '—' }}</dd>
        <dt>评估</dt>
        <dd>{{ s.evaluation || '—' }}</dd>
        <dt>SHA-256</dt>
        <dd>
          <code>{{ s.sha256 }}</code>
        </dd>
      </dl>
    </details>
  </div>
</template>
