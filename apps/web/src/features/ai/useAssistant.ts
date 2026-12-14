import { onMounted, ref, computed, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { json, request, errorText } from '../../api/http'
import { send, defaultModel } from '../shared'
import { blank, collections, type Draft } from '../knowledge/types'
import type { Analysis } from './types'
export function useAssistant() {
  const router = useRouter()
  const route = useRoute()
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
  const selection = computed(() => list.value[2].find((p) => p.id === project.value))
  const visiblePapers = computed(() =>
    list.value[0].filter((p) => !selection.value || selection.value.paper_ids.includes(p.id)),
  )
  const visibleRuns = computed(() =>
    list.value[1].filter((r) => !selection.value || selection.value.run_ids.includes(r.id)),
  )
  const visibleHistory = computed(() =>
    history.value.filter((h) => project.value === null || h.project_id === project.value),
  )
  const metrics = computed(() =>
    Array.from(
      new Set(list.value[1].filter((r) => runs.value.includes(r.id)).flatMap((r) => r.metrics)),
    ),
  )
  watch(metrics, (fields) => {
    if (!fields.includes(metric.value)) metric.value = ''
  })
  const templates = [
    '概括论文的主要贡献、方法与局限，附原文页码。',
    '比较实验的峰值和最终值，检查评估设置差异。',
    '根据已有证据整理周报，列出下一步需要验证的问题。',
    '根据训练日志给出可能的异常原因和验证步骤，区分观察与推断。',
    '比较所选文献，按主题生成带来源编号的综述草稿。',
  ]
  function selectProject() {
    papers.value = selection.value ? visiblePapers.value.map((p) => p.id) : []
    runs.value = selection.value ? visibleRuns.value.slice(0, 8).map((r) => r.id) : []
    current.value = undefined
    log.value = ''
    metric.value = ''
  }
  onMounted(async () => {
    try {
      list.value = await collections()
      model.value = await json('/model')
      history.value = await json('/assistant')
      const linked = history.value.find((h) => h.id === Number(route.query.analysis))
      if (linked) {
        current.value = linked
        project.value = linked.project_id
        papers.value = linked.evidence.filter((e) => e.kind === 'paper').map((e) => e.id)
        runs.value = linked.evidence.filter((e) => e.kind === 'run').map((e) => e.id)
        metric.value = linked.details.metric || ''
        question.value = linked.question
      }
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
  async function removeAnalysis() {
    const item = current.value
    if (!item || !confirm('删除这条提问和来源记录？已经生成的报告会保留。')) return
    try {
      await request('/assistant/' + item.id, { method: 'DELETE' })
      history.value = history.value.filter((h) => h.id !== item.id)
      if (current.value?.id === item.id) current.value = undefined
      error.value = ''
    } catch (e) {
      error.value = errorText(e)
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
        project_id: item.project_id,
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
    visibleHistory,
    visiblePapers,
    visibleRuns,
    removeAnalysis,
    current,
    metrics,
    templates,
    selectProject,
    ask,
    report,
  }
}
