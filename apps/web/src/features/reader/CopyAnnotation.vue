<script setup lang="ts">
import { ref } from 'vue'
import type { Paper } from '../../types/library'
import { json, errorText } from '../../api/http'
import { send } from '../shared'
import type { Mark } from './pdf'
const props = defineProps<{ paper: Paper; page: number; version: number }>()
const entries = ref<Mark[]>([]),
  message = ref('')
const emit = defineEmits<{ refresh: [] }>()
async function load(event: Event) {
  const id = (event.target as HTMLSelectElement).value
  try {
    entries.value = id
      ? await json('/papers/' + props.paper.id + '/annotations?version_id=' + id)
      : []
  } catch (e) {
    message.value = errorText(e)
  }
}
async function copy(mark: Mark) {
  try {
    await send('/papers/' + props.paper.id + '/annotations', {
      kind: 'note',
      quote: mark.quote,
      text: '引自旧版第 ' + mark.page + ' 页 · ' + mark.text,
      version_id: props.version,
      page: props.page,
    })
    emit('refresh')
    message.value = '已复制至本页，保留旧版原始标注'
  } catch (e) {
    message.value = errorText(e)
  }
}
</script>
<template>
  <details v-if="paper.versions.length > 1">
    <summary>引用其他版本的批注</summary>
    <select aria-label="来源版本" @change="load">
      <option value="">选择来源版本</option>
      <option v-for="v in paper.versions.filter((x) => x.id !== version)" :value="v.id" :key="v.id">
        #{{ v.id }} {{ v.filename }}
      </option>
    </select>
    <p v-for="m in entries" :key="m.id">
      {{ m.quote || m.text }}
      <button class="btn" @click="copy(m)">复制到第 {{ page }} 页</button>
    </p>
    <small>{{ message }}</small>
  </details>
</template>
