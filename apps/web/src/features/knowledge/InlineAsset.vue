<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { loadImage } from './media'
const props = defineProps<{ id: number; caption: string }>()
const url = ref(''),
  missing = ref(false)
let disposed = false
onMounted(async () => {
  try {
    url.value = await loadImage(props.id)
    if (disposed) URL.revokeObjectURL(url.value)
  } catch {
    missing.value = true
  }
})
onBeforeUnmount(() => {
  disposed = true
  URL.revokeObjectURL(url.value)
})
</script>
<template>
  <figure>
    <img v-if="url" :src="url" :alt="caption" />
    <small v-if="missing">找不到该图片</small>
    <figcaption>{{ caption }}</figcaption>
  </figure>
</template>
<style scoped>
figure {
  margin: 12px 0;
  text-align: center;
}
img {
  max-width: 100%;
  max-height: 540px;
}
figcaption {
  font-size: 13px;
  color: var(--muted);
}
</style>
