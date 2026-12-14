<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RefreshCw, Package } from '@lucide/vue'
import { json, errorText } from '../../api/http'
import ReleaseField from './ReleaseField.vue'
import InstallerChecksum from './InstallerChecksum.vue'

type Version = { current: string; release_url: string }
type Release = Version & {
  latest: string | null
  available: boolean
  prerelease?: boolean
  installer?: string | null
  sha256?: string | null
  missing_installer?: string
}

const local = ref<Version>()
const release = ref<Release>()
const displayed = computed(() => release.value ?? local.value)
const previews = ref(false)
const error = ref('')
const checking = ref(false)
let generation = 0

onMounted(async () => {
  try {
    local.value = await json<Version>('/updates')
  } catch (reason) {
    if (!generation) error.value = errorText(reason)
  }
})

function reset() {
  generation++
  release.value = undefined
  error.value = ''
  checking.value = false
}

watch(previews, reset)

async function check() {
  reset()
  const request = generation
  checking.value = true
  try {
    const result = await json<Release>('/updates/check', {
      method: 'POST',
      body: JSON.stringify(previews.value ? { include_prereleases: true } : {}),
      headers: { 'Content-Type': 'application/json' },
    })
    if (request === generation) release.value = result
  } catch (reason) {
    if (request === generation) error.value = errorText(reason)
  } finally {
    if (request === generation) checking.value = false
  }
}

const status = computed(() => {
  if (checking.value) return '正在查询 GitHub 发布记录…'
  if (!release.value) return ''
  const { current, latest, available, installer } = release.value
  if (!latest)
    return previews.value
      ? '尚未找到公开版本。'
      : '尚未找到公开正式版。可勾选「包含预览版」后再次检查。'
  if (!installer) return 'v' + latest + ' 暂无 Windows x64 安装包。'
  if (available) return '发现新版本 v' + latest
  return current === latest ? '已是最新版本 v' + latest : '本机版本较新，公开版本为 v' + latest
})
</script>

<template>
  <section class="panel settings-panel update-settings">
    <div class="section-head">
      <h2>
        <Package />
        版本与更新
      </h2>
      <strong v-if="displayed">当前版本 v{{ displayed.current }}</strong>
    </div>
    <div class="section-head">
      <label>
        <input v-model="previews" type="checkbox" />
        包含预览版
      </label>
      <button class="btn" :disabled="checking" @click="check">
        <RefreshCw />
        检查更新
      </button>
    </div>
    <p class="footnote">
      点击「检查更新」才会连接 GitHub。复制发布页网址后，可在浏览器中手动下载。
    </p>
    <p v-if="error" role="alert" class="notice error">{{ error }}</p>
    <p v-if="status" role="status" class="status">
      {{ status }}
      <span v-if="release?.latest" class="sample">
        {{ release.prerelease ? '预览版' : '正式版' }}
      </span>
    </p>
    <p v-if="release?.missing_installer" class="footnote">
      v{{ release.missing_installer }} 暂无 Windows x64 安装包，已显示带安装包的最高版本。
    </p>
    <ReleaseField
      v-if="displayed"
      :key="displayed.release_url"
      label="发布页网址"
      :value="displayed.release_url"
    />
    <template v-if="release?.installer">
      <p class="installer">{{ release.installer }}</p>
      <template v-if="release.sha256">
        <ReleaseField label="SHA-256" :value="release.sha256" />
        <InstallerChecksum :expected="release.sha256" />
      </template>
      <p v-else class="footnote">
        未获取到安装包的 SHA-256，请使用发布页中的校验文件与 PowerShell 进行比对。
      </p>
    </template>
  </section>
</template>

<style scoped>
.update-settings {
  gap: 12px;
  overflow-wrap: anywhere;
  font-size: 14px;
}
label {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
}
input {
  width: 16px;
  height: 16px;
}
.status {
  border-radius: 8px;
  padding: 10px 12px;
  font-weight: 600;
  background: var(--soft);
  line-height: 1.6;
}
.installer {
  color: var(--body);
  font-family: var(--mono);
}
</style>
