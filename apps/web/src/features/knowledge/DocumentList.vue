<script setup lang="ts">
import { Plus } from '@lucide/vue'
import type { Project, Tag } from '../../types/library'
import Pager from '../projects/Pager.vue'
import type { Catalog } from './useCatalog'
defineProps<{ label: string; active?: number; projects: Project[]; tags: Tag[] }>()
const emit = defineEmits<{ create: []; open: [id: number]; page: [page: number] }>()
const catalog = defineModel<Catalog>({ required: true })
</script>
<template>
  <aside class="rf-stack document-list">
    <button class="btn primary" @click="emit('create')">
      <Plus />
      新建{{ label }}
    </button>
    <input
      maxlength="500"
      v-model="catalog.query"
      :placeholder="'搜索' + label"
      :aria-label="'搜索' + label"
    />
    <div class="limits" v-if="projects.length || tags.length">
      <select v-if="projects.length" v-model="catalog.project" :aria-label="label + '项目筛选'">
        <option :value="null">全部项目</option>
        <option v-for="item in projects" :value="item.id" :key="item.id">{{ item.name }}</option>
      </select>
      <select v-if="tags.length" v-model="catalog.tag" :aria-label="label + '标签筛选'">
        <option :value="null">全部标签</option>
        <option v-for="item in tags" :value="item.id" :key="item.id">{{ item.name }}</option>
      </select>
    </div>
    <p role="alert" v-if="catalog.error">{{ catalog.error }}</p>
    <template v-if="catalog.data">
      <small aria-live="polite">
        {{ catalog.loading ? '检索中…' : '共 ' + catalog.data.total + ' 篇' + label }}
      </small>
      <div class="rf-stack rf-scroll" :key="catalog.data.page">
        <button
          v-for="item in catalog.data.items"
          :key="item.id"
          class="rf-card"
          :class="{ selected: item.id === active }"
          :disabled="catalog.loading"
          @click="emit('open', item.id)"
        >
          <span>
            <strong>{{ item.title }}</strong>
            <small>v{{ item.version }}</small>
          </span>
          <small>{{ item.preview }}</small>
        </button>
      </div>
      <Pager
        :data="catalog.data"
        :title="label"
        :busy="catalog.loading"
        :model-value="catalog.data.page"
        @update:model-value="emit('page', $event)"
      />
    </template>
  </aside>
</template>
<style scoped>
.document-list {
  gap: 10px;
}
.limits,
.rf-card span {
  display: flex;
  align-items: baseline;
  gap: 8px;
  justify-content: space-between;
}
.limits select {
  flex: 1;
}
.rf-card span small {
  flex: none;
  font-variant-numeric: tabular-nums;
}
.rf-card > small {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  padding-top: 3px;
}
</style>
