<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, FolderOpen, Link2, Plus, Unlink } from '@lucide/vue'
import { errorText } from '../../api/http'
import { send } from '../shared'
import { names, type Kind, type Summary } from './models'
import { caption, target } from './links'
import { usePage, useSearch } from './requests'
import Pager from './Pager.vue'
import './resources.css'

const props = defineProps<{ project: number; counts: Record<Kind, number> }>()
const emit = defineEmits<{ changed: [] }>()
const route = useRoute()
const router = useRouter()
const kind = computed<Kind>(() => {
  const value = String(route.query.section)
  return Object.hasOwn(names, value) ? (value as Kind) : 'papers'
})
const title = computed(() => names[kind.value])
const editable = computed(() => kind.value !== 'notes' && kind.value !== 'reports')
const adding = ref(false)
const acting = ref(false)
const error = ref('')
const message = ref('')
const { input, query } = useSearch()
function select(key: Kind) {
  router.replace({ query: { section: key } })
}
function reset() {
  input.value = ''
  message.value = error.value = ''
}
watch(kind, () => {
  adding.value = false
  reset()
})
watch(adding, reset)
const { data, page, reload, busy, failure } = usePage<Summary>(() => {
  const params = new URLSearchParams({
    project_id: String(props.project),
    scope: adding.value ? 'available' : 'linked',
    q: query.value,
  })
  return '/projects/resources/' + kind.value + '?' + params
})
async function toggle(row: Summary) {
  const linked = adding.value
  if (!linked && !confirm('将「' + row.name + '」移出本项目？原始记录会保留。')) return
  const current = kind.value
  acting.value = true
  message.value = error.value = ''
  try {
    await send(
      '/projects/' + props.project + '/resources/' + current,
      { id: row.id, linked },
      'PUT',
    )
    emit('changed')
    if (current === kind.value) {
      message.value = (linked ? '已关联' : '已移出') + '「' + row.name + '」'
      await reload()
    }
  } catch (e) {
    error.value = errorText(e)
  } finally {
    acting.value = false
  }
}
defineExpose({ reload })
</script>
<template>
  <section class="panel project-panel project-resources" aria-label="项目资料">
    <div class="section-head">
      <h2>
        <FolderOpen />
        项目资料
      </h2>
      <button v-if="editable" class="text-button" :disabled="acting" @click="adding = !adding">
        <template v-if="adding">
          <ArrowLeft />
          返回已关联
        </template>
        <template v-else>
          <Plus />
          关联{{ title }}
        </template>
      </button>
      <RouterLink v-else class="text-button" :to="kind === 'notes' ? '/knowledge' : '/reports'">
        管理{{ title }}
      </RouterLink>
    </div>
    <div class="resource-types" role="group" aria-label="资料类型">
      <button
        v-for="(name, key) in names"
        :key="key"
        :disabled="acting"
        :aria-pressed="kind === key"
        @click="select(key)"
      >
        {{ name }}
        <span>{{ counts[key] }}</span>
      </button>
    </div>
    <div class="resource-search">
      <strong>{{ adding ? '可关联' : '项目' }}{{ title }}</strong>
      <input
        type="search"
        maxlength="500"
        v-model="input"
        :aria-label="'搜索项目' + title"
        :placeholder="'搜索' + title"
      />
    </div>
    <p v-if="kind === 'jobs'" class="footnote">
      按本地记录显示状态。已取回的结果可在「实验」中单独关联。
    </p>
    <p v-else-if="!editable" class="footnote">
      在{{ title }}编辑页选择此项目并保存，即可在这里查看。
    </p>
    <p v-if="failure || error" class="notice error" role="alert">{{ failure || error }}</p>
    <p v-if="message" class="footnote" role="status">{{ message }}</p>
    <div v-if="data" :aria-busy="busy || acting" :inert="busy || acting">
      <div class="project-line" v-for="item in data.items" :key="item.id">
        <component
          :is="target(kind, item) ? 'RouterLink' : 'div'"
          class="project-label"
          :to="target(kind, item)"
        >
          <strong :title="item.name">{{ item.name }}</strong>
          <small :title="caption(kind, item)">{{ caption(kind, item) }}</small>
          <small v-if="item.result_count">已取回 {{ item.result_count }} 份结果</small>
        </component>
        <button
          v-if="editable && adding"
          class="text-button"
          :aria-label="'关联 ' + item.name"
          @click="toggle(item)"
        >
          <Link2 />
          关联
        </button>
        <button
          v-else-if="editable"
          class="icon"
          :aria-label="'移出项目 ' + item.name"
          title="移出项目"
          @click="toggle(item)"
        >
          <Unlink />
        </button>
      </div>
      <p v-if="!data.total" class="project-empty">
        {{
          query
            ? '没有匹配的' + title
            : adding
              ? '暂无其他可关联的' + title
              : '项目中还没有' + title
        }}
        <button v-if="!query && editable && !adding" class="btn" @click="adding = true">
          <Link2 />
          从本地选择{{ title }}
        </button>
      </p>
      <Pager :data="data" :busy="busy" :title="title" v-model="page" />
    </div>
  </section>
</template>
