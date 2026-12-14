<script setup lang="ts">
import { SlidersHorizontal, Save, RotateCcw } from '@lucide/vue'
import { ref } from 'vue'
import { viewStorage } from '../../api/workspaceMode'
import { defaults, palettes, type Style } from './models'
import SizePresets from './SizePresets.vue'
const style = defineModel<Style>({ required: true })
const key = 'researchflow.plot-style.v1'
const saved = ref(viewStorage.getItem(key) !== null)
const status = ref('')
function save() {
  viewStorage.setItem(key, JSON.stringify(style.value))
  saved.value = true
  status.value = '模板已保存在本机'
}
function load() {
  if (saved.value) Object.assign(style.value, defaults(), JSON.parse(viewStorage.getItem(key)!))
  status.value = '已套用模板'
}
function reset() {
  Object.assign(style.value, defaults())
  status.value = '已重置样式'
}
</script>

<template>
  <section class="panel plot-panel">
    <h2>
      <SlidersHorizontal />
      图表样式
    </h2>
    <SizePresets v-model="style" @apply="status = ''" />
    <label>
      中英文字体组合
      <select v-model="style.font_family" aria-label="中英文字体组合">
        <option value="auto">自动搭配</option>
        <option value="sans">无衬线 · Arial 风格</option>
        <option value="serif">衬线 · Times 风格</option>
      </select>
      <small class="footnote">按本机字体匹配，实际字体见预览下方。</small>
    </label>
    <label>
      图题
      <input v-model="style.title" name="plot-title" placeholder="可选" maxlength="120" />
    </label>
    <div class="plot-fields">
      <label>
        横轴
        <input v-model="style.xlabel" placeholder="默认" maxlength="80" />
      </label>
      <label>
        纵轴
        <input v-model="style.ylabel" placeholder="指标名" maxlength="80" />
      </label>
      <label>
        宽度 (in)
        <input type="number" v-model.number="style.width" min="3" max="14" step="0.1" />
      </label>
      <label>
        高度 (in)
        <input type="number" v-model.number="style.height" min="2" max="10" step="0.1" />
      </label>
      <label>
        字号 (pt)
        <input type="number" v-model.number="style.font_size" min="7" max="18" />
      </label>
      <label v-if="style.kind === 'line' || style.kind === 'box'">
        线宽 (pt)
        <input type="number" v-model.number="style.line_width" min="0.5" max="5" step="0.1" />
      </label>
    </div>
    <div class="tools-row">
      <label v-if="style.kind !== 'heatmap'" class="plot-item">
        <input type="checkbox" v-model="style.grid" />
        网格线
      </label>
      <label class="plot-item" v-if="style.kind === 'line'">
        <input type="checkbox" v-model="style.markers" />
        标记点
      </label>
      <select
        v-if="style.kind === 'line' || style.kind === 'scatter'"
        v-model="style.legend"
        aria-label="图例位置"
      >
        <option value="top">顶部图例</option>
        <option value="inside">图内图例</option>
        <option value="hide">隐藏图例</option>
      </select>
    </div>
    <div class="tools-row">
      <button
        v-for="(name, key) in { classic: '经典', contrast: '高对比', gray: '灰阶' }"
        :key="key"
        class="text-button"
        @click="style.palette = [...palettes[key]]"
      >
        {{ name }}
      </button>
    </div>
    <div class="swatches">
      <input
        v-for="(_, i) in style.kind === 'heatmap' ? style.palette.slice(0, 1) : style.palette"
        :key="i"
        type="color"
        v-model="style.palette[i]"
        :aria-label="'系列颜色 ' + (i + 1)"
      />
    </div>
    <small>快速模板 · 同时保存图形、标题与统计设置</small>
    <div class="tools-row">
      <button class="text-button" @click="save">
        <Save />
        存为模板
      </button>
      <button class="text-button" :disabled="!saved" @click="load">套用模板</button>
      <button class="text-button" @click="reset">
        <RotateCcw />
        重置
      </button>
    </div>
    <small v-if="status" role="status">{{ status }}</small>
  </section>
</template>
