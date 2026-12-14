<script setup lang="ts">
import { computed } from 'vue'
import { ChevronLeft, ChevronRight } from '@lucide/vue'
const props = defineProps<{
  data: { total: number; page: number; page_size: number }
  busy: boolean
  title: string
}>()
const page = defineModel<number>({ required: true })
const pages = computed(() => Math.ceil(props.data.total / props.data.page_size))
</script>
<template>
  <nav v-if="pages > 1" class="tools-row project-pager" :aria-label="title + '分页'">
    <button
      type="button"
      class="text-button"
      :disabled="busy || data.page === 1"
      @click="page = data.page - 1"
    >
      <ChevronLeft />
      上一页
    </button>
    <small>第 {{ data.page }} / {{ pages }} 页</small>
    <button
      type="button"
      class="text-button"
      :disabled="busy || data.page === pages"
      @click="page = data.page + 1"
    >
      下一页
      <ChevronRight />
    </button>
  </nav>
</template>
<style scoped>
.project-pager {
  justify-content: center;
  padding-top: 8px;
}
</style>
