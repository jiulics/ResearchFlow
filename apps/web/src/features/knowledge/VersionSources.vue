<script setup lang="ts">
import type { SourceSnapshot } from './history'
defineProps<{ sources: SourceSnapshot; checksum: string }>()
</script>
<template>
  <details class="rf-card">
    <summary>
      资料快照 · {{ sources.papers.length }} 篇文献 · {{ sources.runs.length }} 次实验 ·
      {{ sources.plots.length }} 张图表
    </summary>
    <ul>
      <li v-if="sources.project">项目 · {{ sources.project.name }}</li>
      <li v-if="sources.tags.length">
        标签 · {{ sources.tags.map((t) => t.name || '#' + t.id).join('、') }}
      </li>
      <li v-for="paper in sources.papers" :key="'paper' + paper.id">
        <strong>文献 · {{ paper.title || '#' + paper.id + '（缺失）' }}</strong>
        <span>
          {{ [paper.authors?.join('、'), paper.year, paper.doi].filter(Boolean).join(' · ') }}
        </span>
        <span v-if="paper.version_id">
          保存时的 PDF #{{ paper.version_id }} · {{ paper.filename }}
        </span>
        <code v-if="paper.sha256">SHA-256 {{ paper.sha256 }}</code>
      </li>
      <li v-for="file in sources.cited_versions" :key="'pdf' + file.id">
        引用的 PDF #{{ file.id }} · {{ file.filename || '缺失' }}
        <code v-if="file.sha256">SHA-256 {{ file.sha256 }}</code>
      </li>
      <li v-for="run in sources.runs" :key="'run' + run.id">
        <strong>实验 · {{ run.name || '#' + run.id + '（缺失）' }}</strong>
        <template v-if="!run.missing">
          <span>{{ [run.dataset, run.evaluation, run.filename].filter(Boolean).join(' · ') }}</span>
          <span v-if="run.metadata?.code_version">代码版本 {{ run.metadata.code_version }}</span>
          <span>
            训练种子 {{ run.seed ?? '未记录' }} · 链路种子
            {{ run.metadata?.link_seed ?? '未记录' }} · 重采样种子
            {{ run.metadata?.resampling_seed ?? '未记录' }}
          </span>
          <code>SHA-256 {{ run.sha256 }}</code>
        </template>
      </li>
      <li v-for="plot in sources.plots" :key="'plot' + plot.id">
        <strong>图表 · {{ plot.name || '#' + plot.id + '（缺失）' }}</strong>
        <span v-if="!plot.missing">
          v{{ plot.version }} · {{ plot.metric }} ·
          {{ plot.sources?.map((s) => s.name).join('、') }}
        </span>
      </li>
      <li v-for="image in sources.images" :key="'img' + image.id">
        插图 #{{ image.id }}
        <code>{{ image.sha256 ? 'SHA-256 ' + image.sha256 : '缺失' }}</code>
      </li>
      <li>
        JSON 快照校验值
        <code>SHA-256 {{ checksum }}</code>
      </li>
    </ul>
  </details>
</template>
<style scoped>
summary {
  cursor: pointer;
  font-weight: 600;
}
ul {
  padding: 0;
  list-style: none;
  margin: 0;
}
li {
  border-top: 1px solid var(--edge);
  padding-top: 8px;
  margin-top: 8px;
}
span,
code {
  display: block;
}
code {
  user-select: all;
  font-size: 12px;
  color: var(--muted);
}
</style>
