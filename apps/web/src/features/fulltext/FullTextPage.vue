<script setup lang="ts">
import { FileSearch, Database, Search, FileText, Languages } from '@lucide/vue'
import { languages } from '../reader/passageNote'
import { useFullText } from './useFullText'
import SearchResults from './SearchResults.vue'
import '../workspace.css'
import './fulltext.css'

const {
  query,
  state,
  translated,
  choose,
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
      <div class="rf-actions text-options">
        <div class="text-source" role="group" aria-label="检索内容">
          <button
            type="button"
            :aria-pressed="!translated"
            :disabled="indexing"
            @click="choose('original')"
          >
            <FileText />
            原文
          </button>
          <button
            type="button"
            :aria-pressed="translated"
            :disabled="indexing"
            @click="choose('translation')"
          >
            <Languages />
            已存译文
          </button>
        </div>
        <label v-if="translated">
          目标语言
          <select
            :value="state.language"
            @change="choose('translation', ($event.target as HTMLSelectElement).value)"
          >
            <option v-for="language in languages" :key="language">{{ language }}</option>
          </select>
        </label>
      </div>
      <form class="text-query" @submit.prevent="lookup()">
        <label>
          <Search />
          <input
            type="search"
            v-model="query"
            :disabled="indexing"
            :aria-label="translated ? '查找已存译文' : '查找论文正文'"
            required
            maxlength="200"
            :placeholder="
              translated
                ? '查找' + state.language + '译文中的术语或短语…'
                : '查找短语、方法名或公式编号…'
            "
          />
        </label>
        <button type="submit" class="btn primary" :disabled="busy || !query.trim()">
          {{ translated ? '检索译文' : '检索正文' }}
        </button>
      </form>
      <div v-if="coverage" class="text-cache">
        <Database />
        <div>
          <strong>当前筛选 · {{ coverage.papers }} 篇 PDF</strong>
          <p v-if="translated">
            {{ state.language }}译文可检索 {{ coverage.cached }} / {{ coverage.pages }} 页
            <span :class="{ 'stale-count': coverage.stale }">· {{ coverage.stale }} 页已过期</span>
          </p>
          <p v-else>
            已提取 {{ extracted }} / {{ coverage.pages }} 页
            <span v-if="coverage.empty">· {{ coverage.empty }} 页无文字</span>
          </p>
          <progress
            v-if="coverage.pages"
            :value="extracted"
            :max="coverage.pages"
            :aria-label="translated ? '译文覆盖进度' : '正文提取进度'"
          />
        </div>
        <button v-if="indexing" class="btn" :disabled="pausing" @click="pausing = true">
          {{ pausing ? '正在暂停…' : '暂停提取' }}
        </button>
        <button v-else-if="!translated && remaining" class="btn" :disabled="busy" @click="extract">
          {{ query.trim() ? '提取并检索' : '提取正文' }}
        </button>
      </div>
      <small v-if="coverage?.papers && translated">
        检索当前 PDF 版本中已保存的最新译文，含人工校订。检索只在本机进行。
        <template v-if="coverage.stale">
          已过期的译文因原文变化不计入结果，可在阅读器「对照翻译」中重译。
        </template>
      </small>
      <small v-else-if="coverage?.papers">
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
    <SearchResults
      v-if="state.q && result"
      v-model="page"
      :state="state"
      :result="result"
      :remaining="remaining"
      :busy="busy"
      @clear="lookup({ q: '' })"
    />
    <div v-else-if="!busy && coverage?.papers" class="text-example">
      <FileSearch />
      <p v-if="!translated">输入关键词，打开结果即可回到原文所在页。</p>
      <p v-else-if="coverage.cached">输入关键词，打开结果即可在阅读器中核对译文。</p>
      <p v-else>暂无可检索的{{ state.language }}译文。可切换目标语言，或在阅读器中翻译后再检索。</p>
    </div>
  </section>
</template>
