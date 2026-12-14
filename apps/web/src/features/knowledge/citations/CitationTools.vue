<script setup lang="ts">
import { ref } from 'vue'
import { Quote, Server } from '@lucide/vue'
import type { Citation, Draft } from '../types'
import { insertCitation } from './insert'
import SourcePicker from './SourcePicker.vue'
const props = defineProps<{ editor?: HTMLTextAreaElement }>()
const draft = defineModel<Draft>({ required: true })
const kind = ref<'note' | 'job'>()
function insert(source: Citation, quote: boolean) {
  insertCitation(draft.value, props.editor, source, quote)
  kind.value = undefined
}
</script>
<template>
  <div class="rf-actions">
    <button class="btn" @click="kind = 'note'">
      <Quote />
      引用笔记
    </button>
    <button class="btn" @click="kind = 'job'">
      <Server />
      引用训练任务
    </button>
  </div>
  <SourcePicker
    v-if="kind"
    :kind="kind"
    :project="draft.project_id"
    :exclude="draft.id"
    @insert="insert"
    @close="kind = undefined"
  />
</template>
