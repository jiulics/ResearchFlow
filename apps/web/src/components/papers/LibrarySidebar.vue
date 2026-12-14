<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  LibraryBig,
  Inbox,
  Trash2,
  BookOpen,
  CheckCheck,
  Bookmark,
  Star,
  Plus,
  Pencil,
  Folder,
} from '@lucide/vue'
import type { LocationQueryRaw } from 'vue-router'
import type { CollectionKind } from '../../types/library'
import { folderTree } from '../../utils/folders'
import { useCatalog } from '../../stores/catalog'
import CollectionEditor from './CollectionEditor.vue'

const props = defineProps<{
  view: string
  project?: number
  tag?: number
  tags?: number[]
  folder?: number
}>()
const emit = defineEmits<{ navigate: [query?: LocationQueryRaw] }>()
const db = useCatalog()
const editor = ref<{ kind: CollectionKind; id?: number }>()
const sections = computed(() => [
  { name: '全部文献', key: 'all', icon: LibraryBig, total: db.papers.length },
  {
    name: '收件箱',
    key: 'inbox',
    icon: Inbox,
    total: db.papers.filter((p) => !p.folder_ids.length).length,
  },
  {
    name: '我的收藏',
    key: 'favorite',
    icon: Star,
    total: db.papers.filter((p) => p.favorite).length,
  },
  { name: '未读', key: 'unread', icon: Bookmark },
  { name: '在读', key: 'reading', icon: BookOpen },
  { name: '已读', key: 'read', icon: CheckCheck },
  { name: '回收站', key: 'trash', icon: Trash2, total: db.trash.length },
])
const groups = computed(() => [
  {
    label: '文件夹',
    kind: 'folders' as const,
    key: 'folder',
    active: props.folder,
    items: folderTree(db.folders),
  },
  { label: '标签', kind: 'tags' as const, key: 'tag', active: props.tag, items: db.tags },
])
</script>

<template>
  <aside class="panel collections">
    <div class="collection-links">
      <button
        v-for="s in sections"
        :key="s.key"
        :data-view="s.key"
        :aria-pressed="!project && !tag && !tags?.length && !folder && s.key === view"
        @click="emit('navigate', s.key === 'all' ? {} : { view: s.key })"
      >
        <component :is="s.icon" />
        {{ s.name }}
        <small>{{ s.total }}</small>
      </button>
    </div>
    <slot />
    <div v-if="db.projects.length" class="collection-group">
      <h3>项目</h3>
      <div class="collection-links">
        <button
          v-for="p in db.projects"
          :key="p.id"
          :aria-pressed="p.id === project"
          @click="emit('navigate', { project: p.id })"
        >
          <i class="color-dot" :style="{ backgroundColor: p.color }"></i>
          <span>{{ p.name }}</span>
        </button>
      </div>
    </div>
    <div v-for="group in groups" :key="group.kind" class="collection-group">
      <h3>
        {{ group.label }}
        <button
          class="icon"
          :aria-label="'新建' + group.label"
          :title="'新建' + group.label"
          @click="editor = { kind: group.kind }"
        >
          <Plus />
        </button>
      </h3>
      <div class="collection-links">
        <div v-for="item in group.items" :key="item.id" class="category-link">
          <button
            :title="item.name"
            :aria-pressed="
              Boolean(group.active === item.id || (group.key === 'tag' && tags?.includes(item.id)))
            "
            @click="emit('navigate', { [group.key]: item.id })"
          >
            <i
              v-if="'color' in item"
              class="color-dot"
              :style="{ backgroundColor: item.color }"
            ></i>
            <Folder v-else :style="{ marginLeft: Math.min(item.depth, 5) * 10 + 'px' }" />
            <span>
              {{ 'depth' in item ? db.folders.find((f) => f.id === item.id)?.name : item.name }}
            </span>
          </button>
          <button
            class="icon"
            :aria-label="'编辑' + group.label + ' ' + item.name"
            @click="editor = { kind: group.kind, id: item.id }"
          >
            <Pencil />
          </button>
        </div>
      </div>
    </div>
  </aside>
  <CollectionEditor
    v-if="editor"
    v-bind="editor"
    @close="editor = undefined"
    @removed="emit('navigate')"
  />
</template>
