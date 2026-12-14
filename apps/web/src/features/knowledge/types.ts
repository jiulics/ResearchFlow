import type { Paper, Project, Tag } from '../../types/library'
import type { Run } from '../../types/experiment'
import { json } from '../../api/http'
export type Evidence = { label: string; text: string; path: string; kind: string; id: number }
export type Kind = 'note' | 'report'
export type Draft = {
  id?: number
  kind: Kind
  title: string
  body: string
  project_id: number | null
  papers: number[]
  runs: number[]
  tags: number[]
  evidence: Evidence[]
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
export const collections = () =>
  Promise.all([
    json<Paper[]>('/papers'),
    json<Run[]>('/runs'),
    json<Project[]>('/projects'),
    json<Tag[]>('/tags'),
  ])
export const templates: Record<string, string> = {
  论文精读: '## 研究问题\n\n## 核心方法\n\n## 实验依据\n\n## 局限与启发\n',
  实验记录: '## 假设\n\n## 数据与配置\n\n## 结果与误差\n\n## 下一轮实验\n',
  组会周报: '## 本周进展\n\n## 关键数据\n\n## 待讨论问题\n\n## 下周计划\n',
  复现报告: '## 目标与来源\n\n## 环境与参数\n\n## 结果对比\n\n## 差异分析\n',
}
