<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { Play, Upload } from '@lucide/vue'
import { endpoint, type Profile } from './types'
const props = defineProps<{ profile: Profile; busy: boolean }>()
const emit = defineEmits<{ submit: [data: FormData] }>()
const name = ref('')
const template = ref('python')
const executable = ref('')
const files = ref<File[]>([])
const entry = ref('')
const args = ref('')
const warning = ref('')
const scripts = computed(() => files.value.filter((file) => file.name.endsWith('.py')))
const yolo = computed(() => template.value === 'yolo')
watch(template, () => {
  executable.value = ''
  args.value = ''
})
function select(event: Event) {
  files.value = Array.from((event.target as HTMLInputElement).files ?? [])
  entry.value = scripts.value[0]?.name ?? ''
}
function submit() {
  const form = new FormData()
  const parameters = args.value
    .split(/\r?\n/)
    .map((a) => a.trim())
    .filter(Boolean)
  const config = {
    name: name.value,
    template: template.value,
    entry: entry.value,
    executable: executable.value,
    arguments: parameters,
  }
  warning.value = ''
  if (files.value.reduce((sum, file) => sum + file.size, 0) > 10 * 1024 * 1024) {
    warning.value = '所选文件总量不能超过 10 MiB'
    return
  }
  const list = files.value.map((f) => f.name).join('、') || '无'
  const target = endpoint(props.profile)
  const command = yolo.value
    ? [executable.value || 'yolo', 'detect', 'train']
    : [executable.value || 'python3', '-u', entry.value]
  const summary = [
    '确认在 ' + target + ' 的独立目录启动训练「' + name.value + '」？',
    '上传文件 ' + list,
    '程序和参数 ' + JSON.stringify([...command, ...parameters]),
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
        <span>
          <Upload />
          代码和配置文件 · 共 10 MiB 以内
        </span>
        <input
          type="file"
          multiple
          :required="!yolo"
          @change="select"
          accept=".py,.yaml,.yml,.cfg,.txt,.toml,.json"
        />
      </label>
      <label v-if="!yolo">
        Python 入口
        <select v-model="entry" required>
          <option value="" disabled>选择已上传的脚本</option>
          <option v-for="file in scripts" :key="file.name">{{ file.name }}</option>
        </select>
      </label>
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
      <p class="footnote">
        确认后上传至 ~/ResearchFlow/jobs 下的新目录，使用 systemd
        用户服务执行。参数会记入本地任务历史，请勿填写凭据。停止训练后保留远端文件。
      </p>
      <p class="notice error" v-if="warning">{{ warning }}</p>
      <div>
        <button class="btn primary" :disabled="busy">
          <Play />
          核对并提交
        </button>
      </div>
    </form>
  </details>
</template>
