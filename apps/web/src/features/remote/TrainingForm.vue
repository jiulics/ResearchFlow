<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import CodePicker from './CodePicker.vue'
import TrainingDraft from './TrainingDraft.vue'
import CudaPicker from './launch/CudaPicker.vue'
import { confirmCuda, planCuda } from './launch/cuda'
import type { Template } from './trainingDraft'
import type { Preview } from './manifest'
import { Play } from '@lucide/vue'
import { endpoint, type Profile, type Job } from './types'
const props = defineProps<{ profile: Profile; busy: boolean; jobs: Job[] }>()
const emit = defineEmits<{ submit: [data: FormData] }>()
const name = ref('')
const template = ref<Template>('python')
const executable = ref('')
const commit = ref('')
const files = ref<File[]>([])
const preferred = ref('')
const args = ref('')
const cuda = ref(planCuda('inherit', ''))
const parameters = computed(() =>
  args.value
    .split(/\r?\n/)
    .map((arg) => arg.trim())
    .filter(Boolean),
)
const warning = ref('')

const blocked = ref(false)
const preview = ref<Preview>()
const paths = computed(() =>
  preview.value
    ? [...preview.value.upload, ...preview.value.reuse]
    : files.value.map((f) => f.name),
)
const scripts = computed(() => paths.value.filter((path) => path.endsWith('.py')))
const entry = computed({
  get: () => (scripts.value.includes(preferred.value) ? preferred.value : ''),
  set: (path: string) => {
    preferred.value = path
  },
})
const yolo = computed(() => template.value === 'yolo')
const canSubmit = computed(
  () => !props.busy && !blocked.value && !cuda.value.error && (yolo.value || !!entry.value),
)
watch(template, () => {
  executable.value = ''
  args.value = ''
})
function select(chosen: File[], plan?: Preview) {
  preview.value = plan
  files.value = chosen
  // Remember the exact path across previews, including one that no longer contains it.
  if (!plan && !chosen.length) preferred.value = ''
  if (!preferred.value && scripts.value.length === 1) preferred.value = scripts.value[0]
}
function submit() {
  if (!canSubmit.value) return
  const form = new FormData()
  const config = {
    name: name.value,
    template: template.value,
    entry: yolo.value ? '' : entry.value,
    executable: executable.value,
    git_commit: commit.value,
    arguments: parameters.value,
    cuda_visible_devices: cuda.value.devices,
  }
  warning.value = ''
  if (files.value.reduce((sum, file) => sum + file.size, 0) > 10 * 1024 * 1024) {
    warning.value = '所选文件总量不能超过 10 MiB'
    return
  }
  const list = paths.value.join('、') || '无'
  if (preview.value) form.append('manifest', preview.value.manifest)
  const target = endpoint(props.profile)
  const command = yolo.value
    ? [executable.value || 'yolo', 'detect', 'train']
    : [executable.value || 'python3', '-u', entry.value]
  const summary = [
    '确认在 ' + target + ' 的独立目录启动训练「' + name.value + '」？',
    '代码快照 ' + list,
    ...(preview.value?.baseJobId
      ? ['从任务 ' + preview.value.baseJobId + ' 复用 ' + preview.value.reuse.length + ' 个文件']
      : []),
    ...(commit.value ? ['填写的 Git 提交号 ' + commit.value] : []),
    '程序和参数 ' + JSON.stringify([...command, ...parameters.value]),
    confirmCuda(cuda.value.devices, parameters.value),
    '请确认文件和参数不含密钥或私人数据。',
  ]
  if (!window.confirm(summary.join('\n\n'))) return
  for (const file of files.value) form.append('files', file)
  form.append('config', JSON.stringify(config))
  form.append('confirmed', 'submit')
  emit('submit', form)
}
</script>
<template>
  <details class="panel">
    <summary>
      <Play />
      提交新训练
    </summary>
    <form class="stack" @submit.prevent="submit">
      <div class="field-pair">
        <label>
          任务名称
          <input required v-model.trim="name" maxlength="150" placeholder="例如 基线训练" />
        </label>
        <label>
          训练模板
          <select v-model="template">
            <option value="python">Python</option>
            <option value="yolo">YOLO</option>
          </select>
        </label>
      </div>
      <label>
        程序名称或绝对路径
        <input v-model.trim="executable" :placeholder="yolo ? 'yolo' : 'python3'" />
      </label>
      <label>
        Git 提交号（可选）
        <input
          v-model.trim="commit"
          pattern="[a-fA-F0-9]{7,64}"
          maxlength="64"
          placeholder="7 至 64 位哈希，代码快照会单独校验"
        />
      </label>
      <CodePicker
        :server-id="profile.id"
        :jobs="jobs"
        :required="!yolo"
        @select="select"
        @blocked="blocked = $event"
      />
      <label v-if="!yolo && !blocked">
        Python 入口
        <select v-model="entry" required>
          <option value="" disabled>请选择代码清单中的入口脚本</option>
          <option v-for="file in scripts" :key="file">{{ file }}</option>
        </select>
      </label>
      <TrainingDraft :template="template" v-model="args" />
      <label>
        训练参数 · 每行一个参数
        <textarea
          v-model="args"
          rows="4"
          :placeholder="
            yolo ? 'data=data.yaml\nmodel=model.yaml\nepochs=50' : '--epochs\n50\n--data\ndata.yaml'
          "
        ></textarea>
      </label>
      <CudaPicker v-model="cuda" :args="parameters" />
      <p class="footnote">
        确认后上传至 ~/ResearchFlow/jobs 下的新目录，使用 systemd
        用户服务执行。参数会记入本地任务历史，请勿填写凭据。停止训练后保留远端文件。
      </p>
      <p class="notice error" v-if="warning">{{ warning }}</p>
      <div>
        <button class="btn primary" :disabled="!canSubmit">
          <Play />
          核对并提交
        </button>
      </div>
    </form>
  </details>
</template>
