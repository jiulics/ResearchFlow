<script setup lang="ts">
import { ref, computed, shallowRef } from 'vue'
import { send } from '../../../features/shared'
import { errorText } from '../../../api/http'
import type { Reference } from './preview'
import { libraryTarget, describe, titleKey, type Target } from './targets'

const props = defineProps<{ entries: Target[] }>()
const emit = defineEmits<{ choose: [target: Target] }>()
const details = ref<HTMLDetailsElement>()
const query = ref('')
const pending = ref(false)
const error = ref('')
const matches = shallowRef<Target[]>([])
const local = computed(() => {
  const key = titleKey(query.value)
  const found: Target[] = []
  for (const item of props.entries) {
    if (item.record.trashed || (key && !titleKey(describe(item)).includes(key))) continue
    found.push(item)
    if (found.length === 10) break
  }
  return found
})
let request = 0
function reset() {
  request++
  matches.value = []
  pending.value = false
  error.value = ''
}
async function search() {
  const ticket = ++request
  pending.value = true
  error.value = ''
  try {
    const result = await send<{ items: Reference[] }>('/papers/search', {
      filters: { search: query.value.trim() },
    })
    if (ticket !== request) return
    matches.value = result.items.map((record) =>
      libraryTarget({ ...record, trashed: false, filenames: [] }),
    )
    if (!matches.value.length) error.value = '库内没有找到相关题录'
  } catch (e) {
    if (ticket === request) error.value = errorText(e)
  } finally {
    if (ticket === request) pending.value = false
  }
}
function choose(target: Target) {
  emit('choose', target)
  if (details.value) details.value.open = false
}
</script>

<template>
  <details ref="details">
    <summary>查找其他题录</summary>
    <div class="lookup">
      <input
        type="search"
        aria-label="按题名或编号查找题录"
        placeholder="题名、DOI 或 arXiv 编号"
        v-model="query"
        @input="reset"
        @keydown.enter.prevent="search"
      />
      <button type="button" class="btn" @click="search" :disabled="pending">
        {{ pending ? '查找中' : '查文献库' }}
      </button>
    </div>
    <small v-if="error" role="status">{{ error }}</small>
    <div v-if="local.length || matches.length" class="results">
      <button
        type="button"
        v-for="item in [...local, ...matches]"
        :key="item.key"
        @click="choose(item)"
      >
        {{ item.entry ? '本批书目 · ' : '' }}{{ describe(item) }}
      </button>
    </div>
  </details>
</template>

<style scoped>
summary {
  cursor: pointer;
  color: var(--accent, #2855eb);
  font-size: 13px;
}
.lookup {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 8px 0;
}
.lookup input {
  min-width: 0;
  margin: 0;
}
.lookup button {
  flex: none;
}
.results {
  max-height: 140px;
  overflow: auto;
  display: grid;
  gap: 4px;
}
.results button {
  background: #f4f7fc;
  text-align: left;
  border: none;
  border-radius: 6px;
  line-height: 1.5;
  padding: 8px;
  color: inherit;
  cursor: pointer;
  overflow-wrap: anywhere;
}
.results button:hover {
  background: #e8efff;
}
</style>
