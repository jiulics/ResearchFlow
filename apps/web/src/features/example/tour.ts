import { shallowRef, ref } from 'vue'
import { BookOpen, BookMarked, ChartLine, ChartNoAxesCombined, Sigma, FileText } from '@lucide/vue'
import { errorText, json, request } from '../../api/http'
import { exampleId, isExample, leaveExample, startExample } from '../../api/workspaceMode'
import { samples } from '../../data/samples'
import { send } from '../shared'

type Links = {
  project: number
  reader: string
  note: number
  report: number
  plot: number
  runs: number[]
  analysis: number
}
function guide(links?: Links) {
  return [
    {
      label: '双语阅读',
      summary: '对照英文原文，找到两次训练共用的评估条件。',
      icon: BookOpen,
      path: links?.reader,
    },
    {
      label: '阅读笔记',
      summary: '点开笔记的引用，回到原版 PDF 的对应段落。',
      icon: BookMarked,
      path: '/knowledge?id=' + links?.note,
    },
    {
      label: '实验对比',
      summary: '点开第 74 轮的 0.7030，核对 CSV 第 75 行。',
      icon: ChartLine,
      path: '/experiments',
    },
    {
      label: '科研绘图',
      summary: '打开报告中的图表版本，调整样式并导出矢量图。',
      icon: ChartNoAxesCombined,
      path: '/plots?saved=' + links?.plot,
    },
    {
      label: '核对差值',
      summary: '按相同指标比较第 100 轮，再核对两条原始记录。',
      icon: Sigma,
      path: '/assistant?analysis=' + links?.analysis,
    },
    {
      label: '导出报告',
      summary: '修改结论，连同实验曲线和引用导出 Word。',
      icon: FileText,
      path: '/reports?id=' + links?.report,
    },
  ]
}

export const steps = shallowRef(guide())
export const error = ref('')
export const loading = ref(isExample)
export const ready = ref(false)

if (isExample) {
  json<Links>('/example')
    .then((links) => {
      steps.value = guide(links)
      ready.value = true
    })
    .catch((e) => (error.value = errorText(e)))
    .finally(() => (loading.value = false))
}

export async function begin() {
  if (loading.value) return
  loading.value = true
  error.value = ''
  try {
    const logs = Object.fromEntries(
      samples.map((sample) => [sample.name.toLowerCase(), sample.csv]),
    )
    const session = await send<{ id: string }>('/example', logs)
    startExample(session.id)
  } catch (e) {
    error.value = errorText(e)
    loading.value = false
  }
}

export async function exitExample() {
  if (!exampleId) return
  if (
    ready.value &&
    !window.confirm('退出后会清除这次示例中的改动。已导出的文件会保留。确定退出吗？')
  )
    return
  if (ready.value) await request('/example', { method: 'DELETE' }).catch(() => {})
  leaveExample()
}
