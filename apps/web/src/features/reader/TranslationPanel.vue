<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { isExample } from '../../api/workspaceMode'
import { languages } from './passageNote'
import ParallelReading from './ParallelReading.vue'
import type { Mark } from './pdf'
import { issues } from './parallel'
import GlossaryEditor from './GlossaryEditor.vue'
import CorrectionActions from './CorrectionActions.vue'
import { Languages, Download } from '@lucide/vue'
import { useTranslation, type ReaderContext } from './useTranslation'
const props = defineProps<ReaderContext>()
const emit = defineEmits<{ locate: [mark: Mark]; clear: [] }>()
const parallel = ref(!!props.reference)
const {
  project,
  cfg,
  language,
  rows,
  draft,
  result,
  message,
  offline,
  poll,
  format,
  active,
  job,
  busy,
  current,
  begin,
  control,
  controls,
  ready,
  reload,
  exportFile,
} = useTranslation(props)
const canTranslate = computed(() => ready.value && cfg.value.configured && !controls.saving)
watch(
  () => props.reference,
  (reference) => {
    if (!reference) return
    parallel.value = true
    if (!active.value && !busy.value) language.value = reference.language
  },
)
</script>
<template>
  <div class="rf-stack">
    <h2>
      <Languages />
      对照翻译
      <small>{{ rows.length }} / {{ pages }} 页</small>
    </h2>
    <small v-if="isExample">示例附有中文译文，可逐段核对和修改。</small>
    <RouterLink v-else-if="!cfg.configured" to="/settings">配置翻译模型和术语表 →</RouterLink>
    <small v-else>{{ cfg.model }} · {{ cfg.url }}</small>
    <GlossaryEditor
      v-if="projectIds.length"
      :ids="projectIds"
      :disabled="active || busy"
      v-model="project"
      @saved="reload"
    />
    <div class="rf-actions">
      <select v-model="language" :disabled="busy || active" aria-label="目标语言">
        <option v-for="item in languages" :key="item">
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
        v-if="!parallel"
        class="btn primary"
        :disabled="busy || active || !canTranslate"
        @click="begin('page')"
      >
        {{ current ? '重译本页' : '翻译本页' }}
      </button>
      <button
        v-if="!parallel"
        class="btn"
        :disabled="busy || active || !canTranslate"
        @click="begin('all')"
      >
        {{ rows.length ? '续译全文' : '翻译全文' }}
      </button>
    </div>
    <div v-if="active && job && !offline" class="rf-actions">
      <progress :value="job.current" :max="job.total" />
      {{ job.current }} / {{ job.total }}
      <button class="btn" @click="control(job.state === 'paused' ? 'resume' : 'pause')">
        {{ job.state === 'paused' ? '继续' : '暂停' }}
      </button>
      <button class="btn" @click="control('cancel')">取消</button>
    </div>
    <small v-if="!ready && !message" role="status">正在读取已保存译文…</small>
    <button v-if="!ready && message" class="text-button" @click="reload">重新读取译文</button>
    <p v-if="busy || message" role="status">{{ busy ? '正在翻译…' : message }}</p>
    <button v-if="offline" class="btn" @click="poll">重新获取进度</button>
    <small v-if="controls.unavailable" role="alert">
      浏览器无法暂存，请在离开阅读器前保存校订。
    </small>
    <small v-else-if="controls.message && !controls.failure" role="status">
      {{ controls.message }}
    </small>
    <blockquote v-if="result">{{ result }}</blockquote>
    <div class="mark-switch" role="group" aria-label="译文显示">
      <button :aria-pressed="!parallel" @click="parallel = false">整页校订</button>
      <button :aria-pressed="parallel" @click="parallel = true">段落精读</button>
    </div>
    <ParallelReading
      v-if="parallel && visible"
      v-model="draft"
      :source="current?.original || ''"
      :base="base"
      :page="page"
      :busy="active || busy"
      :read-only="controls.locked"
      :enabled="canTranslate"
      :reference="reference"
      :note="{ paperId, title, project, language }"
      :dirty="controls.dirty"
      @edit="parallel = false"
      @translate="begin('paragraphs')"
      @clear="emit('clear')"
      @locate="emit('locate', $event)"
    />
    <template v-else-if="current && !parallel">
      <small>第 {{ page }} 页 · {{ language }}译文</small>
      <textarea
        v-model="draft"
        :rows="controls.conflict ? 5 : 16"
        aria-label="校订译文"
        :readonly="controls.locked"
      />
      <small v-if="issues(current.original, draft).length" class="notice warning">
        原文和译文中的数字、引用或公式标记有差异，请核对原文。
      </small>
    </template>
    <CorrectionActions
      v-if="current"
      :controls="controls"
      :source-changed="current.source_changed"
      :disabled="active || busy"
    />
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
