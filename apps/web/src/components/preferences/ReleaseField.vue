<script setup lang="ts">
import { ref } from 'vue'
import { Check, Copy } from '@lucide/vue'

const props = defineProps<{ label: string; value: string }>()
const field = ref<HTMLTextAreaElement>()
const feedback = ref('')

async function copy() {
  try {
    await navigator.clipboard.writeText(props.value)
    feedback.value = '已复制'
  } catch {
    field.value?.focus()
    field.value?.select()
    feedback.value = '已选中，请按 Ctrl+C 复制。'
  }
}
</script>

<template>
  <div>
    <div class="section-head">
      <strong>{{ label }}</strong>
      <button
        class="text-button"
        :aria-label="label === 'SHA-256' ? '复制 SHA-256' : '复制发布页网址'"
        @click="copy"
        @blur="feedback = ''"
      >
        <Check v-if="feedback === '已复制'" />
        <Copy v-else />
        <span role="status">{{ feedback || '复制' }}</span>
      </button>
    </div>
    <textarea
      ref="field"
      :aria-label="label"
      readonly
      :value="value"
      rows="2"
      @focus="field?.select()"
      @blur="feedback = ''"
    ></textarea>
  </div>
</template>

<style scoped>
strong {
  font-size: 14px;
}
textarea {
  width: 100%;
  display: block;
  field-sizing: content;
  resize: vertical;
  line-height: 1.5;
  font-family: var(--mono);
  background: var(--soft);
  border-color: var(--edge);
  overflow-wrap: anywhere;
}
</style>
