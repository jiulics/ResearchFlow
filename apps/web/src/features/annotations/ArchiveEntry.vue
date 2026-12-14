<script setup lang="ts">
import { LocateFixed, History } from '@lucide/vue'
import { kinds } from '../reader/annotations'
import type { Tag } from '../../types/library'
import { locationOf, originOf, type Annotation } from './records'
import LabelChips from './LabelChips.vue'

defineProps<{ item: Annotation; tags: Tag[] }>()
const selected = defineModel<Set<number>>({ required: true })
</script>

<template>
  <article
    class="archive-entry"
    :class="{ checked: selected.has(item.id) }"
    :data-annotation-id="item.id"
  >
    <input
      type="checkbox"
      :aria-label="'选择批注 #' + item.id"
      v-model="selected"
      :value="item.id"
    />
    <div class="archive-body">
      <div class="archive-title">
        <RouterLink :to="{ path: '/library', query: { paper: item.reader_id } }">
          {{ item.title }}
        </RouterLink>
        <small v-if="item.version_id">
          {{ item.version_id === item.current_version_id ? '当前版本' : '历史版本' }} #{{
            item.version_id
          }}
        </small>
      </div>
      <blockquote v-if="item.quote" :style="{ borderColor: item.color }">
        {{ item.quote }}
      </blockquote>
      <p v-if="item.text">{{ item.text }}</p>
      <div class="rf-actions">
        <small>第 {{ item.page }} 页 · {{ kinds[item.kind] }}</small>
        <LabelChips :tags="tags" :ids="item.tag_ids" />
        <small v-if="!item.tag_ids?.length">未加标签</small>
        <RouterLink v-if="item.origin" class="archive-origin" :to="originOf(item)">
          <History />
          原始出处 · PDF #{{ item.origin.version_id }} 第 {{ item.origin.page }} 页
        </RouterLink>
      </div>
    </div>
    <RouterLink v-if="item.version_id" class="text-button" :to="locationOf(item)">
      <LocateFixed />
      定位原文
    </RouterLink>
    <small v-else>未关联 PDF</small>
  </article>
</template>
