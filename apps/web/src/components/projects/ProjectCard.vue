<script setup lang="ts">
import {
  Archive,
  ArchiveRestore,
  Pencil,
  Trash2,
  RotateCcw,
  BookOpen,
  FlaskConical,
} from '@lucide/vue'
import { computed } from 'vue'
import { useCatalog } from '../../stores/catalog'
import type { Project } from '../../types/library'
import { displayDate } from '../../utils/display'
const { project } = defineProps<{ project: Project; busy: boolean }>()
const emit = defineEmits<{ edit: []; archive: []; remove: []; restore: [] }>()
const db = useCatalog()
const count = computed(() => db.papers.filter((p) => p.project_ids.includes(project.id)).length)
const runs = computed(() => db.runs.filter((r) => project.run_ids.includes(r.id)))
</script>

<template>
  <article class="panel project-card" :data-project-id="project.id">
    <div class="section-head">
      <small>
        <i class="color-dot" :style="{ backgroundColor: project.color }"></i>
        {{ displayDate(project.updated_at) }}
      </small>
      <div>
        <template v-if="project.deleted_at">
          <button
            class="icon"
            title="恢复项目"
            aria-label="恢复项目"
            :disabled="busy"
            @click="emit('restore')"
          >
            <RotateCcw />
          </button>
        </template>
        <template v-else>
          <button
            class="icon"
            title="编辑项目"
            aria-label="编辑项目"
            :disabled="busy"
            @click="emit('edit')"
          >
            <Pencil />
          </button>
          <button
            class="icon"
            :title="project.archived ? '取消归档' : '归档项目'"
            :disabled="busy"
            @click="emit('archive')"
          >
            <ArchiveRestore v-if="project.archived" />
            <Archive v-else />
          </button>
        </template>
        <button
          class="icon"
          :title="project.deleted_at ? '彻底删除' : '移至回收站'"
          :disabled="busy"
          @click="emit('remove')"
        >
          <Trash2 />
        </button>
      </div>
    </div>
    <h2>{{ project.name }}</h2>
    <p v-if="project.description">{{ project.description }}</p>
    <div v-if="project.tag_ids.length" class="tools-row">
      <span
        v-for="t in db.tags.filter((item) => project.tag_ids.includes(item.id))"
        :key="t.id"
        class="badge"
      >
        {{ t.name }}
      </span>
    </div>
    <div v-if="!project.deleted_at" class="tools-row">
      <RouterLink class="text-button" :to="'/library?project=' + project.id">
        <BookOpen />
        {{ count }} 篇文献
      </RouterLink>
      <details v-if="runs.length">
        <summary>{{ runs.length }} 次实验</summary>
        <RouterLink
          v-for="run in runs"
          class="text-button"
          :key="run.id"
          :to="'/experiments?run=' + run.id"
        >
          <FlaskConical />
          {{ run.name }}
        </RouterLink>
      </details>
      <small v-else>0 次实验</small>
    </div>
  </article>
</template>
