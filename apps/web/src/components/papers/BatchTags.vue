<script setup lang="ts">
import { ref } from 'vue'
import { Tags, X } from '@lucide/vue'
import { errorText } from '../../api/http'
import { send } from '../../features/shared'
import { useCatalog } from '../../stores/catalog'
import type { Paper } from '../../types/library'

defineProps<{ items: Paper[] }>()
const selected = defineModel<number[]>()
const db = useCatalog()
const tag = ref<number>()
const busy = ref(false)
const message = ref('')
const error = ref('')
function close() {
  selected.value = undefined
  error.value = ''
}
async function change(mode: 'add' | 'remove') {
  if (!selected.value?.length || !tag.value) return
  const action = mode === 'add' ? '添加' : '移除'
  const name = db.tags.find((t) => t.id === tag.value)?.name
  if (
    !window.confirm(
      '为选中的 ' + selected.value.length + ' 篇文献' + action + '标签「' + name + '」？',
    )
  )
    return
  busy.value = true
  error.value = message.value = ''
  try {
    const result = await send<{ changed: number }>('/papers/batch-tags', {
      tag_id: tag.value,
      paper_ids: selected.value,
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
    <button v-if="!selected" class="text-button" @click="selected = []">
      <Tags />
      批量标签
    </button>
    <template v-else>
      <button
        class="text-button"
        :disabled="busy || items.length > 10000"
        @click="selected = items.map((p) => p.id)"
      >
        全选结果
      </button>
      <button class="text-button" :disabled="busy" @click="selected = []">清空</button>
      <small>已选 {{ selected.length }} 篇</small>
      <select v-if="db.tags.length" v-model="tag" aria-label="批量选择标签" :disabled="busy">
        <option :value="undefined" disabled>选择标签</option>
        <option v-for="t in db.tags" :key="t.id" :value="t.id">{{ t.name }}</option>
      </select>
      <small v-else>请先在左侧添加标签</small>
      <button
        class="text-button"
        :disabled="!tag || !selected.length || busy"
        @click="change('add')"
      >
        添加标签
      </button>
      <button
        class="text-button"
        :disabled="!tag || !selected.length || busy"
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
