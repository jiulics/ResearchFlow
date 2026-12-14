<script setup lang="ts">
import { computed } from 'vue'
import { LibraryBig, Search, Tags, Tag, ChevronLeft, ChevronRight } from '@lucide/vue'
import { kinds } from '../reader/annotations'
import ArchiveEntry from './ArchiveEntry.vue'
import NewLabel from './NewLabel.vue'
import BatchToolbar from './BatchToolbar.vue'
import { useArchive } from './useArchive'
import '../workspace.css'
import './archive.css'

const { filters, tags, projects, selected, results, busy, error, load, search, reset } =
  useArchive()
const pages = computed(() => Math.ceil(results.value.total / results.value.page_size))
function pick(label: number) {
  filters.tag = label
  search()
}
</script>

<template>
  <header class="page-heading">
    <h1>批注总览</h1>
    <RouterLink class="btn" to="/library">
      <LibraryBig />
      文献中心
    </RouterLink>
  </header>
  <section class="rf-grid rf-stack annotation-archive">
    <aside class="panel annotation-labels">
      <h2>批注标签</h2>
      <div class="label-list">
        <button :aria-pressed="filters.tag === 0" @click="pick(0)">
          <Tags />
          全部批注
        </button>
        <button :aria-pressed="filters.tag === -1" @click="pick(-1)">
          <Tag />
          未加标签
        </button>
        <button
          v-for="tag in tags"
          :key="tag.id"
          @click="pick(tag.id)"
          :aria-pressed="filters.tag === tag.id"
        >
          <i class="color-dot" :style="{ backgroundColor: tag.color }" />
          {{ tag.name }}
        </button>
      </div>
      <NewLabel @created="tags.push($event)" />
    </aside>
    <section class="panel rf-stack archive-results">
      <form class="rf-actions" @submit.prevent="search">
        <input
          type="search"
          aria-label="搜索全部批注"
          placeholder="题名、摘录、备注或标签"
          v-model="filters.q"
          maxlength="1000"
        />
        <button class="btn primary">
          <Search />
          查找
        </button>
        <button type="button" class="text-button" @click="reset">清除筛选</button>
      </form>
      <div class="rf-actions">
        <select
          v-if="projects.length"
          v-model="filters.project"
          @change="search"
          aria-label="所属项目"
        >
          <option :value="0">所有项目</option>
          <option v-for="project in projects" :key="project.id" :value="project.id">
            {{ project.name }}
          </option>
        </select>
        <select v-model="filters.kind" @change="search" aria-label="批注类型">
          <option value="">全部类型</option>
          <option v-for="(name, key) in kinds" :key="key" :value="key">{{ name }}</option>
        </select>
        <select v-model="filters.order" @change="search" aria-label="批注排序">
          <option value="recent">最近更新</option>
          <option value="paper">按文献与页码</option>
        </select>
        <small role="status" class="annotation-count">
          {{ busy ? '检索中…' : results.paper_count + ' 篇文献 · ' + results.total + ' 条批注' }}
        </small>
      </div>
      <p v-if="error" role="alert" class="notice error">{{ error }}</p>
      <template v-else>
        <BatchToolbar
          v-if="results.total"
          v-model="selected"
          :tags="tags"
          :ids="results.items.map((m) => m.id)"
          :loading="busy"
          @changed="load(results.page)"
        />
        <div v-if="!results.total && !busy" class="no-annotations">
          <Tags />
          <h2>没有找到批注</h2>
          <p>更换筛选条件，或在阅读器里选中原文添加高亮、下划线或笔记。</p>
          <RouterLink to="/library">前往文献中心</RouterLink>
        </div>
        <ArchiveEntry
          v-for="item in results.items"
          :key="item.id"
          :item="item"
          :tags="tags"
          v-model="selected"
        />
        <nav class="rf-actions" v-if="pages > 1" aria-label="批注分页">
          <button
            class="btn"
            :disabled="busy || results.page === 1"
            @click="load(results.page - 1)"
          >
            <ChevronLeft />
            上一页
          </button>
          <small>第 {{ results.page }} / {{ pages }} 页</small>
          <button
            class="btn"
            :disabled="busy || results.page === pages"
            @click="load(results.page + 1)"
          >
            下一页
            <ChevronRight />
          </button>
        </nav>
      </template>
    </section>
  </section>
</template>
