<script setup lang="ts">
import { ref, watch } from 'vue'
import { Sparkles } from '@lucide/vue'
import { errorText } from '../../api/http'
import ParameterEditor from './ParameterEditor.vue'
import {
  previewDestination,
  suggest,
  type Template,
  type Destination,
  type Parameter,
} from './trainingDraft'

const props = defineProps<{ template: Template }>()
const manual = defineModel<string>({ required: true })
const goal = ref('')
const destination = ref<Destination>()
const parameters = ref<Parameter[]>([])
const loading = ref(false)
const sending = ref(false)
const error = ref('')
const status = ref('')
let revision = 0

watch([goal, () => props.template], () => {
  revision++
  parameters.value = []
  error.value = ''
  status.value = ''
})

async function inspect() {
  if (loading.value) return
  loading.value = true
  try {
    const current = await previewDestination()
    if (current.etag !== destination.value?.etag) parameters.value = []
    destination.value = current
  } catch (e) {
    destination.value = undefined
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

function toggle(event: Event) {
  if ((event.target as HTMLDetailsElement).open && !sending.value) inspect()
}

async function generate() {
  const target = destination.value
  if (!target?.model || !target.etag || !goal.value.trim() || sending.value || loading.value) return
  const version = revision
  status.value = ''
  error.value = ''
  parameters.value = []
  sending.value = true
  try {
    const result = await suggest(props.template, goal.value.trim(), target.etag)
    if (version === revision && result.template === props.template)
      parameters.value = result.parameters
  } catch (e) {
    if (version !== revision) return
    error.value = errorText(e)
    await inspect()
  } finally {
    sending.value = false
  }
}

function apply(lines: string[]) {
  const newline = manual.value && !manual.value.endsWith('\n') ? '\n' : ''
  manual.value += newline + lines.join('\n')
  parameters.value = []
  status.value = '已加入下方训练参数，核对后即可手动提交。'
}
</script>

<template>
  <details class="draft-panel" @toggle="toggle">
    <summary>
      <Sparkles />
      AI 参数草稿
    </summary>
    <div class="stack">
      <p class="footnote" v-if="loading">正在读取本地模型设置…</p>
      <p class="footnote" v-else-if="destination?.model">
        本次仅发送实验目标和 {{ template === 'yolo' ? 'YOLO' : 'Python' }} 模板给
        <strong>{{ destination.model }}</strong>
        <code>{{ destination.url }}</code>
      </p>
      <p v-else-if="destination" class="footnote">
        先在
        <RouterLink to="/settings">设置</RouterLink>
        中配置模型，或直接在下方填写参数。
      </p>
      <template v-if="destination?.model">
        <label>
          实验目标
          <textarea
            v-model="goal"
            rows="2"
            maxlength="1000"
            :readonly="sending"
            placeholder="例如，先做一轮小批量试验，训练 10 轮，固定训练种子为 42。"
          ></textarea>
        </label>
        <div class="tools-row">
          <button
            type="button"
            class="btn"
            :disabled="loading || sending || !goal.trim() || !destination.etag"
            @click="generate"
          >
            {{ sending ? '正在拟定…' : '拟一份参数' }}
          </button>
          <small>目标中请勿填写凭据或私人路径。</small>
        </div>
      </template>
      <button v-if="!loading && !destination" class="btn" type="button" @click="inspect">
        重新读取设置
      </button>
      <p v-if="error" class="notice error" role="alert">{{ error }}</p>
      <p v-if="status" class="footnote" role="status">{{ status }}</p>
      <ParameterEditor
        v-if="parameters.length"
        :template="template"
        :manual="manual"
        :parameters="parameters"
        @apply="apply"
      />
    </div>
  </details>
</template>

<style scoped>
.draft-panel {
  padding: 12px 14px;
  border: 1px solid var(--edge);
  border-radius: 10px;
  background: var(--soft);
  overflow-wrap: anywhere;
}
summary {
  cursor: pointer;
  font-size: 14px;
  font-weight: 600;
  color: var(--ink);
}
summary svg {
  vertical-align: middle;
  color: var(--blue);
  margin: 0 4px;
}
.stack {
  margin-top: 12px;
  gap: 12px;
}
code {
  display: block;
  margin-top: 4px;
}
</style>
