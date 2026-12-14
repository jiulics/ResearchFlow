<script setup lang="ts">
import BatchTags from './BatchTags.vue'
import DuplicatePapers from './DuplicatePapers.vue'
import PaperPager from './PaperPager.vue'
import { computed, ref, shallowRef, watch } from 'vue'
import { Star, Pencil, Trash2, RotateCcw, BookOpen, FileText, LibraryBig } from '@lucide/vue'
import { useLibrary } from './catalog'
import { libraryApi } from '../../api/library'
import type { PaperRow } from './catalog'
import { statusLabel } from '../../utils/display'
import { errorText } from '../../api/http'

defineProps<{ trash: boolean }>()
const emit = defineEmits<{ edit: [id: number]; detail: [id: number] }>()
const db = useLibrary()
const page = computed({
  get: () => db.results.page,
  set: (value: number) => {
    void db.goTo(value)
  },
})
const pages = computed(() => Math.ceil(db.results.total / db.results.page_size))
const rows = computed(() => db.results.items)
const tags = computed(() => new Map(db.tags.map((tag) => [tag.id, tag])))
function rowTags(row: PaperRow) {
  return row.tag_ids.flatMap((id) => tags.value.get(id) ?? [])
}
const selected = shallowRef<Set<number>>()
const batchPending = ref(false)
const duplicates = ref(false)
watch(
  () => db.selectionKey,
  () => {
    if (selected.value) selected.value = new Set<number>()
  },
)
const busy = ref(false)
const error = ref('')
async function update(fn: () => Promise<unknown>) {
  busy.value = true
  error.value = ''
  try {
    await fn()
    await db.reload()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
function remove(p: PaperRow) {
  const permanent = !!p.deleted_at
  if (
    window.confirm(
      permanent
        ? '彻底删除「' + p.title + '」及其 PDF 和附件？'
        : '将「' + p.title + '」移至回收站？',
    )
  ) {
    update(() => libraryApi.remove('papers', p.id, permanent))
  }
}
</script>

<template>
  <p v-if="error" class="notice error" role="alert">{{ error }}</p>
  <div class="section-head paper-organize" v-if="!trash && db.results.stats.all">
    <BatchTags v-model="selected" v-model:busy="batchPending" />
    <button class="text-button" v-if="!selected" @click="duplicates = true">查找相似文献</button>
    <DuplicatePapers v-if="duplicates" @close="duplicates = false" />
  </div>
  <PaperPager v-model="page" :pages="pages" :busy="db.searching" />
  <ul class="paper-list" :inert="db.searching" :aria-busy="db.searching">
    <li v-for="p in rows" :key="p.id" :data-paper-id="p.id">
      <input
        v-if="selected && !trash"
        type="checkbox"
        :disabled="batchPending"
        v-model="selected"
        :value="p.id"
        :aria-label="'选择 ' + p.title"
      />
      <FileText v-else class="document-icon" />
      <div class="reference">
        <strong v-if="trash">{{ p.title }}</strong>
        <button v-else class="reference-title" @click="emit('detail', p.id)">{{ p.title }}</button>
        <p>
          {{
            [p.authors.join('、'), p.year, p.journal, p.doi || p.arxiv_id]
              .filter(Boolean)
              .join(' · ')
          }}
        </p>
        <div class="tools-row">
          <small>
            {{ statusLabel[p.status] }}
            {{ p.page_count ? '· ' + p.page + ' / ' + p.page_count + ' 页' : '' }}
          </small>
          <a
            v-if="!trash && p.pdf_urls?.length"
            :href="p.pdf_urls[0]"
            :title="p.pdf_urls[0]"
            target="_blank"
            rel="noopener noreferrer"
            class="text-button"
          >
            原文 PDF ↗
          </a>
          <span class="badge" v-for="tag in rowTags(p)" :key="tag.id">
            <i class="color-dot" :style="{ backgroundColor: tag.color }"></i>
            {{ tag.name }}
          </span>
        </div>
      </div>
      <div class="ref-actions">
        <button
          v-if="trash || p.merged_from"
          class="text-button"
          :disabled="busy"
          @click="update(() => libraryApi.restore(p.merged_from || p.id))"
        >
          <RotateCcw />
          {{ p.merged_into || p.merged_from ? '撤销合并' : '恢复' }}
        </button>
        <template v-if="!trash">
          <RouterLink v-if="p.version_id" :to="'/reader/' + p.id" class="text-button">
            <BookOpen />
            阅读
          </RouterLink>
          <button v-else class="text-button" @click="emit('detail', p.id)">详情</button>
          <button
            class="icon"
            :aria-pressed="p.favorite"
            :title="p.favorite ? '取消收藏' : '收藏文献'"
            :aria-label="p.favorite ? '取消收藏' : '收藏文献'"
            :disabled="busy"
            @click="update(() => libraryApi.paper({ favorite: !p.favorite }, p.id))"
          >
            <Star :fill="p.favorite ? 'currentColor' : 'none'" :class="{ starred: p.favorite }" />
          </button>
          <button
            class="icon"
            title="编辑文献"
            aria-label="编辑文献"
            :disabled="busy"
            @click="emit('edit', p.id)"
          >
            <Pencil />
          </button>
        </template>
        <button
          class="icon"
          v-if="!p.merged_from && !p.merged_into"
          :title="trash ? '彻底删除' : '移至回收站'"
          :disabled="busy"
          @click="remove(p)"
        >
          <Trash2 />
        </button>
      </div>
    </li>
  </ul>
  <PaperPager v-model="page" :pages="pages" :busy="db.searching" />
  <p v-if="!rows.length && !db.loading && !db.searching && !db.error" class="empty">
    <LibraryBig />
    {{ trash ? '回收站为空' : '还没有匹配的文献' }}
  </p>
</template>
