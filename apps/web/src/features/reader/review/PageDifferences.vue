<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { pageDifferences } from './pageDifferences'

const props = defineProps<{ original: string; translated: string; page: number }>()
const emit = defineEmits<{ locate: [paragraph: number] }>()
const entries = computed(() => pageDifferences(props.original, props.translated))
const offset = ref(0)
const size = 4
const visible = computed(() => entries.value.slice(offset.value, offset.value + size))
watch(
  () => [props.page, props.original, props.translated],
  () => {
    offset.value = 0
  },
)
</script>
<template>
  <section v-if="entries.length" class="term-changes" aria-label="本页标记差异">
    <strong>核对本页的 {{ entries.length }} 项差异</strong>
    <div v-for="(entry, i) of visible" :key="offset + i">
      <span>
        <button v-if="entry.paragraph" class="text-button" @click="emit('locate', entry.paragraph)">
          第 {{ entry.paragraph }} 段
        </button>
        {{ entry.side === 'missing' ? '译文缺少' : '译文多出' }} · {{ entry.kind }}
      </span>
      <code>
        {{ entry.value }}
        <b v-if="entry.count > 1">× {{ entry.count }}</b>
      </code>
    </div>
    <footer v-if="entries.length > size" class="rf-actions">
      <button class="text-button" :disabled="!offset" @click="offset -= size">上一组</button>
      <small>{{ offset + 1 }}–{{ offset + visible.length }} / {{ entries.length }}</small>
      <button
        class="text-button"
        :disabled="offset + size >= entries.length"
        @click="offset += size"
      >
        下一组
      </button>
    </footer>
  </section>
</template>
