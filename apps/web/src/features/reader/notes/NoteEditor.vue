<script setup lang="ts">
import type { DraftEditor } from './useNoteDrafts'

defineProps<{ editor: DraftEditor }>()
defineEmits<{ jump: [page: number] }>()
</script>

<template>
  <div v-if="editor.others.length" class="rf-actions other-notes">
    <small>待保存批注</small>
    <button
      v-for="page in editor.others"
      :key="page"
      class="text-button"
      @click="$emit('jump', page)"
    >
      第 {{ page }} 页
    </button>
  </div>
  <blockquote v-if="editor.quote">{{ editor.quote }}</blockquote>
  <div v-if="editor.text && (editor.quote || editor.changed)" class="rf-actions">
    <button
      v-if="editor.changed"
      class="text-button"
      :disabled="editor.pending"
      @click="editor.replace"
    >
      改用当前选区
    </button>
    <button
      v-if="editor.quote"
      class="text-button"
      :disabled="editor.pending"
      @click="editor.detach"
    >
      移除摘录
    </button>
  </div>
  <textarea
    rows="4"
    aria-label="批注草稿"
    placeholder="记录阅读想法，或在原文中选取一段文字…"
    :value="editor.text"
    :readonly="editor.pending"
    @input="editor.edit(($event.target as HTMLTextAreaElement).value)"
  />
  <small v-if="editor.error" role="alert" class="notice error">
    {{ editor.error }} · 草稿已保留
  </small>
  <small v-if="editor.volatile" role="alert">本窗口暂存空间不足，离开前请先保存批注。</small>
  <small v-else-if="editor.text && !editor.pending">草稿已暂存于本标签页，关闭前请保存。</small>
  <button
    class="btn primary"
    :disabled="editor.pending || !editor.text.trim()"
    @click="editor.save"
  >
    {{ editor.pending ? '正在保存批注…' : '添加批注' }}
  </button>
</template>
<style scoped>
.other-notes {
  max-height: 7rem;
  overflow: auto;
}
</style>
