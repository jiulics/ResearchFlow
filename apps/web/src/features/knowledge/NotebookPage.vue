<script setup lang="ts">
import { useRoute } from 'vue-router'
import Editor from './Editor.vue'
import NotePreview from './citations/NotePreview.vue'
import { fromLink } from './citations/note'
const route = useRoute()
</script>
<template>
  <div v-if="route.query.source" class="rf-stack">
    <RouterLink to="/knowledge">返回知识笔记</RouterLink>
    <NotePreview class="panel" :selection="fromLink(route.query)" />
  </div>
  <Editor v-else kind="note" />
</template>
