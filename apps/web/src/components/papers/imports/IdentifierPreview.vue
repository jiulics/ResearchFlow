<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Check, CircleAlert, Copy } from '@lucide/vue'
import type { useIdentifierImport } from '../../../composables/useIdentifierImport'

const { batch } = defineProps<{ batch: ReturnType<typeof useIdentifierImport> }>()
const { identifiers, lines, excluded, available, results, selected, summary } = batch
const editor = ref<HTMLTextAreaElement>()
const problemsOnly = ref(false)
const limit = ref(30)

const rows = computed(() =>
  lines.value.map(({ line, raw, item, issue, duplicateOf }, index) => {
    const result = item && !duplicateOf ? results.get(item.key) : undefined
    const state = issue ? 'invalid' : duplicateOf ? 'repeat' : (result?.phase ?? 'ready')
    const message = issue ?? (duplicateOf ? '同第 ' + duplicateOf + ' 行' : result?.message)
    const problem = state === 'invalid' || state === 'failed'
    const done = state === 'added' || state === 'existing'
    return { line, raw, item, index, state, message, problem, done }
  }),
)
const duplicates = computed(() => rows.value.filter((row) => row.state === 'repeat').length)
const invalid = computed(() => rows.value.filter((row) => row.state === 'invalid').length)
const problems = computed(() => rows.value.filter((row) => row.problem))
const shown = computed(() =>
  problemsOnly.value && problems.value.length ? problems.value : rows.value,
)

watch(identifiers, () => {
  limit.value = 30
  problemsOnly.value = false
})
watch(problemsOnly, () => {
  limit.value = 30
})

function focusLine(line: number) {
  const field = editor.value
  if (!field) return
  const parts = identifiers.value.split('\n')
  const start = parts.slice(0, line - 1).reduce((sum, part) => sum + part.length + 1, 0)
  field.focus()
  field.setSelectionRange(start, start + parts[line - 1].length)
  if (field.scrollHeight <= field.clientHeight) return

  // Selecting a range does not reveal it in Chromium. Measure wrapped lines at the editor width.
  const measure = field.cloneNode(false) as HTMLTextAreaElement
  measure.removeAttribute('name')
  measure.style.cssText =
    'position:absolute;visibility:hidden;height:0;min-height:0;overflow-y:scroll'
  measure.style.width = field.offsetWidth + 'px'
  measure.value = field.value.slice(0, start) + ' '
  field.after(measure)
  field.scrollTop = measure.scrollHeight - field.clientHeight / 2
  measure.remove()
}
function toggle(key: string, event: Event) {
  batch.choose(key, (event.target as HTMLInputElement).checked)
}
</script>

<template>
  <label>
    DOI 或 arXiv 编号
    <textarea
      ref="editor"
      v-model="identifiers"
      name="identifiers"
      rows="4"
      required
      placeholder="可混合粘贴编号和链接，每行一条或用逗号分隔"
      spellcheck="false"
    />
  </label>
  <section class="id-preview" aria-label="编号预览">
    <small>先在本机核对。确认后只向 Crossref 或 arXiv 发送勾选的编号，保留明确的版本号。</small>
    <template v-if="rows.length">
      <div class="id-stats">
        <strong>已选 {{ selected.length }} 项</strong>
        <span>重复 {{ duplicates }}</span>
        <span :class="{ warn: invalid }">无效 {{ invalid }}</span>
        <button v-if="available.length" type="button" @click="batch.chooseAll">
          {{ available.length === selected.length ? '取消全选' : '全选有效项' }}
        </button>
        <button
          v-if="problems.length"
          type="button"
          :aria-pressed="problemsOnly"
          @click="problemsOnly = !problemsOnly"
        >
          {{ problemsOnly ? '显示全部' : '仅看问题' }}
        </button>
      </div>
      <ul>
        <li v-for="row in shown.slice(0, limit)" :key="row.index" :data-id-state="row.state">
          <Check v-if="row.done" class="ok" />
          <Copy v-else-if="row.state === 'repeat'" />
          <input
            v-else-if="row.item"
            type="checkbox"
            :checked="!excluded.has(row.item.key)"
            :aria-label="'导入 ' + row.item.value"
            @change="toggle(row.item.key, $event)"
          />
          <CircleAlert v-else class="warn" />
          <button
            type="button"
            :aria-label="'定位第 ' + row.line + ' 行'"
            @click="focusLine(row.line)"
          >
            第 {{ row.line }} 行
          </button>
          <div>
            <span v-if="row.item" class="kind">{{ row.item.kind }}</span>
            <code>{{ row.item?.value ?? row.raw }}</code>
            <small v-if="row.message" :class="{ warn: row.problem, ok: row.done }">
              {{ row.message }}
            </small>
          </div>
        </li>
        <li v-if="shown.length > limit" class="more">
          <button type="button" @click="limit += 30">
            再显示 {{ Math.min(30, shown.length - limit) }} 项
          </button>
        </li>
      </ul>
      <small v-if="invalid">无效项会跳过。点击行号可定位原文并修改。</small>
    </template>
    <p v-if="summary" role="status">{{ summary }}</p>
  </section>
</template>

<style scoped src="./identifier-preview.css"></style>
