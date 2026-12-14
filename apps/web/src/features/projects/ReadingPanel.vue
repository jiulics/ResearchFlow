<script setup lang="ts">
import { ArrowRight, BookOpen, LibraryBig } from '@lucide/vue'
import type { Reading } from './models'
import { stamp } from './links'
defineProps<{ items: Reading[]; project?: number }>()
</script>
<template>
  <section class="panel project-panel" aria-label="最近阅读">
    <div class="section-head">
      <h2>
        <BookOpen />
        最近阅读
      </h2>
      <RouterLink class="text-button" :to="project ? '/library?project=' + project : '/library'">
        文献中心
        <ArrowRight />
      </RouterLink>
    </div>
    <RouterLink
      class="project-line"
      v-for="r in items"
      :key="r.id"
      :to="'/reader/' + r.id + '?version=' + r.version_id + '&page=' + r.page"
    >
      <div class="project-label">
        <strong :title="r.title">{{ r.title }}</strong>
        <small :title="r.filename">
          {{ r.current_id === r.version_id ? '当前版本' : '历史版本' }} #{{ r.version_id }} ·
          {{ stamp(r.updated_at) }}
        </small>
      </div>
      <span class="page-progress">
        <small>{{ r.page }} / {{ r.page_count }} 页</small>
        <progress :value="r.page" :max="r.page_count" aria-label="上次阅读页码" />
      </span>
    </RouterLink>
    <p v-if="!items.length" class="project-empty">
      <LibraryBig />
      打开{{ project ? '项目中的' : '' }} PDF 后，可从上次阅读的位置继续。
    </p>
  </section>
</template>
<style scoped>
.page-progress {
  display: grid;
  justify-items: end;
  gap: 6px;
  flex: none;
}
.page-progress progress {
  width: 72px;
  height: 6px;
  accent-color: var(--teal);
}
</style>
