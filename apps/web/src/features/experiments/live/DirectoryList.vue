<script setup lang="ts">
import { computed, ref } from 'vue'
import { ChevronRight, Search, RefreshCw } from '@lucide/vue'
import { recent, type Candidate, type Discovery } from './discovery'
import './directory.css'

const props = defineProps<{
  entries: Discovery
  active: string
  linked: boolean
  scanning: boolean
}>()
const emit = defineEmits<{ select: [item: Candidate]; scan: [] }>()
const list = ref<HTMLDetailsElement>()
const keyword = ref('')
const fresh = ref(false)
const filtered = computed(() => {
  const query = keyword.value.trim().toLowerCase()
  return props.entries.items.filter(
    (item) =>
      (!query || item.path.toLowerCase().includes(query)) &&
      (!fresh.value || recent(item, props.entries.scanned)),
  )
})

function choose(item: Candidate) {
  if (list.value) list.value.open = false
  emit('select', item)
}
function bytes(value: number) {
  if (value < 1024) return value + ' B'
  if (value < 2 ** 20) return (value / 1024).toFixed(1) + ' KiB'
  return (value / 2 ** 20).toFixed(1) + ' MiB'
}
function activity(item: Candidate) {
  if (item.change) return item.change === 'added' ? '新发现' : '已变化'
  return recent(item, props.entries.scanned) ? '近期修改' : ''
}
</script>

<template>
  <details open class="log-directory" ref="list">
    <summary>
      {{ entries.name }} · {{ entries.items.length }} 份候选日志
      <span v-if="active">· 切换实验</span>
    </summary>
    <div class="directory-actions">
      <label class="directory-search">
        <Search />
        <input
          type="search"
          v-model="keyword"
          aria-label="搜索实验目录或日志"
          placeholder="搜索实验目录或日志"
        />
      </label>
      <label class="recent-only">
        <input type="checkbox" v-model="fresh" />
        近 5 分钟修改
      </label>
      <button class="text-button" :disabled="scanning" @click="emit('scan')">
        <RefreshCw />
        {{ linked ? '重新扫描' : '重新选择文件夹' }}
      </button>
    </div>
    <small v-if="entries.partial">
      已达到查找上限，当前列表仅显示部分目录。可选择更具体的实验目录。
    </small>
    <small v-if="entries.oversized || entries.failed">
      <span v-if="entries.oversized">已跳过 {{ entries.oversized }} 份超过 10 MiB 的日志。</span>
      <span v-if="entries.failed">{{ entries.failed }} 个文件或目录暂不可读。</span>
    </small>
    <div class="directory-items" v-if="filtered.length">
      <button
        v-for="item in filtered"
        :key="item.path"
        :aria-pressed="active === item.path"
        :disabled="scanning"
        @click="choose(item)"
      >
        <span class="directory-path">{{ item.path }}</span>
        <small>
          {{ new Date(item.modified).toLocaleString('zh-CN') }} · {{ bytes(item.size) }}
        </small>
        <span class="directory-action">
          <b v-if="activity(item)">{{ activity(item) }}</b>
          {{ active === item.path ? '已选择' : linked ? '跟踪' : '查看' }}
          <ChevronRight />
        </span>
      </button>
    </div>
    <p v-else-if="entries.items.length">没有符合筛选条件的日志。</p>
    <p v-else>未发现 results.csv、metrics.csv 等训练日志。可选择其他目录或直接打开 CSV。</p>
    <small v-if="entries.items.length">
      列表按修改时间排序，更新于 {{ new Date(entries.scanned).toLocaleTimeString('zh-CN') }}。
      {{ linked ? '仅跟踪选中的文件。' : '当前为手动模式，更新后请重新选择文件夹及日志。' }}
    </small>
  </details>
</template>
