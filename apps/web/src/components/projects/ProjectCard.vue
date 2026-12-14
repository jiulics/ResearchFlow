<script setup lang="ts">
import {
  Archive,
  ArchiveRestore,
  Pencil,
  Trash2,
  RotateCcw,
  BookOpen,
  FlaskConical,
  ArrowUpRight,
} from '@lucide/vue'
import type { Card } from '../../features/projects/models'
import { displayDate } from '../../utils/display'
const { project } = defineProps<{ project: Card; busy: boolean }>()
const emit = defineEmits<{ edit: []; archive: []; remove: []; restore: [] }>()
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
    <h2 v-if="project.deleted_at">{{ project.name }}</h2>
    <h2 v-else>
      <RouterLink class="project-name" :to="'/projects/' + project.id">
        {{ project.name }}
        <ArrowUpRight />
      </RouterLink>
    </h2>
    <p v-if="project.description">{{ project.description }}</p>
    <div v-if="project.tags.length" class="tools-row">
      <span v-for="tag in project.tags" :key="tag" class="badge">{{ tag }}</span>
    </div>
    <div v-if="project.tasks" class="project-progress">
      <progress
        :aria-label="'研究计划 ' + project.name"
        :value="project.completed"
        :max="project.tasks"
      />
      <span>{{ project.completed }} / {{ project.tasks }} 项完成</span>
    </div>
    <div v-if="!project.deleted_at" class="tools-row">
      <RouterLink class="text-button" :to="'/library?project=' + project.id">
        <BookOpen />
        {{ project.paper_count }} 篇文献
      </RouterLink>
      <RouterLink class="text-button" :to="'/projects/' + project.id + '?section=runs'">
        <FlaskConical />
        {{ project.run_count }} 次实验
      </RouterLink>
      <RouterLink class="text-button" :to="'/projects/' + project.id">
        项目首页
        <ArrowUpRight />
      </RouterLink>
    </div>
  </article>
</template>
<style scoped>
.project-name:hover {
  color: var(--blue);
}
.project-name svg {
  vertical-align: middle;
  color: var(--blue);
}
.project-progress {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 13px;
  color: var(--muted);
}
.project-progress progress {
  height: 7px;
  min-width: 0;
  flex: 1;
  accent-color: var(--teal);
}
</style>
