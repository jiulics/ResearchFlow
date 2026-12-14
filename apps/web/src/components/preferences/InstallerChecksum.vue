<script setup lang="ts">
import { ref } from 'vue'

const props = defineProps<{ expected: string }>()
const busy = ref(false)
const checksum = ref('')
const comparison = ref('')
const file = ref<HTMLInputElement>()

async function verify() {
  const installer = file.value?.files?.[0]
  checksum.value = ''
  comparison.value = ''
  if (!installer) return
  if (installer.size > 512 * 1024 * 1024) {
    comparison.value = '文件大于 512 MiB，请改用 PowerShell 校验。'
    return
  }
  busy.value = true
  comparison.value = '正在本机计算 SHA-256…'
  try {
    const digest = await crypto.subtle.digest('SHA-256', await installer.arrayBuffer())
    checksum.value = Array.from(new Uint8Array(digest), (byte) =>
      byte.toString(16).padStart(2, '0'),
    ).join('')
    comparison.value =
      checksum.value === props.expected
        ? 'SHA-256 一致。请确认发布来源后再运行安装包。'
        : 'SHA-256 不一致，请勿运行该文件。'
  } catch {
    comparison.value = '本机校验失败，请用 PowerShell 校验。'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <label>
    选择安装包在本机校验
    <input ref="file" type="file" accept=".exe" :disabled="busy" @change="verify" />
  </label>
  <p v-if="comparison" role="status">{{ comparison }}</p>
  <code v-if="checksum">{{ checksum }}</code>
</template>

<style scoped>
label {
  display: grid;
  gap: 8px;
  min-width: 0;
  padding-top: 14px;
  border-top: 1px solid var(--edge);
  font-size: 14px;
}
input {
  width: 100%;
  border-color: var(--edge);
}
</style>
