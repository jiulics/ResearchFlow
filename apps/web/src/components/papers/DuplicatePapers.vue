<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ChevronLeft, ChevronRight, X } from '@lucide/vue'
import { errorText, json } from '../../api/http'
import { send } from '../../features/shared'
import { libraryApi } from '../../api/library'
import { useLibrary } from './catalog'
import type { Paper } from '../../types/library'

type Pair = { first: number; second: number; score: number }
const emit = defineEmits<{ close: [] }>()
const db = useLibrary()
const modal = ref<HTMLDialogElement>()
const pairs = ref<Pair[]>([])
const index = ref(0)
const busy = ref(false)
const message = ref('')
const error = ref('')
const current = computed(() => pairs.value[index.value])
const options = ref<Paper[]>([])

async function load(position?: number) {
  busy.value = true
  error.value = ''
  options.value = []
  try {
    if (position === undefined) pairs.value = await json<Pair[]>('/papers/duplicates')
    index.value = position ?? 0
    const pair = current.value
    if (pair)
      options.value = await Promise.all(
        [pair.first, pair.second].map((id) => libraryApi.detail(id)),
      )
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
async function merge(keep: Paper) {
  const other = options.value.find((p) => p.id !== keep.id)
  if (
    !other ||
    !window.confirm('将「' + other.title + '」合并到「' + keep.title + '」？可从回收站撤销。')
  )
    return
  busy.value = true
  error.value = message.value = ''
  try {
    await send('/papers/merge', { keep_id: keep.id, source_id: other.id, confirmed: true })
    message.value = '已合并到「' + keep.title + '」。可在回收站撤销。'
    await db.reload()
    await load()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
onMounted(() => {
  modal.value?.showModal()
  load()
})
</script>
<template>
  <dialog ref="modal" class="paper-files" aria-label="相似文献" @close="emit('close')">
    <div class="modal-head">
      <h2>相似文献</h2>
      <button class="icon" aria-label="关闭" @click="modal?.close()"><X /></button>
    </div>
    <section class="modal-content stack">
      <p v-if="message" class="notice" role="status">{{ message }}</p>
      <p v-if="error" class="notice error" role="alert">{{ error }}</p>
      <p v-if="busy">正在整理候选…</p>
      <template v-else-if="current && options.length === 2">
        <div class="section-head">
          <strong>题名相似度 {{ Math.round(current.score * 100) }}%</strong>
          <div class="tools-row">
            <button class="icon" aria-label="上一组" :disabled="!index" @click="load(index - 1)">
              <ChevronLeft />
            </button>
            <small>{{ index + 1 }} / {{ pairs.length }}</small>
            <button
              class="icon"
              aria-label="下一组"
              :disabled="index + 1 === pairs.length"
              @click="load(index + 1)"
            >
              <ChevronRight />
            </button>
          </div>
        </div>
        <p class="footnote">
          请核对两篇的作者与编号。选择主记录后会补齐空白字段、合并笔记和关联，全部版本、批注和附件均可保留。关闭窗口可保留双份。
        </p>
        <article class="stack" v-for="p in options" :key="p.id">
          <h4>{{ p.title }}</h4>
          <p>
            {{
              [p.authors.join('、'), p.year, p.journal, p.doi, p.arxiv_id]
                .filter(Boolean)
                .join(' · ') || '作者和出版信息待补充'
            }}
          </p>
          <small>
            #{{ p.id }} · {{ p.versions.length }} 个版本 · {{ p.attachments.length }} 份附件 ·
            {{ p.project_ids.length }} 个项目
          </small>
          <details v-if="p.notes">
            <summary>笔记</summary>
            <p>{{ p.notes }}</p>
          </details>
          <button class="btn" @click="merge(p)">保留此条并合并</button>
        </article>
      </template>
      <p v-else-if="!error">暂未找到可以合并的近似题名。</p>
    </section>
  </dialog>
</template>
