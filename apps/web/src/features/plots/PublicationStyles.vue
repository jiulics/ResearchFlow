<script setup lang="ts">
import { Palette, Check } from '@lucide/vue'
import { familyNames, usePublication } from './publication'
import type { Style } from './models'
const style = defineModel<Style>({ required: true })
const {
  presets,
  current,
  selected,
  name,
  busy,
  status,
  failure,
  changed,
  choose,
  apply,
  write,
  remove,
  load,
} = usePublication(style)
</script>

<template>
  <section class="panel plot-panel" aria-label="出版样式" :aria-busy="busy">
    <h2>
      <Palette />
      出版样式
    </h2>
    <small class="footnote">一套外观可用于多张图，保留各图的标题、数据与统计设置。</small>
    <template v-if="presets.length">
      <select
        :value="current"
        aria-label="已存出版样式"
        :disabled="busy"
        @change="choose(Number(($event.target as HTMLSelectElement).value))"
      >
        <option v-for="entry in presets" :key="entry.id" :value="entry.id">{{ entry.name }}</option>
      </select>
      <template v-if="selected">
        <div class="preset-card">
          <div class="palette-strip" aria-label="已存样式配色">
            <i
              v-for="(color, i) in selected.appearance.palette"
              :key="i"
              :style="{ background: color }"
            />
          </div>
          <small>
            {{ selected.appearance.width }} × {{ selected.appearance.height }} in ·
            {{ selected.appearance.dpi }} DPI · {{ familyNames[selected.appearance.font_family] }}
            {{ selected.appearance.font_size }} pt
          </small>
        </div>
        <button class="btn" :disabled="busy" @click="apply">
          <Check />
          应用样式
        </button>
      </template>
    </template>
    <label>
      样式名称
      <input
        v-model.trim="name"
        :disabled="busy"
        maxlength="80"
        placeholder="例如 期刊单栏 · 彩色"
      />
    </label>
    <div class="tools-row">
      <button class="text-button" :disabled="busy || !changed" @click="write('create')">
        {{ selected ? '另存新样式' : '保存当前样式' }}
      </button>
      <template v-if="selected">
        <button class="text-button" :disabled="busy || changed || !name" @click="write('replace')">
          更新外观
        </button>
        <button class="text-button" :disabled="busy || !changed" @click="write('rename')">
          重命名
        </button>
        <button class="text-button" :disabled="busy" @click="remove">删除样式</button>
      </template>
    </div>
    <small role="status" v-if="status">{{ status }}</small>
    <div v-if="failure" role="alert" class="notice error">
      {{ failure }}
      <button class="text-button" @click="load">重新载入</button>
    </div>
  </section>
</template>

<style scoped>
select,
input {
  min-width: 0;
  width: 100%;
}
.preset-card {
  display: grid;
  gap: 8px;
  color: var(--body);
}
.palette-strip {
  display: flex;
  gap: 3px;
  height: 12px;
}
.palette-strip i {
  flex: 1;
  border-radius: 2px;
}
</style>
