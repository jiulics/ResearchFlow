<script setup lang="ts">
import { ref } from 'vue'
import { Tags, X } from '@lucide/vue'
import { errorText } from '../../api/http'
import { send } from '../../features/shared'
import { useLibrary } from './catalog'

const selected = defineModel<Set<number>>()
const db = useLibrary()
const tag = ref<number>()
const busy = defineModel<boolean>('busy', { required: true })
const message = ref('')
const error = ref('')
function close() {
  selected.value = undefined
  error.value = ''
}
async function all() {
  busy.value = true
  error.value = ''
  try {
    const ids = await db.selectAll()
    if (ids && selected.value) selected.value = new Set(ids)
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
async function change(mode: 'add' | 'remove') {
  if (!selected.value?.size || !tag.value) return
  const action = mode === 'add' ? '添加' : '移除'
  const name = db.tags.find((t) => t.id === tag.value)?.name
  if (
    !window.confirm(
      '为选中的 ' + selected.value.size + ' 篇文献' + action + '标签「' + name + '」？',
    )
  )
    return
  busy.value = true
  error.value = message.value = ''
  try {
    const result = await send<{ changed: number }>('/papers/batch-tags', {
      tag_id: tag.value,
      paper_ids: [...selected.value],
      mode,
    })
    message.value = '已更新 ' + result.changed + ' 篇文献'
    close()
    await db.reload()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <div class="tools-row batch-tags">
    <button v-if="!selected" class="text-button" @click="selected = new Set()">
      <Tags />
      批量标签
    </button>
    <template v-else>
      <button
        class="text-button"
        :disabled="busy || db.searching || !db.results.total || db.results.total > 10000"
        @click="all"
      >
        全选结果
      </button>
      <button class="text-button" :disabled="busy" @click="selected = new Set()">清空</button>
      <small>已选 {{ selected.size }} 篇</small>
      <select v-if="db.tags.length" v-model="tag" aria-label="批量选择标签" :disabled="busy">
        <option :value="undefined" disabled>选择标签</option>
        <option v-for="t in db.tags" :key="t.id" :value="t.id">{{ t.name }}</option>
      </select>
      <small v-else>请先在左侧添加标签</small>
      <button
        class="text-button"
        :disabled="!tag || !selected.size || busy || db.searching"
        @click="change('add')"
      >
        添加标签
      </button>
      <button
        class="text-button"
        :disabled="!tag || !selected.size || busy || db.searching"
        @click="change('remove')"
      >
        移除标签
      </button>
      <button class="icon" aria-label="结束选择" :disabled="busy" @click="close"><X /></button>
    </template>
    <small v-if="message && !selected" role="status">{{ message }}</small>
    <small v-if="error" role="alert">{{ error }}</small>
  </div>
</template>
