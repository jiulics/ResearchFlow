<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import { label, describe, type Target, type Reuse, type Selections } from './targets'
import { decision, type Selection } from './commit'
import type { Pair } from './pairing'
import PairChoice from './PairChoice.vue'
const props = defineProps<{ pairs: Pair[]; entries: Target[]; choices: Reuse[] }>()
const selected = defineModel<Selection>('selected', { required: true })
const reuse = defineModel<Selections>('reuse', { required: true })
const pending = computed(() => props.pairs.filter((pair) => !decision(pair, selected.value)).length)
const list = ref<HTMLElement>()
const page = ref(0)
const pageSize = 12
const pageCount = computed(() => Math.ceil(props.pairs.length / pageSize))
const visible = computed(() =>
  props.pairs.slice(page.value * pageSize, (page.value + 1) * pageSize),
)
async function turn(index: number) {
  page.value = index
  await nextTick()
  list.value?.scrollTo({ top: 0 })
}
async function locatePending() {
  const index = props.pairs.findIndex((pair) => !decision(pair, selected.value))
  if (index === -1) return
  await turn(Math.floor(index / pageSize))
  list.value?.querySelector<HTMLSelectElement>('article.unresolved select')?.focus()
}
function selectReuse(key: string, event: Event) {
  reuse.value[key] = Number((event.target as HTMLSelectElement).value)
}
</script>

<template>
  <section class="pairing" aria-label="PDF 配对预览">
    <header>
      <strong>PDF 配对 · {{ pairs.length }} 份</strong>
      <small role="status">{{ pending ? '待核对 ' + pending + ' 份' : '已核对，可调整' }}</small>
    </header>
    <small>导入后，新 PDF 会成为当前版本。原有笔记、标签和旧版本都会保留。</small>
    <nav v-if="pageCount > 1" aria-label="分页核对">
      <button type="button" class="btn" :disabled="page === 0" @click="turn(page - 1)">
        上一组
      </button>
      <small>{{ page + 1 }} / {{ pageCount }}</small>
      <button type="button" class="btn" :disabled="page + 1 === pageCount" @click="turn(page + 1)">
        下一组
      </button>
      <button type="button" class="btn" v-if="pending" @click="locatePending">定位待核对项</button>
    </nav>
    <div class="choices" ref="list">
      <label v-for="{ target, options, defaultId } in choices" :key="target.key">
        同名书目 · {{ describe(target) }}
        <select :value="reuse[target.key] ?? defaultId" @change="selectReuse(target.key, $event)">
          <option value="0">单独保留这条书目</option>
          <option v-for="option in options" :key="option.id!" :value="option.id">
            沿用 {{ label(option) }}
          </option>
        </select>
      </label>
      <PairChoice
        v-for="pair in visible"
        :key="pair.pdf.sha256"
        :pair="pair"
        :entries="entries"
        :choice="decision(pair, selected)"
        @choose="selected[pair.pdf.sha256] = $event"
      />
    </div>
  </section>
</template>

<style scoped>
.pairing,
.choices {
  display: grid;
  gap: 8px;
  min-width: 0;
  grid-template-columns: minmax(0, 1fr);
}
.pairing > small {
  line-height: 1.55;
  color: var(--body);
}
header,
nav {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}
header strong {
  font-size: 15px;
}
header small {
  color: #24519b;
}
.choices {
  max-height: min(36dvh, 325px);
  overflow-y: auto;
  scrollbar-gutter: stable;
  padding-right: 2px;
}
</style>
