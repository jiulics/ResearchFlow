<script setup lang="ts">
import ComparisonResult from './ComparisonResult.vue'
import { Search, Sparkles, FilePlus, Trash2 } from '@lucide/vue'
import Sources from '../knowledge/Sources.vue'
import MarkdownView from '../knowledge/MarkdownView.vue'
import { useAssistant } from './useAssistant'
import '../workspace.css'
const {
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
} = useAssistant()
</script>
<template>
  <section class="rf-stack">
    <h1>AI 科研助手</h1>
    <div class="rf-grid">
      <aside class="rf-stack">
        <h2>研究范围</h2>
        <select v-model="project" :disabled="busy" @change="selectProject" aria-label="选择项目">
          <option :value="null">全部本地资料</option>
          <option v-for="p in list[2]" :value="p.id" :key="p.id">{{ p.name }}</option>
        </select>
        <details>
          <summary>文献 · {{ papers.length }}</summary>
          <label v-for="p in visiblePapers" :key="p.id">
            <input type="checkbox" v-model="papers" :value="p.id" />
            {{ p.title }}
          </label>
        </details>
        <details>
          <summary>实验 · {{ runs.length }}</summary>
          <label v-for="r in visibleRuns" :key="r.id">
            <input
              type="checkbox"
              v-model="runs"
              :value="r.id"
              :disabled="runs.length >= 8 && !runs.includes(r.id)"
            />
            {{ r.name }}
          </label>
        </details>
        <select v-if="metrics.length" v-model="metric" aria-label="分析指标">
          <option value="">自动选择指标</option>
          <option v-for="m in metrics" :key="m">{{ m }}</option>
        </select>
        <small>最多对比 8 次实验。按勾选顺序，用第一项减去其余各项。</small>
        <h2>分析记录</h2>
        <div class="rf-stack rf-scroll">
          <button
            v-for="h in visibleHistory"
            :key="h.id"
            class="rf-card"
            :class="{ selected: current?.id === h.id }"
            :disabled="busy"
            @click="current = h"
          >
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
        <details>
          <summary>附上训练日志</summary>
          <textarea
            v-model="log"
            rows="5"
            maxlength="12000"
            placeholder="粘贴需要诊断的日志片段，请先移除密钥和个人信息。"
          ></textarea>
        </details>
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
          <ComparisonResult :item="current" />
          <small v-if="current.details.checks">
            已匹配 {{ current.details.checks.references.length }} 个来源编号 · 核对
            {{ current.details.checks.figures }} 处不同的小数或百分数
          </small>
          <details v-if="!current.details.generated && current.details.comparisons?.length">
            <summary>展开计算过程和原始读数</summary>
            <MarkdownView :body="current.answer" />
          </details>
          <MarkdownView v-else :body="current.answer" />
          <Sources :items="current.evidence" />
          <div class="rf-actions">
            <button class="btn" :disabled="busy" @click="report">
              <FilePlus />
              转为可编辑报告
            </button>
            <button class="text-button" :disabled="busy" @click="removeAnalysis">
              <Trash2 />
              删除分析记录
            </button>
          </div>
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
