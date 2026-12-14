<script setup lang="ts">
import { computed, ref, onMounted, watch, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { libraryApi } from '../../api/library'
import { errorText } from '../../api/http'
import type { Tag } from '../../types/library'
import MarkLabels from '../annotations/MarkLabels.vue'
import { ListFilter, LocateFixed } from '@lucide/vue'
import type { Mark } from './pdf'
import { byPage, colors, kinds } from './annotations'
import './annotations.css'

const props = defineProps<{ marks: Mark[]; page: number }>()
const emit = defineEmits<{
  locate: [mark: Mark]
  edit: [mark: Mark]
  remove: [id: number]
  refresh: []
}>()
const all = ref(false)
const query = ref('')
const color = ref('')
const kind = ref('')
const route = useRoute()
const list = ref<HTMLElement>()
const focused = ref<number>()
const tags = ref<Tag[]>([])
const label = ref(0)
const failure = ref('')
onMounted(async () => {
  try {
    tags.value = await libraryApi.tags()
  } catch (e) {
    failure.value = errorText(e)
  }
})
watch(
  () => [props.marks, route.query.annotation],
  async () => {
    const id = Number(route.query.annotation)
    if (!id || !props.marks.some((m) => m.id === id && m.page === props.page)) return
    focused.value = id
    await nextTick()
    list.value?.querySelector('[data-mark="' + id + '"]')?.scrollIntoView({ block: 'nearest' })
  },
  { immediate: true },
)
const available = computed(() => [
  ...new Set([...Object.keys(colors), ...props.marks.map((m) => m.color)]),
])
const ordered = computed(() => [...props.marks].sort(byPage))
const current = computed(() => ordered.value.filter((m) => m.page === props.page))
const results = computed(() => {
  if (!all.value) return current.value
  const words = query.value.trim().toLowerCase().split(/\s+/)
  return ordered.value.filter((m) => {
    if (color.value && m.color !== color.value) return false
    if (label.value && !m.tag_ids?.includes(label.value)) return false
    if (kind.value && m.kind !== kind.value) return false
    const content = (m.quote + ' ' + m.text).toLowerCase()
    return words.every((word) => content.includes(word))
  })
})
function reset() {
  label.value = 0
  query.value = color.value = kind.value = ''
}
function locate(mark: Mark) {
  focused.value = mark.id
  emit('locate', mark)
}
</script>

<template>
  <section ref="list" class="mark-index" aria-label="批注浏览">
    <div class="section-head">
      <strong>阅读批注</strong>
      <RouterLink to="/annotations">批注总览</RouterLink>
    </div>
    <small v-if="failure" role="alert">{{ failure }}</small>
    <div class="mark-switch" role="group" aria-label="批注范围">
      <button :aria-pressed="!all" @click="all = false">
        本页批注
        <span>{{ current.length }}</span>
      </button>
      <button :aria-pressed="all" @click="all = true">
        <ListFilter />
        批注目录
        <span>{{ marks.length }}</span>
      </button>
    </div>
    <div class="mark-filters" v-if="all">
      <input
        type="search"
        v-model="query"
        aria-label="搜索摘录或批注"
        placeholder="搜索摘录或批注"
      />
      <select v-model="kind" aria-label="批注类型">
        <option value="">全部类型</option>
        <option v-for="(name, key) in kinds" :key="key" :value="key">{{ name }}</option>
      </select>
      <select v-model="color" aria-label="批注颜色">
        <option value="">全部颜色</option>
        <option v-for="value in available" :key="value" :value="value">
          {{ colors[value] || value }}
        </option>
      </select>
      <select v-if="tags.length" v-model="label" aria-label="批注标签" class="mark-label-filter">
        <option :value="0">全部标签</option>
        <option v-for="tag in tags" :key="tag.id" :value="tag.id">{{ tag.name }}</option>
      </select>
      <div class="section-head">
        <small aria-live="polite">当前版本 · {{ results.length }} 条批注</small>
        <button v-if="query || kind || color || label" class="text-button" @click="reset">
          清除筛选
        </button>
      </div>
    </div>
    <template v-else>
      <small>第 {{ page }} 页</small>
      <slot />
    </template>
    <small v-if="all && !results.length">
      {{ marks.length ? '没有匹配的批注，请换个条件试试。' : '这个版本还没有批注。' }}
    </small>
    <article
      v-for="mark in results"
      :key="mark.id"
      class="rf-card mark-entry"
      :data-mark="mark.id"
      :class="{ target: mark.id === focused && mark.page === page }"
      @click="locate(mark)"
    >
      <button class="mark-locate" :aria-label="'定位第 ' + mark.page + ' 页' + kinds[mark.kind]">
        <span
          class="mark-dot"
          :style="{ backgroundColor: mark.color }"
          :title="colors[mark.color] || mark.color"
        ></span>
        <strong>第 {{ mark.page }} 页</strong>
        <small>{{ kinds[mark.kind] }}</small>
        <LocateFixed />
      </button>
      <blockquote v-if="mark.quote" :style="{ borderColor: mark.color }">
        {{ mark.quote }}
      </blockquote>
      <p v-if="mark.text">{{ mark.text }}</p>
      <MarkLabels
        :mark="mark"
        :tags="tags"
        @created="tags.push($event)"
        @refresh="emit('refresh')"
      />
      <div class="rf-actions">
        <button class="text-button" @click.stop="emit('edit', mark)">编辑</button>
        <button class="text-button" @click.stop="emit('remove', mark.id)">删除</button>
      </div>
    </article>
  </section>
</template>
