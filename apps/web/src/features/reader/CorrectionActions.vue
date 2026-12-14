<script setup lang="ts">
import { AlertCircle, Save } from '@lucide/vue'
import type { useCorrection } from './useCorrection'

defineProps<{
  controls: ReturnType<typeof useCorrection>['controls']
  disabled: boolean
  sourceChanged: boolean
}>()
</script>
<template>
  <section class="correction" aria-label="本页校订">
    <p v-if="sourceChanged" class="notice warning" role="status">
      识别原文已更新，请重译本页再校订。
    </p>
    <div v-if="controls.conflict" class="review-draft">
      <strong>
        <AlertCircle />
        旧草稿待核对
      </strong>
      <small>编辑框显示工作库中的译文。请对照下方草稿。</small>
      <textarea rows="4" aria-label="待核对的旧草稿" readonly :value="controls.conflict.text" />
      <button v-if="controls.canResume" class="btn" :disabled="disabled" @click="controls.resume">
        用草稿继续校订
      </button>
      <small v-else>译文来源已变化，可从草稿中复制需要保留的内容。</small>
    </div>
    <p v-if="controls.failure" class="notice error" role="alert">
      {{ controls.failure }}
      <button class="text-button" @click="controls.refresh">刷新并核对</button>
    </p>
    <div class="rf-actions">
      <button
        class="btn"
        :class="{ primary: controls.canSave }"
        :disabled="disabled || !controls.canSave"
        @click="controls.save"
      >
        <Save />
        {{ controls.saving ? '正在保存校订…' : '保存校订' }}
      </button>
      <button
        v-if="controls.dirty || controls.conflict"
        class="text-button"
        :disabled="controls.saving"
        @click="controls.discard"
      >
        丢弃草稿
      </button>
    </div>
    <small v-if="controls.dirty">导出只包含已保存的译文。</small>
  </section>
</template>
<style scoped>
.correction,
.review-draft {
  display: grid;
  gap: 8px;
}
.review-draft {
  border-left: 3px solid var(--blue);
  padding: 12px;
  background: var(--soft);
  border-radius: 6px;
}
strong {
  display: flex;
  align-items: center;
  gap: 6px;
}
</style>
