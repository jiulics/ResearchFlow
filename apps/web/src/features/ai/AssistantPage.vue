<script setup lang="ts">
import { onMounted, ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { Search, Sparkles, FilePlus } from '@lucide/vue'
import { json, errorText } from '../../api/http'
import { send, defaultModel } from '../shared'
import { blank, collections, type Evidence, type Draft } from '../knowledge/types'
import Sources from '../knowledge/Sources.vue'
import MarkdownView from '../knowledge/MarkdownView.vue'
import '../workspace.css'
type Analysis = {
  id: number
  question: string
  answer: string
  evidence: Evidence[]
  model: string
}
const router = useRouter()
const list = ref<Awaited<ReturnType<typeof collections>>>([[], [], [], []])
const model = ref(defaultModel()),
  question = ref(''),
  error = ref(''),
  busy = ref(false)
const project = ref<number | null>(null),
  papers = ref<number[]>([]),
  runs = ref<number[]>([]),
  metric = ref('')
const history = ref<Analysis[]>([]),
  current = ref<Analysis>()
const metrics = computed(() =>
  Array.from(
    new Set(list.value[1].filter((r) => runs.value.includes(r.id)).flatMap((r) => r.metrics)),
  ),
)
const templates = [
  '概括论文的主要贡献、方法与局限，附原文页码。',
  '比较实验的峰值和最终值，检查评估设置差异。',
  '根据已有证据整理周报，列出下一步需要验证的问题。',
]
function selectProject() {
  const selection = list.value[2].find((p) => p.id === project.value)
  papers.value = selection?.paper_ids.slice() || []
  runs.value = selection?.run_ids.slice() || []
  metric.value = ''
}
onMounted(async () => {
  try {
    list.value = await collections()
    model.value = await json('/model')
    history.value = await json('/assistant')
  } catch (e) {
    error.value = errorText(e)
  }
})
async function ask(generate: boolean) {
  error.value = ''
  busy.value = true
  try {
    current.value = await send<Analysis>('/assistant', {
      question: question.value,
      project_id: project.value,
      papers: papers.value,
      runs: runs.value,
      metric: metric.value,
      generate,
    })
    history.value.unshift(current.value)
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
async function report() {
  const item = current.value!
  const sources = (kind: string) => [
    ...new Set(item.evidence.filter((s) => s.kind === kind).map((s) => s.id)),
  ]
  try {
    const doc = await send<Draft>('/documents', {
      ...blank('report'),
      title: item.question.slice(0, 90),
      body: item.answer,
      evidence: item.evidence,
      papers: sources('paper'),
      runs: sources('run'),
      project_id: project.value,
    })
    await router.push({ path: '/reports', query: { id: doc.id } })
  } catch (e) {
    error.value = errorText(e)
  }
}
</script>
<template>
  <section class="rf-stack">
    <h1>AI 科研助手</h1>
    <div class="rf-grid">
      <aside class="rf-stack">
        <h2>研究范围</h2>
        <select v-model="project" @change="selectProject" aria-label="选择项目">
          <option :value="null">全部本地资料</option>
          <option v-for="p in list[2]" :value="p.id" :key="p.id">{{ p.name }}</option>
        </select>
        <details>
          <summary>文献 · {{ papers.length }}</summary>
          <label v-for="p in list[0]" :key="p.id">
            <input type="checkbox" v-model="papers" :value="p.id" />
            {{ p.title }}
          </label>
        </details>
        <details>
          <summary>实验 · {{ runs.length }}</summary>
          <label v-for="r in list[1]" :key="r.id">
            <input type="checkbox" v-model="runs" :value="r.id" />
            {{ r.name }}
          </label>
        </details>
        <select v-if="metrics.length" v-model="metric" aria-label="分析指标">
          <option value="">自动选择指标</option>
          <option v-for="m in metrics" :key="m">{{ m }}</option>
        </select>
        <small>勾选文献或实验可限定检索范围。</small>
        <h2>分析记录</h2>
        <div class="rf-stack rf-scroll">
          <button v-for="h in history" :key="h.id" class="rf-card" @click="current = h">
            {{ h.question }}
            <br />
            <small>{{ h.model }}</small>
          </button>
        </div>
      </aside>
      <div class="rf-stack panel">
        <h2>
          <Sparkles />
          提出研究问题
        </h2>
        <button v-for="item in templates" :key="item" class="text-button" @click="question = item">
          {{ item }}
        </button>
        <textarea
          v-model="question"
          rows="4"
          placeholder="检索论文中的方法、查找笔记，或对比训练指标…"
        />
        <div class="rf-actions">
          <button class="btn" :disabled="busy || !question.trim()" @click="ask(false)">
            <Search />
            本地检索
          </button>
          <button
            class="btn primary"
            :disabled="busy || !question.trim() || !model.configured"
            @click="ask(true)"
          >
            <Sparkles />
            引用资料回答
          </button>
        </div>
        <small v-if="model.configured">
          生成回答时，问题和命中片段将发送给 {{ model.model }} · {{ model.url }}
        </small>
        <RouterLink v-else to="/settings">配置模型以启用 AI 问答 →</RouterLink>
        <p v-if="busy || error" role="status">{{ error || '正在整理来源…' }}</p>
        <template v-if="current">
          <h2>{{ current.question }}</h2>
          <small>{{ current.model }}</small>
          <MarkdownView :body="current.answer" />
          <Sources :items="current.evidence" />
          <button class="btn" @click="report">
            <FilePlus />
            转为可编辑报告
          </button>
        </template>
      </div>
    </div>
  </section>
</template>
<style scoped>
summary {
  cursor: pointer;
  font-weight: 600;
}
label {
  display: block;
  margin-top: 8px;
}
.text-button {
  text-align: left;
}
</style>
