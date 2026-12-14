<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Bookmark, Plus, X } from '@lucide/vue'
import { errorText, json, request } from '../../api/http'
import { send } from '../../features/shared'
import { useLibrary } from './catalog'
import { canonicalFilters, selectedTags } from '../../utils/paperFilters'
import type { LibraryFilters } from '../../types/library'
import EditorDialog from '../dialogs/EditorDialog.vue'

type Collection = { id: number; name: string; filters: LibraryFilters }
const props = defineProps<{ filters: LibraryFilters }>()
const emit = defineEmits<{ apply: [filters: LibraryFilters] }>()
const db = useLibrary()
const views = ref<Collection[]>([])
const name = ref('')
const editing = ref(false)
const error = ref('')
const active = computed(() => {
  const key = JSON.stringify(canonicalFilters(props.filters))
  return views.value.find((item) => JSON.stringify(canonicalFilters(item.filters)) === key)?.id
})
const endpoint = '/papers/collections'

onMounted(async () => {
  try {
    views.value = await json<Collection[]>(endpoint)
  } catch (e) {
    error.value = errorText(e)
  }
})
function apply(f: LibraryFilters) {
  error.value = ''
  if (
    (f.project && !db.projects.some((p) => p.id === f.project)) ||
    (f.folder && !db.folders.some((t) => t.id === f.folder)) ||
    selectedTags(f).some((id) => !db.tags.some((t) => t.id === id))
  ) {
    error.value = '关联项目或分类已移除，请重新保存筛选条件。'
    return
  }
  emit('apply', f)
}
async function save() {
  const view = await send<Collection>(endpoint, { name: name.value, filters: props.filters })
  views.value.unshift(view)
  name.value = ''
  error.value = ''
}
async function remove(item: Collection) {
  if (!window.confirm('删除智能收藏夹「' + item.name + '」？其中的文献将保留。')) return
  try {
    await request(endpoint + '/' + item.id, { method: 'DELETE' })
    views.value = views.value.filter((v) => v.id !== item.id)
    error.value = ''
  } catch (e) {
    error.value = errorText(e)
  }
}
</script>

<template>
  <div class="collection-group">
    <h3>
      智能收藏夹
      <button
        class="icon"
        aria-label="保存当前筛选"
        title="保存当前筛选"
        :disabled="filters.view === 'trash' || db.loading || db.searching || !!db.error"
        @click="editing = true"
      >
        <Plus />
      </button>
    </h3>
    <div class="collection-links">
      <div v-for="item in views" :key="item.id" class="category-link">
        <button
          :title="item.name"
          :aria-pressed="active === item.id"
          :disabled="db.loading || db.searching || !!db.error"
          @click="apply(item.filters)"
        >
          <Bookmark />
          <span>{{ item.name }}</span>
        </button>
        <button class="icon" :aria-label="'删除智能收藏夹 ' + item.name" @click="remove(item)">
          <X />
        </button>
      </div>
    </div>
    <small v-if="error" role="alert">{{ error }}</small>
  </div>
  <EditorDialog v-if="editing" title="保存当前筛选" :save="save" @close="editing = false">
    <label>
      智能收藏夹名称
      <input
        v-model.trim="name"
        required
        maxlength="80"
        autofocus
        placeholder="例如 近期待读论文"
      />
    </label>
    <p class="footnote">保存全部筛选条件、关键词与排序。新导入的匹配文献会自动加入。</p>
  </EditorDialog>
</template>
