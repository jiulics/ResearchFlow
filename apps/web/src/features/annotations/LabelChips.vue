<script setup lang="ts">
import { computed } from 'vue'
import type { Tag } from '../../types/library'
const props = defineProps<{ tags: Tag[]; ids?: number[] }>()
const active = computed(() => props.tags.filter((tag) => props.ids?.includes(tag.id)))
</script>
<template>
  <span v-for="tag in active" :key="tag.id" class="annotation-chip" :style="{ '--tag': tag.color }">
    <i aria-hidden="true" />
    {{ tag.name }}
  </span>
</template>
<style scoped>
.annotation-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 1px 8px;
  font-size: 12px;
  color: var(--ink);
  border-radius: 7px;
  background: color-mix(in srgb, var(--tag) 12%, var(--surface));
  overflow-wrap: anywhere;
  max-width: 100%;
}
.annotation-chip i {
  width: 7px;
  height: 7px;
  background: var(--tag);
  border-radius: 50%;
  flex: none;
}
</style>
