<script setup lang="ts">
import { ref } from 'vue'
import { errorText, json } from '../../api/http'
import { anchor, columnNames, layoutNames, type Layout } from './parallel'
import type { Mark } from './pdf'

const props = defineProps<{ base: string }>()
const emit = defineEmits<{ jump: [page: number, mark?: Mark] }>()
const query = ref('')
const matches = ref<{ page: number; snippet: string }[]>([])
const paragraphs = ref<{ mark: Mark; label: string }[]>([])
const selected = ref(0)
const busy = ref(false)
const status = ref('')
let submitted = ''

function normalize(text: string) {
  return text
    .normalize('NFKC')
    .replace(/\u00ad/g, '')
    .replace(/([\u3400-\u9fff])\s+(?=[\u3400-\u9fff])/g, '$1')
    .replace(/\s+/g, ' ')
    .trim()
    .toLowerCase()
}

async function search() {
  busy.value = true
  matches.value = []
  paragraphs.value = []
  status.value = '正在检索全文…'
  submitted = normalize(query.value)
  try {
    matches.value = await json(props.base + '/search?q=' + encodeURIComponent(submitted))
    status.value = '找到 ' + matches.value.length + ' 页'
  } catch (e) {
    status.value = errorText(e)
  } finally {
    busy.value = false
  }
}

function show(index: number) {
  const { mark, label } = paragraphs.value[index]
  selected.value = index
  status.value = label
  emit('jump', mark.page, mark)
}

async function locate(page: number) {
  busy.value = true
  paragraphs.value = []
  try {
    const data = await json<Layout>(props.base + '/paragraphs/' + page)
    const prefix = '第 ' + page + ' 页 · '
    paragraphs.value = data.items.flatMap((part, index) => {
      if (!part.rects.length || !normalize(part.original).includes(submitted)) return []
      const location = columnNames[part.column] || layoutNames[data.layout]
      const label = prefix + location + ' · 已标出第 ' + (index + 1) + ' 段'
      return [{ mark: anchor(part, page, index), label }]
    })
    if (paragraphs.value.length) return show(0)
    status.value = prefix + layoutNames[data.layout] + ' · 已定位到页面'
    emit('jump', page)
  } catch (e) {
    emit('jump', page)
    status.value = errorText(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="rf-stack">
    <form class="rf-actions" @submit.prevent="search">
      <input v-model="query" placeholder="搜索全文" required />
      <button class="btn" :disabled="busy || !query.trim()">查找</button>
    </form>
    <small role="status">{{ status }}</small>
    <div v-if="paragraphs.length > 1" class="rf-actions">
      <button class="btn" :disabled="selected === 0" @click="show(selected - 1)">上一段</button>
      <small>本页 {{ selected + 1 }} / {{ paragraphs.length }}</small>
      <button
        class="btn"
        :disabled="selected + 1 === paragraphs.length"
        @click="show(selected + 1)"
      >
        下一段
      </button>
    </div>
    <button
      v-for="match in matches"
      :key="match.page"
      class="rf-card"
      :disabled="busy"
      @click="locate(match.page)"
    >
      P.{{ match.page }} · {{ match.snippet }}
    </button>
  </div>
</template>
