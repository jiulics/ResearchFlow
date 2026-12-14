<script setup lang="ts">
import { FileSearch, ChevronRight, Database, Search } from '@lucide/vue'
import { useFullText } from './useFullText'
import Pager from '../projects/Pager.vue'
import '../workspace.css'
import './fulltext.css'

const {
  query,
  submitted,
  page,
  result,
  error,
  progress,
  loading,
  indexing,
  pausing,
  busy,
  coverage,
  extracted,
  remaining,
  lookup,
  extract,
  library,
} = useFullText()
</script>
<template>
  <section class="rf-stack text-library">
    <div class="page-heading">
      <h1>全文检索</h1>
      <RouterLink class="btn" :to="library">返回文献中心</RouterLink>
    </div>
    <section class="panel rf-stack">
      <form class="text-query" @submit.prevent="lookup()">
        <label>
          <Search />
          <input
            type="search"
            v-model="query"
            :disabled="indexing"
            aria-label="查找论文正文"
            required
            maxlength="200"
            placeholder="查找短语、方法名或公式编号…"
          />
        </label>
        <button type="submit" class="btn primary" :disabled="busy || !query.trim()">
          检索正文
        </button>
      </form>
      <div v-if="coverage" class="text-cache">
        <Database />
        <div>
          <strong>当前筛选 · {{ coverage.papers }} 篇 PDF</strong>
          <p>
            已提取 {{ extracted }} / {{ coverage.pages }} 页
            <span v-if="coverage.empty">· {{ coverage.empty }} 页无文字</span>
          </p>
          <progress
            v-if="coverage.pages"
            :value="extracted"
            :max="coverage.pages"
            aria-label="正文提取进度"
          />
        </div>
        <button v-if="indexing" class="btn" :disabled="pausing" @click="pausing = true">
          {{ pausing ? '正在暂停…' : '暂停提取' }}
        </button>
        <button v-else-if="remaining" class="btn" :disabled="busy" @click="extract">
          {{ query.trim() ? '提取并检索' : '提取正文' }}
        </button>
      </div>
      <small v-if="coverage?.papers">
        只检索当前 PDF 版本的已提取文字和已保存的 OCR。
        <template v-if="remaining">还有 {{ remaining }} 页待提取，原文在本机处理。</template>
        <template v-if="coverage.empty">扫描页可在阅读器的「文字」面板进行 OCR。</template>
      </small>
      <small v-else-if="coverage">当前筛选范围没有 PDF。回到文献中心更改筛选条件或导入原文。</small>
      <p v-if="error" role="alert" class="notice error">
        {{ error }}
        <button class="text-button" @click="lookup()">重试</button>
      </p>
      <small v-else-if="progress || loading" role="status">
        {{ loading ? '正在查找…' : progress }}
      </small>
    </section>
    <section v-if="submitted && result && !loading" class="rf-stack" aria-label="正文检索结果">
      <h2 aria-live="polite">“{{ submitted }}” · 命中 {{ result.total }} 页</h2>
      <p v-if="!result.total">
        {{
          remaining ? '已提取的页面里没有匹配内容。' : '没有找到这个短语，可以换用更短的关键词。'
        }}
      </p>
      <RouterLink
        v-for="item in result.items"
        :key="item.paper_id + '-' + item.page"
        class="panel text-match"
        :to="{
          path: '/reader/' + item.paper_id,
          query: { version: item.version_id, page: item.page, find: submitted },
        }"
      >
        <div class="rf-stack">
          <strong>{{ item.title }}</strong>
          <small>
            PDF #{{ item.version_id }} · 第 {{ item.page }} 页{{ item.ocr ? ' · OCR' : '' }}
          </small>
          <p>
            {{ item.before }}
            <mark>{{ item.match }}</mark>
            {{ item.after }}
          </p>
        </div>
        <ChevronRight />
      </RouterLink>
      <Pager v-model="page" :data="result" :busy="busy" title="检索结果" />
    </section>
    <div v-else-if="!busy && coverage?.papers" class="text-example">
      <FileSearch />
      <p>输入关键词，打开结果即可回到原文所在页。</p>
    </div>
  </section>
</template>
