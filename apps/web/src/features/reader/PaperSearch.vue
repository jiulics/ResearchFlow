<script setup lang="ts">
import { ref, watch, onBeforeUnmount } from 'vue'
import { useRoute } from 'vue-router'
import { errorText, json } from '../../api/http'
import { anchor, columnNames, layoutNames, type Layout } from './parallel'
import type { Mark } from './pdf'

const props = defineProps<{ base: string; currentPage: number }>()
const emit = defineEmits<{ jump: [page: number, mark?: Mark] }>()
const query = ref('')
const matches = ref<{ page: number; snippet: string }[]>([])
const paragraphs = ref<{ mark: Mark; label: string }[]>([])
const selected = ref(0)
const busy = ref(false)
const status = ref('')
let submitted = ''
let request = 0
let locatingPage = 0
const route = useRoute()
onBeforeUnmount(() => {
  request++
})
watch(
  () => [route.query.find, route.query.page],
  ([text, target]) => {
    if (typeof text !== 'string' || !text.trim() || Number(target) !== props.currentPage) return
    query.value = text.slice(0, 200)
    submitted = normalize(query.value)
    void locate(props.currentPage)
  },
  { immediate: true, flush: 'post' },
)
watch(
  () => props.currentPage,
  (n) => {
    if (locatingPage === n) return
    request++
    busy.value = false
    paragraphs.value = []
    status.value = ''
  },
)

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
  const token = ++request
  matches.value = []
  paragraphs.value = []
  status.value = '正在检索全文…'
  submitted = normalize(query.value)
  try {
    const found = await json<{ page: number; snippet: string }[]>(
      props.base + '/search?q=' + encodeURIComponent(submitted),
    )
    if (token !== request) return
    matches.value = found
    status.value = '找到 ' + matches.value.length + ' 页'
  } catch (e) {
    if (token === request) status.value = errorText(e)
  } finally {
    if (token === request) busy.value = false
  }
}

function show(index: number) {
  const { mark, label } = paragraphs.value[index]
  selected.value = index
  status.value = label
  emit('jump', mark.page, mark)
}

async function locate(page: number) {
  locatingPage = page
  const token = ++request
  busy.value = true
  paragraphs.value = []
  try {
    const data = await json<Layout>(props.base + '/paragraphs/' + page)
    if (token !== request) return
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
    if (token !== request) return
    emit('jump', page)
    status.value = errorText(e)
  } finally {
    if (token === request) busy.value = false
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
