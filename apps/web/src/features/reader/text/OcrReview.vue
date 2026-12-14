<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ChevronDown, ScanSearch } from '@lucide/vue'
import { editorText, findOcrIssues, type OcrIssue } from './ocrReview'

const props = defineProps<{ text: string; disabled: boolean }>()
defineEmits<{ locate: [item: OcrIssue] }>()

const titles = { decimal: '小数点空格', power: '乘号或字母', letter: '字母或数字' }
const limit = 3
const open = ref(false)
const first = ref(0)
const source = computed(() => editorText(props.text))
const issues = computed(() => findOcrIssues(source.value))
const count = computed(() => issues.value.length)
const visible = computed(() => issues.value.slice(first.value, first.value + limit).map(preview))
watch(count, (total) => {
  if (first.value >= total) first.value = Math.max(0, Math.ceil(total / limit) - 1) * limit
})

function preview(item: OcrIssue) {
  const { start, end } = item
  const text = source.value
  return {
    item,
    before: Array.from(
      text
        .slice(Math.max(0, start - 18), start)
        .split('\n')
        .pop() ?? '',
    )
      .slice(-9)
      .join(''),
    selected: text.slice(start, end),
    after: Array.from(text.slice(end, end + 18).split('\n')[0])
      .slice(0, 9)
      .join(''),
  }
}
</script>

<template>
  <section v-if="count || open" class="ocr-check" aria-label="数字与符号核对">
    <button class="toggle" :aria-expanded="open" @click="open = !open">
      <ScanSearch />
      核对数字与符号
      <span>{{ count }} 处</span>
      <ChevronDown />
    </button>
    <div v-if="open" class="matches">
      <small>{{ count ? '点选片段，对照原页手动校订。' : '本页暂未发现可疑片段。' }}</small>
      <button
        v-for="row in visible"
        :key="row.item.start"
        class="match"
        :disabled="disabled"
        @click="$emit('locate', row.item)"
      >
        <span>{{ titles[row.item.kind] }}</span>
        <!-- prettier-ignore -->
        <code>{{ row.before }}<mark>{{ row.selected }}</mark>{{ row.after }}</code>
      </button>
      <div v-if="count > limit" class="groups">
        <button class="text-button" :disabled="first === 0" @click="first -= limit">上一组</button>
        <small>{{ first + 1 }}–{{ first + visible.length }} / {{ count }}</small>
        <button class="text-button" :disabled="first + limit >= count" @click="first += limit">
          下一组
        </button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.ocr-check {
  border: 1px solid var(--edge);
  border-radius: 10px;
  font-size: 13px;
}
.toggle,
.groups {
  display: flex;
  gap: 6px;
  align-items: center;
  justify-content: space-between;
}
.toggle {
  padding: 7px 10px;
  min-height: 42px;
  width: 100%;
  font-weight: 600;
}
.toggle svg {
  color: var(--blue);
}
.toggle[aria-expanded='true'] svg:last-child {
  transform: rotate(180deg);
}
.toggle span {
  margin-left: auto;
  color: var(--muted);
  font-weight: 400;
}
.matches {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 5px;
  padding: 0 10px 10px;
}
.match {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  align-items: center;
  gap: 10px;
  padding: 7px;
  min-height: 38px;
  text-align: left;
  border-radius: 6px;
  color: var(--body);
  background: var(--soft);
}
.match:hover:enabled {
  background: var(--tint);
}
.match code {
  color: var(--ink);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.match mark {
  border-radius: 3px;
  padding-block: 1px;
  background: #ffe8a8;
  color: #563d00;
  font-weight: 650;
}
.groups button {
  min-height: 32px;
  font-size: 13px;
}
</style>
