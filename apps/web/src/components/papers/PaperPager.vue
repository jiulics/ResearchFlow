<script setup lang="ts">
defineProps<{ pages: number; busy: boolean }>()
const page = defineModel<number>({ required: true })
</script>
<template>
  <nav v-if="pages > 1" class="tools-row paper-pager" aria-label="结果分页">
    <button class="text-button" :disabled="busy || page === 1" @click="page--">上一页</button>
    <small>第 {{ page }} / {{ pages }} 页</small>
    <button class="text-button" :disabled="busy || page === pages" @click="page++">下一页</button>
  </nav>
</template>
