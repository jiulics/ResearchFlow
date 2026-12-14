<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { X } from '@lucide/vue'
import NotePreview from './NotePreview.vue'
import type { NoteSelection } from '../types'
import './sources.css'
defineProps<{ selection: NoteSelection }>()
defineEmits<{ close: [] }>()
const dialog = ref<HTMLDialogElement>()
onMounted(() => dialog.value?.showModal())
</script>
<template>
  <dialog class="citation-dialog" aria-label="笔记原文" ref="dialog" @close="$emit('close')">
    <header class="rf-actions">
      <h2>笔记原文</h2>
      <button class="icon" aria-label="关闭原文" @click="dialog?.close()"><X /></button>
    </header>
    <NotePreview :selection="selection" />
  </dialog>
</template>
