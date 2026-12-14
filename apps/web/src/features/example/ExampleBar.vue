<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowRight, LogOut } from '@lucide/vue'
import { ready, steps, exitExample } from './tour'

const route = useRoute()
const current = computed(() =>
  steps.value.findIndex((item) => item.path?.split('?')[0] === route.path),
)
const next = computed(() => steps.value[current.value + 1])
</script>
<template>
  <div class="example-bar">
    <RouterLink to="/tour" class="index">
      临时示例
      <span v-if="current >= 0">{{ current + 1 }} / {{ steps.length }}</span>
    </RouterLink>
    <span class="explain">合成资料 · 改动仅在本次示例中保存</span>
    <RouterLink v-if="ready && next?.path && current >= 0" class="next" :to="next.path">
      {{ next.label }}
      <ArrowRight />
    </RouterLink>
    <RouterLink v-else-if="current >= 0" to="/tour">返回目录</RouterLink>
    <button @click="exitExample">
      <LogOut />
      退出示例
    </button>
  </div>
</template>
<style scoped>
.example-bar {
  display: flex;
  align-items: center;
  gap: 18px;
  position: sticky;
  top: 0;
  z-index: 6;
  height: 42px;
  padding-inline: 20px;
  font-size: 13px;
  background: #18347d;
  color: #fff;
}
.index {
  font-weight: 700;
}
.index span,
.explain {
  color: #d6e2ff;
  font-weight: 400;
}
.index span {
  margin-left: 6px;
}
.explain {
  margin-right: auto;
}
button,
.next {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font: inherit;
  color: inherit;
  background: transparent;
  border: 0;
  padding: 2px;
}
svg {
  width: 15px;
  height: 15px;
}
button:hover,
a:hover {
  text-decoration: underline;
}
@media (max-width: 780px) {
  .explain {
    display: none;
  }
  .example-bar {
    padding-inline: 12px;
    gap: 10px;
    font-size: 12px;
  }
  .index {
    margin-right: auto;
  }
}
</style>
