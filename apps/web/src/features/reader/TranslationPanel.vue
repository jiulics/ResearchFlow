<script setup lang="ts">
import GlossaryEditor from './GlossaryEditor.vue'
import { Languages, Download } from '@lucide/vue'
import { useTranslation, type ReaderContext } from './useTranslation'
const props = defineProps<ReaderContext>()
const {
  project,
  cfg,
  language,
  rows,
  draft,
  result,
  message,
  format,
  active,
  job,
  busy,
  current,
  begin,
  control,
  save,
  exportFile,
} = useTranslation(props)
</script>
<template>
  <div class="rf-stack">
    <h2>
      <Languages />
      对照翻译
      <small>{{ rows.length }} / {{ pages }} 页</small>
    </h2>
    <RouterLink v-if="!cfg.configured" to="/settings">配置翻译模型和术语表 →</RouterLink>
    <small v-else>{{ cfg.model }} · {{ cfg.url }}</small>
    <GlossaryEditor
      v-if="projectIds.length"
      :ids="projectIds"
      :disabled="active || busy"
      v-model="project"
    />
    <div class="rf-actions">
      <select v-model="language" :disabled="busy || active" aria-label="目标语言">
        <option v-for="item in ['中文', '英文', '日文', '德文', '法文']" :key="item">
          {{ item }}
        </option>
      </select>
      <button
        class="btn"
        :disabled="!selection || busy || active || !cfg.configured"
        @click="begin('selection')"
      >
        选段
      </button>
      <button
        class="btn primary"
        :disabled="busy || active || !cfg.configured"
        @click="begin('page')"
      >
        {{ current ? '重译本页' : '翻译本页' }}
      </button>
      <button class="btn" :disabled="busy || active || !cfg.configured" @click="begin('all')">
        {{ rows.length ? '续译全文' : '翻译全文' }}
      </button>
    </div>
    <div v-if="active && job" class="rf-actions">
      <progress :value="job.current" :max="job.total" />
      {{ job.current }} / {{ job.total }}
      <button class="btn" @click="control(job.state === 'paused' ? 'resume' : 'pause')">
        {{ job.state === 'paused' ? '继续' : '暂停' }}
      </button>
      <button class="btn" @click="control('cancel')">取消</button>
    </div>
    <p role="status">{{ busy ? '正在翻译…' : message }}</p>
    <blockquote v-if="result">{{ result }}</blockquote>
    <template v-if="current">
      <small>第 {{ page }} 页 · {{ language }}译文</small>
      <textarea v-model="draft" rows="16" aria-label="校订译文" />
      <button class="btn" :disabled="!draft.trim() || draft === current.translated" @click="save">
        保存校订
      </button>
    </template>
    <div v-if="rows.length" class="rf-actions">
      <select v-model="format" aria-label="导出文件类型">
        <option value="paired">原文与译文 PDF</option>
        <option value="pdf">译文 PDF</option>
        <option value="md">双语 Markdown</option>
        <option value="txt">双语文本</option>
      </select>
      <button class="btn" @click="exportFile">
        <Download />
        导出已译页
      </button>
    </div>
  </div>
</template>
