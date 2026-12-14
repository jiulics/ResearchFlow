<script setup lang="ts">
import { ref } from 'vue'
import { useRoute } from 'vue-router'
import { Plus, Folders } from '@lucide/vue'
import { usePage, useSearch } from '../features/projects/requests'
import type { Card } from '../features/projects/models'
import Pager from '../features/projects/Pager.vue'
import type { Project } from '../types/library'
import { libraryApi } from '../api/library'
import { errorText, json } from '../api/http'
import ProjectCard from '../components/projects/ProjectCard.vue'
import ProjectEditor from '../components/projects/ProjectEditor.vue'

const view = ref('active')
const { input: search, query } = useSearch()
search.value = String(useRoute().query.name || '')
const {
  data,
  page,
  busy: loading,
  failure,
  reload,
} = usePage<Card>(
  () => '/projects/catalog?view=' + view.value + '&q=' + encodeURIComponent(query.value),
)
const editor = ref<Project | null>()
const busy = ref(false)
const error = ref('')
async function edit(id: number) {
  busy.value = true
  error.value = ''
  try {
    editor.value = await json<Project>('/projects/' + id)
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
async function update(action?: () => Promise<unknown>) {
  busy.value = true
  error.value = ''
  try {
    await action?.()
    await reload()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
function remove(p: Card) {
  const permanent = !!p.deleted_at
  if (
    window.confirm(
      (permanent ? '彻底删除' : '移至回收站') + '「' + p.name + '」？关联的文献和实验将保留。',
    )
  ) {
    update(() => libraryApi.remove('projects', p.id, permanent))
  }
}
function saved() {
  if (!editor.value) {
    page.value = 1
    view.value = 'active'
    search.value = ''
  }
  update()
}
</script>

<template>
  <div class="page-heading">
    <h1>项目中心</h1>
    <button id="new-project" class="btn primary" @click="editor = null">
      <Plus />
      新建项目
    </button>
  </div>
  <div class="stack">
    <div class="section-head">
      <div class="segment">
        <button
          v-for="(title, key) in { active: '进行中', archive: '已归档', trash: '回收站' }"
          :key="key"
          :aria-pressed="view === key"
          @click="view = key"
        >
          {{ title }}
        </button>
      </div>
      <input
        type="search"
        maxlength="500"
        v-model="search"
        placeholder="搜索项目"
        aria-label="搜索项目"
      />
    </div>
    <p v-if="error || failure" class="notice error" role="alert">{{ error || failure }}</p>
    <div class="project-grid" :inert="loading" :aria-busy="loading">
      <ProjectCard
        v-for="p in data?.items"
        :key="p.id"
        :project="p"
        :busy="busy"
        @edit="edit(p.id)"
        @restore="update(() => libraryApi.restoreProject(p.id))"
        @archive="update(() => libraryApi.project({ archived: !p.archived }, p.id))"
        @remove="remove(p)"
      />
    </div>
    <Pager v-if="data" v-model="page" :data="data" :busy="loading" title="项目" />
    <div v-if="!busy && !loading && !data?.total && !failure" class="panel empty">
      <Folders />
      {{
        search
          ? '没有匹配的项目'
          : view === 'active'
            ? '新建项目，将文献和实验放在一起。'
            : '这里还没有项目。'
      }}
    </div>
  </div>
  <ProjectEditor
    v-if="editor !== undefined"
    :project="editor ?? undefined"
    @close="editor = undefined"
    @saved="saved"
  />
</template>
