<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import { Plus } from '@lucide/vue'
import { acceptTerm, original, quick } from './useGlossary'
import { createForm, propose } from './quickTerm'
import type { Glossary } from './cache'

const props = defineProps<{ entry: Glossary; selection?: string; disabled: boolean }>()
const emit = defineEmits<{ locate: [line: number] }>()
const term = ref<HTMLTextAreaElement>()
const definition = ref<HTMLTextAreaElement>()
const form = computed(() => props.entry.quick)
const plan = computed(() =>
  propose(original(props.entry), form.value?.term ?? '', form.value?.definition ?? ''),
)

async function open() {
  if (props.disabled) return
  const picked = createForm(props.selection)
  if (form.value) {
    if (picked.hint) {
      form.value.hint = picked.hint
      return
    }
    if (form.value.term.trim() && !confirm('将术语原文换成当前 PDF 选词？已填写的译法会保留。'))
      return
    picked.definition = form.value.definition
  }
  quick(props.entry, picked)
  await nextTick()
  if (picked.term) definition.value?.focus()
  else term.value?.focus()
}

function apply() {
  const { body, matches } = plan.value
  if (props.disabled || !form.value || !body) return
  const previous = matches[0]
  if (
    previous &&
    !confirm(
      '更新草稿第 ' +
        previous.line +
        ' 行的译法？\n「' +
        previous.definition +
        '」改为「' +
        form.value.definition.trim() +
        '」。',
    )
  )
    return
  acceptTerm(props.entry, body, !!previous)
}
</script>

<template>
  <button v-if="!form" class="btn" :disabled="disabled" @click="open">
    <Plus />
    添加术语
  </button>
  <section v-else class="rf-stack quick-term" aria-label="添加术语">
    <div class="rf-actions">
      <strong>添加术语</strong>
      <button
        v-if="selection && form.term !== selection.trim()"
        class="text-button"
        :disabled="disabled"
        @click="open"
      >
        带入当前选词
      </button>
    </div>
    <label>
      术语原文
      <textarea
        ref="term"
        v-model="form.term"
        :readonly="disabled"
        rows="1"
        placeholder="手动输入，或在 PDF 中选词"
        @input="form.hint = ''"
      />
    </label>
    <small v-if="form.hint" role="status">{{ form.hint }}</small>
    <label>
      译法
      <textarea ref="definition" v-model="form.definition" :readonly="disabled" rows="1" />
    </label>
    <ul v-if="plan.matches.length" aria-label="已有译法">
      <li v-for="row in plan.matches" :key="row.line">
        <button class="text-button" :disabled="disabled" @click="emit('locate', row.line)">
          定位第 {{ row.line }} 行
        </button>
        {{ row.definition }}
      </li>
    </ul>
    <small v-if="plan.issue" role="status">{{ plan.issue }}</small>
    <small v-if="!plan.issue">先加入草稿，再保存项目术语。只修改全文时可取消添加。</small>
    <div class="rf-actions">
      <button class="btn primary" :disabled="disabled || !plan.body" @click="apply">
        {{ plan.matches.length === 1 ? '更新草稿译法' : '加入草稿' }}
      </button>
      <button class="text-button" @click="quick(entry)">取消添加</button>
    </div>
  </section>
</template>

<style scoped>
.quick-term {
  width: 100%;
  background: var(--soft);
  padding: 12px;
  border-radius: 10px;
}
.quick-term textarea {
  display: block;
  margin-top: 4px;
}
.quick-term ul {
  margin: 0;
  padding: 0;
  list-style: none;
  max-height: 8rem;
  overflow: auto;
}
</style>
