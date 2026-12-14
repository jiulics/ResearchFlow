<script setup lang="ts">
import { ref } from 'vue'
import { Pencil, Trash2, RotateCcw, BookOpen, FileText, LibraryBig } from '@lucide/vue'
import { useCatalog } from '../../stores/catalog'
import { libraryApi } from '../../api/library'
import type { Paper } from '../../types/library'
import { statusLabel } from '../../utils/display'
import { errorText } from '../../api/http'

defineProps<{ items: Paper[]; trash: boolean }>()
const emit = defineEmits<{ edit: [paper: Paper]; detail: [id: number] }>()
const db = useCatalog()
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
function remove(p: Paper) {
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
  <ul class="paper-list">
    <li v-for="p in items" :key="p.id" :data-paper-id="p.id">
      <FileText class="document-icon" />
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
          <span
            class="badge"
            v-for="tag in db.tags.filter((t) => p.tag_ids.includes(t.id))"
            :key="tag.id"
          >
            <i class="color-dot" :style="{ backgroundColor: tag.color }"></i>
            {{ tag.name }}
          </span>
        </div>
      </div>
      <div class="ref-actions">
        <button
          v-if="trash"
          class="text-button"
          :disabled="busy"
          @click="update(() => libraryApi.restore(p.id))"
        >
          <RotateCcw />
          恢复
        </button>
        <template v-else>
          <RouterLink v-if="p.version_id" :to="'/reader/' + p.id" class="text-button">
            <BookOpen />
            阅读
          </RouterLink>
          <button v-else class="text-button" @click="emit('detail', p.id)">详情</button>
          <button
            class="icon"
            title="编辑文献"
            aria-label="编辑文献"
            :disabled="busy"
            @click="emit('edit', p)"
          >
            <Pencil />
          </button>
        </template>
        <button
          class="icon"
          :title="trash ? '彻底删除' : '移至回收站'"
          :disabled="busy"
          @click="remove(p)"
        >
          <Trash2 />
        </button>
      </div>
    </li>
  </ul>
  <p v-if="!items.length && !db.loading" class="empty">
    <LibraryBig />
    {{ trash ? '回收站为空' : '还没有匹配的文献' }}
  </p>
</template>
