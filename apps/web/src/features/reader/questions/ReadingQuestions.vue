<script setup lang="ts">
import { computed, defineAsyncComponent } from 'vue'
import { anchor } from '../parallel'
import type { Mark } from '../pdf'
import Sources from '../../knowledge/Sources.vue'
import { usePageQuestion, type PageScope } from './usePageQuestion'
import './questions.css'

const MarkdownView = defineAsyncComponent(() => import('../../knowledge/MarkdownView.vue'))
const props = defineProps<PageScope>()
const emit = defineEmits<{ locate: [target: Mark] }>()
const {
  items,
  selected,
  words,
  loading,
  saving,
  failure,
  hint,
  model,
  question,
  result,
  reload,
  submit,
} = usePageQuestion(props)
const blocked = computed(
  () => loading.value || saving.value || !selected.value.length || words.value > 16000,
)
const examples = [
  ['概括观点', '概括选段里的主要观点，逐条标出原文依据。'],
  ['实验条件', '选段使用了哪些数据集、指标和实验设置？哪些条件没有说明？'],
  ['解释术语', '解释选段里的专业术语，保留原文名称和符号。'],
]
</script>
<template>
  <section class="page-questions rf-stack" aria-label="选段问答">
    <div class="rf-actions">
      <h2>选段问答</h2>
      <small>PDF #{{ version }} · 第 {{ page }} 页</small>
      <button class="text-button" :disabled="saving || loading" @click="reload++">刷新段落</button>
    </div>
    <small v-if="loading" role="status">正在读取原文…</small>
    <p v-else-if="!items.length && !failure">
      本页还没有可选文字。可先在「文字」面板运行本地 OCR。
    </p>
    <template v-else-if="items.length">
      <small>{{ hint || '勾选原文，或直接在 PDF 中划词。' }} 仅使用本次选中的段落。</small>
      <div class="source-paragraphs">
        <div v-for="(item, i) in items" :key="i" :class="{ chosen: selected.includes(i) }">
          <label>
            <input
              type="checkbox"
              v-model="selected"
              :value="i"
              :aria-label="'勾选第 ' + (i + 1) + ' 段'"
              :disabled="saving || (selected.length >= 8 && !selected.includes(i))"
            />
            <span>
              <b>第 {{ i + 1 }} 段</b>
              {{ item.original }}
            </span>
          </label>
          <button
            v-if="item.rects.length"
            class="text-button"
            @click="emit('locate', anchor(item, page, i))"
          >
            定位
          </button>
        </div>
      </div>
      <small aria-live="polite">
        已选 {{ selected.length }} / 8 段 · {{ words }} 字符{{
          words > 16000 ? '，请分成几次提问' : ''
        }}
      </small>
      <div class="rf-actions">
        <button
          v-for="[name, text] in examples"
          :key="name"
          class="text-button"
          :disabled="saving"
          @click="question = text"
        >
          {{ name }}
        </button>
      </div>
      <textarea
        v-model="question"
        maxlength="6000"
        rows="3"
        :disabled="saving"
        aria-label="关于选段的问题"
        placeholder="写下问题，或直接保存原文摘录…"
      />
      <div class="rf-actions">
        <button class="btn" :disabled="blocked" @click="submit(false)">保存摘录</button>
        <button
          class="btn primary"
          :disabled="blocked || !model.configured || !question.trim()"
          @click="submit(true)"
        >
          根据选段回答
        </button>
      </div>
      <small v-if="model.configured">
        提问时将问题和所选原文连同出处发送给 {{ model.model }}。保存摘录时只写入本机。
      </small>
      <small v-else>
        可直接在本机保存摘录。
        <RouterLink to="/settings">配置模型</RouterLink>
        后可按原文回答。
      </small>
    </template>
    <p v-if="failure" role="alert" class="notice">{{ failure }}</p>
    <small v-if="saving" role="status">正在整理选段…</small>
    <article v-if="result" class="rf-card rf-stack">
      <h2>{{ result.details.generated ? '选段回答' : '摘录已保存' }}</h2>
      <strong>{{ result.question }}</strong>
      <MarkdownView v-if="result.details.generated" :body="result.answer" />
      <Sources :items="result.evidence" />
      <RouterLink :to="{ path: '/assistant', query: { analysis: result.id } }">
        在助手中整理报告 →
      </RouterLink>
    </article>
  </section>
</template>
