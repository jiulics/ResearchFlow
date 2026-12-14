<script setup lang="ts">
import { FolderOpen } from '@lucide/vue'
import { useDirectory } from './useDirectory'
import DirectoryList from './DirectoryList.vue'
import type { Candidate } from './discovery'

defineProps<{ active: string }>()
const emit = defineEmits<{ select: [candidate: Candidate]; reset: [] }>()
const { input, result, scanning, linked, problem, choose, scan, stop, readFiles } = useDirectory(
  () => emit('reset'),
)
</script>

<template>
  <div class="live-tools">
    <slot name="single" />
    <button class="btn" id="live-directory" :disabled="scanning" @click="choose">
      <FolderOpen />
      {{ result ? '更换训练目录' : '选择训练目录' }}
    </button>
    <input
      hidden
      type="file"
      multiple
      webkitdirectory
      ref="input"
      id="live-folder-input"
      @change="readFiles"
    />
    <slot />
  </div>
  <div class="live-tools" v-if="scanning">
    <span role="status">正在查找训练日志…</span>
    <button class="text-button" @click="stop">取消查找</button>
  </div>
  <div v-else-if="problem" class="live-tools">
    <span role="alert">{{ problem }}</span>
    <button class="text-button" @click="input?.click()">手动选择文件夹</button>
  </div>
  <DirectoryList
    v-if="result"
    :entries="result"
    :active="active"
    :linked="linked"
    :scanning="scanning"
    @scan="scan"
    @select="emit('select', $event)"
  />
</template>
