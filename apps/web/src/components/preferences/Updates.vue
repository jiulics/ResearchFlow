<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RefreshCw } from '@lucide/vue'
import { json, errorText } from '../../api/http'

type Release = {
  current: string
  release_url: string
  latest?: string | null
  available?: boolean
  installer?: string | null
  sha256?: string | null
}
const release = ref<Release>()
const status = ref('')
const busy = ref(false)
const checksum = ref('')
const comparison = ref('')
const file = ref<HTMLInputElement>()

async function load(check = false) {
  busy.value = true
  status.value = ''
  comparison.value = ''
  checksum.value = ''
  if (file.value) file.value.value = ''
  try {
    release.value = check
      ? await json<Release>('/updates/check', {
          method: 'POST',
          body: '{}',
          headers: { 'Content-Type': 'application/json' },
        })
      : await json<Release>('/updates')
    if (check) {
      const { latest, available } = release.value
      if (!latest) status.value = '尚未找到公开正式版。'
      else
        status.value = available ? '发现新版本 v' + latest : '当前版本已不低于最新正式版 v' + latest
    }
  } catch (error) {
    status.value = errorText(error)
    if (check && release.value)
      release.value = {
        current: release.value.current,
        release_url: 'https://github.com/jiulics/ResearchFlow/releases',
      }
  } finally {
    busy.value = false
  }
}
onMounted(() => load())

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
      checksum.value === release.value?.sha256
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
  <section class="panel settings-panel update-settings">
    <div class="section-head">
      <h2>版本与更新</h2>
      <button class="btn" :disabled="busy" @click="load(true)">
        <RefreshCw />
        检查更新
      </button>
    </div>
    <strong v-if="release">当前版本 v{{ release.current }}</strong>
    <p class="footnote">
      点击检查后才会连接 GitHub 查询正式版。安装包需要手动下载，此处不会执行文件。
    </p>
    <p v-if="status" role="status">{{ status }}</p>
    <label v-if="release">
      复制发布页网址，在浏览器中打开
      <input
        aria-label="发布页网址"
        readonly
        :value="release.release_url"
        @focus="($event.target as HTMLInputElement).select()"
      />
    </label>
    <template v-if="release?.installer">
      <p>{{ release.installer }}</p>
      <template v-if="release.sha256">
        <p>GitHub 提供的 SHA-256</p>
        <code>{{ release.sha256 }}</code>
        <label>
          选择安装包在本机校验
          <input ref="file" type="file" accept=".exe" :disabled="busy" @change="verify" />
        </label>
        <p v-if="comparison" role="status">{{ comparison }}</p>
        <code v-if="checksum">{{ checksum }}</code>
      </template>
      <p v-else class="footnote">
        未获取到安装包散列值，请用发布页中的校验文件与 PowerShell 进行比对。
      </p>
    </template>
  </section>
</template>

<style scoped>
.update-settings {
  display: grid;
  gap: 12px;
  overflow-wrap: anywhere;
}
label {
  display: grid;
  min-width: 0;
  gap: 6px;
}
input {
  width: 100%;
  min-width: 0;
  padding: 9px;
  border: 1px solid var(--edge);
  border-radius: 8px;
  background: var(--surface);
  color: inherit;
}
</style>
