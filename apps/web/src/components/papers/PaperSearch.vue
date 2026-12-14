<script setup lang="ts">
import { computed, ref } from 'vue'
import { SlidersHorizontal, X } from '@lucide/vue'
import { useLibrary } from './catalog'
import type { LibraryFilters } from '../../types/library'
import { selectedTags } from '../../utils/paperFilters'
import { statusLabel } from '../../utils/display'
import PaperFilterEditor from './PaperFilterEditor.vue'
import './paperFilters.css'
const props = defineProps<{ filters: LibraryFilters }>()
const emit = defineEmits<{ apply: [value: LibraryFilters] }>()
const open = ref(false)
const db = useLibrary()
function update(fields: Partial<LibraryFilters>) {
  emit('apply', { ...props.filters, ...fields })
}
const chips = computed(() => {
  const f = props.filters
  const list: { label: string; remove: Partial<LibraryFilters> }[] = []
  if (f.author) list.push({ label: '作者 ' + f.author, remove: { author: undefined } })
  if (f.year_from || f.year_to)
    list.push({
      label: (f.year_from ?? '不限') + ' – ' + (f.year_to ?? '不限'),
      remove: { year_from: undefined, year_to: undefined },
    })
  if (f.status) list.push({ label: statusLabel[f.status], remove: { status: undefined } })
  if (f.project)
    list.push({
      label: '项目 ' + (db.projects.find((p) => p.id === f.project)?.name ?? '#' + f.project),
      remove: { project: undefined },
    })
  if (f.folder)
    list.push({
      label: '文件夹 ' + (db.folders.find((p) => p.id === f.folder)?.name ?? '#' + f.folder),
      remove: { folder: undefined },
    })
  const ids = selectedTags(f)
  for (const id of ids)
    list.push({
      label: '# ' + (db.tags.find((t) => t.id === id)?.name ?? id),
      remove: { tag: undefined, tags: ids.filter((t) => t !== id) },
    })
  return list
})
</script>
<template>
  <div class="tools-row library-tools">
    <input
      id="paper-search"
      :value="filters.search"
      @input="update({ search: ($event.target as HTMLInputElement).value })"
      type="search"
      aria-label="搜索文献"
      maxlength="1000"
      placeholder="搜索标题、作者、DOI、标签或文件名"
    />
    <button
      class="btn"
      id="paper-filters"
      :disabled="db.loading"
      aria-haspopup="dialog"
      @click="open = true"
    >
      <SlidersHorizontal />
      组合筛选
      <span v-if="chips.length">{{ chips.length }}</span>
    </button>
    <select
      :value="filters.order"
      @change="update({ order: ($event.target as HTMLSelectElement).value })"
      aria-label="排序"
    >
      <option value="recent">最近更新</option>
      <option value="year">年份降序</option>
      <option value="title">按标题</option>
    </select>
  </div>
  <div v-if="chips.length" class="paper-filter-chips">
    <button
      v-for="(chip, i) in chips"
      :key="i"
      :aria-label="'移除筛选 ' + chip.label"
      @click="update(chip.remove)"
    >
      <span>{{ chip.label }}</span>
      <X />
    </button>
    <button
      class="text-button"
      @click="emit('apply', { view: filters.view, order: filters.order, search: '' })"
    >
      清空条件
    </button>
  </div>
  <PaperFilterEditor
    v-if="open"
    :filters="filters"
    @apply="emit('apply', $event)"
    @close="open = false"
  />
</template>
