<script setup lang="ts">
import { computed, ref } from 'vue'
import { argumentName, existingArguments, formatRows, validNumber } from './parameterLines'
import type { Template, Parameter } from './trainingDraft'

const props = defineProps<{ template: Template; manual: string; parameters: Parameter[] }>()
const emit = defineEmits<{ apply: [value: string[]] }>()
const rows = ref(
  props.parameters.map((rule) => ({ rule, selected: true, text: String(rule.value) })),
)
const existing = computed(() => existingArguments(props.template, props.manual))
const lines = computed(() => formatRows(props.template, props.manual, rows.value))
function occupied(rule: Parameter) {
  const name = argumentName(props.template, rule.key)
  return !name || existing.value.has(name)
}
</script>
<template>
  <div class="draft-fields">
    <p class="footnote">
      勾选要添加的参数，已填写的值会保留。{{
        template === 'python' ? '请核对入口脚本支持的参数名。' : ''
      }}
    </p>
    <div class="draft-row" v-for="row in rows" :key="row.rule.key">
      <label class="auto">
        <input
          type="checkbox"
          :checked="row.selected && !occupied(row.rule)"
          :disabled="occupied(row.rule)"
          @change="row.selected = !row.selected"
        />
        {{ row.rule.label }}
        <code>{{ argumentName(template, row.rule.key) }}</code>
      </label>
      <input
        v-model.trim="row.text"
        type="text"
        inputmode="decimal"
        maxlength="24"
        :aria-label="'草稿 · ' + row.rule.label"
        :disabled="!row.selected || occupied(row.rule)"
        :aria-invalid="!validNumber(row.rule, row.text)"
        @keydown.enter.prevent
      />
      <small v-if="occupied(row.rule)">已填写，沿用原值</small>
      <small v-else :class="{ invalid: row.selected && !validNumber(row.rule, row.text) }">
        {{ row.rule.minimum }} 至 {{ row.rule.maximum }}
        {{
          row.rule.step === 1
            ? '，取整数'
            : row.rule.step
              ? '，取 ' + row.rule.step + ' 的倍数'
              : ''
        }}
      </small>
    </div>
    <template v-if="lines.length">
      <p class="footnote">将追加到训练参数</p>
      <pre aria-label="待添加参数">{{ lines.join('\n') }}</pre>
    </template>
    <div>
      <button
        type="button"
        class="btn primary"
        :disabled="!lines.length"
        @click="emit('apply', lines)"
      >
        应用所选参数
      </button>
    </div>
  </div>
</template>
<style scoped>
.draft-fields {
  display: grid;
  gap: 9px;
  min-width: 0;
}
.draft-row {
  display: grid;
  grid-template-columns: minmax(210px, 1fr) minmax(94px, 0.6fr) minmax(134px, 1fr);
  gap: 10px;
  align-items: center;
}
.invalid {
  color: var(--danger, #b43c33);
}
input[aria-invalid='true']:enabled {
  border-color: var(--danger, #b43c33);
}
.draft-fields pre {
  margin: 0;
  max-height: 140px;
}
@media (max-width: 720px) {
  .draft-row {
    grid-template-columns: minmax(0, 1fr);
    gap: 5px;
  }
  .draft-row label {
    flex-wrap: wrap;
  }
}
</style>
