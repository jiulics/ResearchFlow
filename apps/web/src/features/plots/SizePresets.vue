<script setup lang="ts">
import { computed } from 'vue'
import type { Style } from './models'
const style = defineModel<Style>({ required: true })
const emit = defineEmits<{ apply: [] }>()
const presets = [
  { name: '单栏', width: 3.5, height: 2.6, font_size: 8, line_width: 1.2 },
  { name: '双栏', width: 7, height: 4.3, font_size: 10, line_width: 1.8 },
  { name: '方形', width: 3.5, height: 3.5, font_size: 8, line_width: 1.2 },
  { name: '演示', width: 8, height: 4.5, font_size: 13, line_width: 2.2 },
]
const active = computed(() =>
  presets.find((item) => item.width === style.value.width && item.height === style.value.height),
)
function apply({ width, height, font_size, line_width }: (typeof presets)[number]) {
  Object.assign(style.value, { width, height, font_size, line_width })
  emit('apply')
}
const mm = (v: number) => (v * 25.4).toFixed(1)
</script>
<template>
  <div class="preset-list" role="group" aria-label="尺寸预设">
    <button
      v-for="preset in presets"
      :key="preset.name"
      type="button"
      :aria-pressed="active === preset"
      :aria-label="preset.name + ' · ' + preset.width + ' in'"
      @click="apply(preset)"
    >
      <i aria-hidden="true" :style="{ aspectRatio: preset.width / preset.height }"></i>
      <span>
        {{ preset.name }}
        <small>{{ preset.width }} × {{ preset.height }} in</small>
      </span>
    </button>
  </div>
  <p class="footnote" aria-live="polite">
    {{ active?.name ?? '自定义' }} · {{ mm(style.width) }} × {{ mm(style.height) }} mm
  </p>
</template>
<style scoped>
.preset-list {
  display: grid;
  gap: 8px;
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
.preset-list button {
  display: flex;
  align-items: center;
  justify-content: flex-start;
  gap: 9px;
  padding: 10px 8px;
  border: 1px solid var(--edge);
  border-radius: 9px;
  text-align: left;
  line-height: 1.35;
  font-size: 14px;
  font-weight: 600;
}
.preset-list button:hover {
  border-color: var(--blue);
}
.preset-list button[aria-pressed='true'] {
  color: var(--blue);
  background: color-mix(in srgb, var(--blue) 8%, var(--surface));
  border-color: var(--blue);
}
small {
  display: block;
  font-weight: 400;
  font-size: 12px;
  color: var(--body);
  margin-top: 3px;
}
i {
  width: 24px;
  border: 1.5px solid currentColor;
  border-radius: 2px;
  flex: none;
  background: repeating-linear-gradient(
    180deg,
    transparent 0 4px,
    color-mix(in srgb, currentColor 15%, transparent) 4px 5px
  );
}
</style>
