<script setup lang="ts">
import { ref, shallowRef, watch } from 'vue'
import { Upload } from '@lucide/vue'
import { prepare, type Preview } from './manifest'
import { errorText } from '../../api/http'
import type { Job } from './types'
const props = defineProps<{ serverId: number; jobs: Job[]; required: boolean }>()
const emit = defineEmits<{
  select: [files: File[], preview?: Preview]
  blocked: [enabled: boolean]
}>()
const directory = ref(false)
const source = shallowRef<File[]>([])
const plan = shallowRef<Preview>()
const loading = ref(false)
const error = ref('')
const base = ref('')
function switchMode(isDirectory: boolean) {
  if (directory.value === isDirectory) return
  directory.value = isDirectory
  emit('blocked', isDirectory)
  source.value = []
  error.value = ''
  plan.value = undefined
  emit('select', [])
}
function select(event: Event) {
  source.value = Array.from((event.target as HTMLInputElement).files ?? [])
  if (directory.value) void refresh()
  else emit('select', source.value)
}
async function refresh() {
  emit('blocked', true)
  plan.value = undefined
  error.value = ''
  if (!source.value.length) return
  loading.value = true
  try {
    const ready = await prepare(props.serverId, source.value, base.value)
    plan.value = ready
    if (!ready.upload.length && !ready.reuse.length) {
      error.value = '目录中没有可用的代码或配置文件，请核对文件类型和忽略规则。'
      return
    }
    emit('select', ready.files, ready)
    emit('blocked', false)
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}
watch(base, () => {
  if (directory.value) void refresh()
})
</script>
<template>
  <div class="stack">
    <div class="tools-row">
      <div class="segment">
        <button
          type="button"
          :disabled="loading"
          :aria-pressed="!directory"
          @click="switchMode(false)"
        >
          选择文件
        </button>
        <button
          type="button"
          :disabled="loading"
          :aria-pressed="directory"
          @click="switchMode(true)"
        >
          同步代码目录
        </button>
      </div>
      <small>单次传输上限 10 MiB</small>
    </div>
    <label v-if="!directory">
      <span>
        <Upload />
        代码和配置文件
      </span>
      <input
        type="file"
        multiple
        :required="required"
        @change="select"
        accept=".py,.yaml,.yml,.cfg,.txt,.toml,.json"
      />
    </label>
    <template v-else>
      <label>
        参照版本
        <select v-model="base" :disabled="loading">
          <option value="">全部从本机上传</option>
          <option v-for="job in jobs" :key="job.id" :value="job.id">
            {{ job.name }} · {{ job.id.slice(0, 8) }}
          </option>
        </select>
      </label>
      <label>
        代码目录
        <input
          type="file"
          name="code-directory"
          webkitdirectory
          multiple
          required
          :disabled="loading"
          @change="select"
        />
      </label>
      <p class="footnote">
        本机依据 .gitignore 和允许的文件类型筛选。相对路径与 SHA-256
        都相同的文件可以从参照版本复制。
      </p>
      <p role="status" v-if="loading">正在计算文件哈希…</p>
      <p v-if="error" role="alert" class="notice error">
        {{ error }}
        <button type="button" class="text-button" @click="refresh">重新预览</button>
      </p>
      <details class="code-plan" v-if="plan" open>
        <summary>
          预览 · 上传 {{ plan.upload.length }} 个（{{ Math.ceil(plan.size / 1024) }} KiB） · 复用
          {{ plan.reuse.length }} 个 · 略过 {{ plan.ignored }} 个
        </summary>
        <div>
          <code v-for="path in plan.added" :key="path">新增 {{ path }}</code>
          <code v-for="path in plan.modified" :key="path">修改 {{ path }}</code>
          <code v-for="path in plan.reuse" :key="path">复用 {{ path }}</code>
          <code v-for="path in plan.removed" :key="path">仅旧版本保留 {{ path }}</code>
        </div>
      </details>
    </template>
  </div>
</template>
<style scoped>
.code-plan > div {
  display: grid;
  max-height: 180px;
  overflow: auto;
  gap: 7px;
  padding: 10px;
  margin-top: 8px;
  background: var(--soft);
  border-radius: 7px;
}
</style>
