<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import { RotateCcw, ScanText, Undo2 } from '@lucide/vue'
import { selectText } from '../selectText'
import OcrReview from './OcrReview.vue'
import type { OcrIssue } from './ocrReview'
import { useTextActions } from './useTextActions'
import { hasConflict, type TextSource } from './usePageText'

const props = defineProps<TextSource>()
const batchRunning = ref(false)
function setRunning(active: boolean) {
  batchRunning.value = active
}
const emit = defineEmits<{ jump: [number: number]; changed: [number: number] }>()
const {
  page,
  otherDrafts,
  scanning,
  blocked,
  updated,
  scan,
  save,
  undo,
  restore,
  edit,
  discard,
  load,
} = useTextActions(props, (number) => emit('changed', number))
const conflict = computed(() => !!page.value && hasConflict(page.value))
const draft = computed({
  get: () => page.value?.draft?.text ?? page.value?.saved?.body ?? '',
  set: (text: string) => {
    if (page.value && !page.value.pending && !conflict.value) edit(page.value, text)
  },
})
const count = computed(() => Array.from(draft.value.trim()).length)
const canSave = computed(
  () =>
    !!page.value?.draft &&
    !page.value.pending &&
    !conflict.value &&
    count.value > 0 &&
    count.value <= 200000,
)

const editor = ref<HTMLTextAreaElement>()
async function locate(issue: OcrIssue) {
  const current = page.value
  if (!current?.saved || current.pending || conflict.value) return
  if (!current.editing) edit(current, current.saved.body)
  await nextTick()
  if (current === page.value && props.visible && editor.value && !editor.value.readOnly)
    selectText(editor.value, issue.start, issue.end)
}
</script>

<template>
  <section class="rf-stack text-panel" aria-label="本页文字">
    <div class="rf-actions">
      <strong>第 {{ props.page }} 页</strong>
      <small v-if="page?.saved">
        {{ page.saved.ocr ? 'OCR / 人工校订' : page.saved.body ? 'PDF 文字层' : '扫描页' }}
      </small>
      <button
        v-if="scanning && scanning !== props.page"
        class="text-button"
        @click="emit('jump', scanning)"
      >
        第 {{ scanning }} 页识别中
      </button>
    </div>
    <div v-if="otherDrafts.length" class="rf-actions">
      <small>待保存草稿</small>
      <button
        v-for="item in otherDrafts"
        :key="item.key"
        class="text-button"
        @click="emit('jump', item.number)"
      >
        第 {{ item.number }} 页
      </button>
    </div>
    <template v-if="page?.saved && !page.editing">
      <div class="rf-actions">
        <button
          class="btn"
          :disabled="!!page.pending || !!scanning || batchRunning"
          :title="batchRunning ? '批量识别暂停或完成后可用' : undefined"
          @click="scan(page)"
        >
          <ScanText />
          本地 OCR · 中英文
        </button>
        <button class="btn" :disabled="!!page.pending" @click="edit(page, page.saved.body)">
          {{ page.saved.body ? '校订文字' : '录入文字' }}
        </button>
      </div>
      <div v-if="page.saved.ocr || page.undo" class="rf-actions">
        <button v-if="page.undo" class="text-button" :disabled="!!page.pending" @click="undo(page)">
          <Undo2 />
          撤销上次修改
        </button>
        <button
          v-if="page.saved.ocr"
          class="text-button"
          :disabled="!!page.pending"
          @click="restore(page)"
        >
          <RotateCcw />
          恢复 PDF 文字层
        </button>
      </div>
    </template>
    <slot
      name="batch"
      :updated="updated"
      :blocked="blocked"
      :scanning="!!scanning"
      :setRunning="setRunning"
    />
    <template v-if="page">
      <p v-if="page.failure && !conflict" role="alert" class="notice error">
        {{ page.failure }}
        <button class="text-button" :disabled="!!page.pending" @click="load(page)">重新载入</button>
      </p>
      <small role="status">{{ page.pending === 'load' ? '正在读取本页文字…' : page.status }}</small>
      <OcrReview
        v-if="page.saved && (page.saved.ocr || page.editing) && !conflict"
        :key="page.key"
        :text="draft"
        :disabled="!!page.pending"
        @locate="locate"
      />
      <template v-if="page.saved && page.editing">
        <div v-if="conflict" class="review rf-stack" role="alert">
          <strong>本页文字已更新，草稿已保留</strong>
          <label>
            最新文字
            <textarea readonly rows="4" :value="page.saved.body" placeholder="本页暂无文字" />
          </label>
          <button class="btn" :disabled="!!page.pending" @click="edit(page, draft)">
            用草稿继续校订
          </button>
        </div>
        <details v-if="page.draft && !conflict && page.saved.body">
          <summary>对照已保存文字</summary>
          <textarea readonly rows="4" aria-label="已保存文字" :value="page.saved.body" />
        </details>
        <small v-if="page.volatile" role="alert">
          当前窗口无法暂存草稿，离开阅读器前请先保存。
        </small>
        <label>
          文字草稿
          <textarea
            ref="editor"
            v-model="draft"
            rows="8"
            :readonly="!!page.pending || conflict"
            placeholder="在这里录入本页文字"
          />
        </label>
        <small v-if="!count || count > 200000" role="alert">请填写 1 至 200000 个字符。</small>
        <small v-else>{{ count }} 字 · 保存后用于检索、翻译和问答，PDF 文件保持原样。</small>
        <div class="rf-actions">
          <button class="btn primary" :disabled="!canSave" @click="save(page)">保存文字</button>
          <button class="btn" :disabled="!!page.pending" @click="discard(page)">
            {{ page.draft ? '丢弃草稿' : '取消校订' }}
          </button>
        </div>
      </template>
      <p v-else-if="page.saved" class="rf-text-body">
        {{ page.saved.body || '扫描页可通过 OCR 提取文字，也可以手动录入。' }}
      </p>
    </template>
  </section>
</template>

<style scoped src="./textPanel.css"></style>
