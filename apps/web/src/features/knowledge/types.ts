import type { Project, Tag } from '../../types/library'
import type { Run } from '../../types/experiment'
import { json } from '../../api/http'
export type Evidence = { label: string; text: string; path: string; kind: string; id: number }
export type NoteSelection = {
  id: number
  version: number
  start: number
  end: number
  sha256: string
}
export type NoteCitation = Evidence & NoteSelection & { kind: 'note' }
export type JobCitation = Omit<Evidence, 'id' | 'kind'> & {
  kind: 'job'
  id: string
  state: string
  updated_at: string
}
export type Citation = NoteCitation | JobCitation
export type DocumentEvidence = Evidence | Citation
export type Kind = 'note' | 'report'
export type Draft = {
  id?: number
  version?: number
  kind: Kind
  title: string
  body: string
  project_id: number | null
  papers: number[]
  runs: number[]
  tags: number[]
  evidence: DocumentEvidence[]
}
export const blank = (kind: Kind): Draft => ({
  kind,
  title: '',
  body: '',
  project_id: null,
  papers: [],
  runs: [],
  tags: [],
  evidence: [],
})
export const emptyCollections = () => ({
  runs: [] as Run[],
  projects: [] as Project[],
  tags: [] as Tag[],
})
export async function collections() {
  const [runs, projects, tags] = await Promise.all([
    json<Run[]>('/runs'),
    json<Project[]>('/projects'),
    json<Tag[]>('/tags'),
  ])
  return { runs, projects, tags }
}
export const templates: Record<string, string> = {
  文献对比: '## 研究方法\n\n## 数据集与评价指标\n\n## 实验条件\n\n## 可比性与差异\n',
  研究方案: '## 研究背景\n\n## 研究假设\n\n## 技术路线\n\n## 验证方法\n',
  文献综述: '## 研究范围\n\n## 方法演进\n\n## 已有发现\n\n## 研究空白\n',
  消融分析: '## 对照设置\n\n## 变体与结果\n\n## 影响分析\n',
  项目进展: '## 目标\n\n## 已完成工作\n\n## 风险和下一步\n',
  论文精读: '## 研究问题\n\n## 核心方法\n\n## 实验依据\n\n## 局限与启发\n',
  实验记录: '## 假设\n\n## 数据与配置\n\n## 结果与误差\n\n## 下一轮实验\n',
  组会周报: '## 本周进展\n\n## 关键数据\n\n## 待讨论问题\n\n## 下周计划\n',
  复现报告: '## 目标与来源\n\n## 环境与参数\n\n## 结果对比\n\n## 差异分析\n',
}
