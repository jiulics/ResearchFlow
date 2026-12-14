<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { Plus, Folders } from '@lucide/vue'
import { useCatalog } from '../stores/catalog'
import type { Project } from '../types/library'
import { libraryApi } from '../api/library'
import { errorText } from '../api/http'
import ProjectCard from '../components/projects/ProjectCard.vue'
import ProjectEditor from '../components/projects/ProjectEditor.vue'

const db = useCatalog()
const view = ref('active')
const search = ref(String(useRoute().query.name || ''))
const deleted = ref<Project[]>([])
const editor = ref<Project | null>()
const busy = ref(false)
const error = ref('')
const shown = computed(() => {
  const source =
    view.value === 'trash'
      ? deleted.value
      : db.projects.filter((p) => p.archived === (view.value === 'archive'))
  return source.filter((p) =>
    (p.name + ' ' + p.description).toLowerCase().includes(search.value.toLowerCase()),
  )
})
async function update(action?: () => Promise<unknown>) {
  busy.value = true
  error.value = ''
  try {
    await action?.()
    await db.reload()
    deleted.value = await libraryApi.projects(true)
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
function remove(p: Project) {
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
    view.value = 'active'
    search.value = ''
  }
  update()
}
onMounted(() => update())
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
      <input type="search" v-model="search" placeholder="搜索项目" aria-label="搜索项目" />
    </div>
    <p v-if="error || db.error" class="notice error" role="alert">{{ error || db.error }}</p>
    <div class="project-grid">
      <ProjectCard
        v-for="p in shown"
        :key="p.id"
        :project="p"
        :busy="busy"
        @edit="editor = p"
        @restore="update(() => libraryApi.restoreProject(p.id))"
        @archive="update(() => libraryApi.project({ archived: !p.archived }, p.id))"
        @remove="remove(p)"
      />
    </div>
    <div v-if="!busy && !shown.length" class="panel empty">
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
