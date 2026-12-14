<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useLibrary, previewCount } from './catalog'
import type { LibraryFilters } from '../../types/library'
import { folderTree } from '../../utils/folders'
import { canonicalFilters, selectedTags } from '../../utils/paperFilters'
import { statusLabel } from '../../utils/display'
import EditorDialog from '../dialogs/EditorDialog.vue'
const props = defineProps<{ filters: LibraryFilters }>()
const emit = defineEmits<{ apply: [value: LibraryFilters]; close: [] }>()
const db = useLibrary()
const draft = ref({ ...props.filters, tag: undefined, tags: selectedTags(props.filters) })
const folders = computed(() => folderTree(db.folders))
const normalized = computed(() => canonicalFilters(draft.value))
const invalid = computed(() =>
  Boolean(
    draft.value.year_from && draft.value.year_to && draft.value.year_from > draft.value.year_to,
  ),
)
const count = ref<number>()
watch(
  normalized,
  (filters, _, onCleanup) => {
    count.value = undefined
    if (invalid.value) return
    let active = true
    const timer = window.setTimeout(async () => {
      try {
        const result = await previewCount(filters)
        if (active) count.value = result.total
      } catch {
        // Applying still runs the full query and presents any error in the list.
        if (active) count.value = undefined
      }
    }, 80)
    onCleanup(() => {
      active = false
      window.clearTimeout(timer)
    })
  },
  { immediate: true },
)
async function apply() {
  if (invalid.value) throw new Error('起始年份应早于或等于结束年份')
  emit('apply', normalized.value)
}
function clear() {
  draft.value = {
    view: props.filters.view,
    order: props.filters.order,
    search: '',
    tag: undefined,
    tags: [],
  }
}
</script>
<template>
  <EditorDialog
    title="组合筛选"
    :save="apply"
    :submit="count === undefined ? '应用筛选' : '查看 ' + count + ' 篇'"
    @close="emit('close')"
  >
    <div class="paper-filter-fields">
      <label>
        关键词
        <input v-model="draft.search" maxlength="1000" placeholder="多个词用空格分隔" />
      </label>
      <label>
        作者
        <input v-model="draft.author" maxlength="500" placeholder="姓名或部分拼写" autofocus />
      </label>
      <label>
        起始年份
        <input
          type="number"
          min="1"
          max="9999"
          v-model.number="draft.year_from"
          placeholder="不限"
        />
      </label>
      <label>
        结束年份
        <input type="number" min="1" max="9999" v-model.number="draft.year_to" placeholder="不限" />
      </label>
      <label>
        阅读状态
        <select v-model="draft.status" aria-label="阅读状态">
          <option :value="undefined">全部状态</option>
          <option v-for="(label, value) in statusLabel" :key="value" :value="value">
            {{ label }}
          </option>
        </select>
      </label>
      <label>
        所属项目
        <select v-model="draft.project" aria-label="所属项目">
          <option :value="undefined">全部项目</option>
          <option v-for="p in db.projects" :key="p.id" :value="p.id">{{ p.name }}</option>
        </select>
      </label>
      <label v-if="draft.view !== 'inbox'" class="wide">
        文件夹（含子文件夹）
        <select v-model="draft.folder" aria-label="文献文件夹">
          <option :value="undefined">全部文件夹</option>
          <option v-for="f in folders" :key="f.id" :value="f.id">{{ f.name }}</option>
        </select>
      </label>
      <div v-if="db.tags.length" class="wide">
        <strong>标签</strong>
        <small>同时包含所有选中标签</small>
        <div class="filter-tags">
          <label v-for="item in db.tags" :key="item.id">
            <input type="checkbox" v-model="draft.tags" :value="item.id" />
            <i class="color-dot" :style="{ backgroundColor: item.color }"></i>
            {{ item.name }}
          </label>
        </div>
      </div>
    </div>
    <template #actions>
      <button type="button" class="text-button filter-reset" @click="clear">重置</button>
    </template>
  </EditorDialog>
</template>
