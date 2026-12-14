import { onMounted, ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { json, errorText } from '../../api/http'
import { send, defaultModel } from '../shared'
import { blank, collections, type Evidence, type Draft } from '../knowledge/types'
type Analysis = {
  id: number
  question: string
  answer: string
  evidence: Evidence[]
  model: string
}
export function useAssistant() {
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
  const log = ref('')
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
    '根据训练日志给出可能的异常原因和验证步骤，区分观察与推断。',
    '比较所选文献，按主题生成带来源编号的综述草稿。',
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
        training_log: log.value,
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
  return {
    list,
    model,
    question,
    error,
    busy,
    project,
    papers,
    runs,
    metric,
    log,
    history,
    current,
    metrics,
    templates,
    selectProject,
    ask,
    report,
  }
}
