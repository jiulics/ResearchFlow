<script setup lang="ts">
import { ChevronRight } from '@lucide/vue'
import Pager from '../projects/Pager.vue'
import { destination, type Search, type Results } from './searchState'

defineProps<{ state: Search; result: Results; remaining: number; busy: boolean }>()
const page = defineModel<number>({ required: true })
const emit = defineEmits<{ clear: [] }>()
</script>
<template>
  <section
    class="rf-stack"
    :aria-label="state.source === 'translation' ? '译文检索结果' : '正文检索结果'"
  >
    <div class="rf-actions text-options">
      <h2 aria-live="polite">“{{ state.q }}” · 命中 {{ result.total }} 页</h2>
      <button type="button" class="text-button" :disabled="busy" @click="emit('clear')">
        清空关键词
      </button>
    </div>
    <p v-if="result.coverage.papers && state.source === 'translation' && !result.coverage.cached">
      暂无可检索的{{ state.language }}译文。可切换目标语言，或在阅读器中翻译后再检索。
    </p>
    <p v-else-if="result.coverage.papers && !result.total">
      {{
        remaining && state.source === 'original'
          ? '已提取的页面里没有匹配内容。'
          : '没有找到这个短语，可以换用更短的关键词。'
      }}
    </p>
    <RouterLink
      v-for="item in result.items"
      :key="item.paper_id + '-' + item.version_id + '-' + item.page"
      class="panel text-match"
      :to="destination(item, state.q)"
    >
      <div class="rf-stack">
        <strong>{{ item.title }}</strong>
        <small>
          PDF #{{ item.version_id }} · 第 {{ item.page }} 页
          <template v-if="item.language">
            · {{ item.language }}译文{{ item.ocr ? ' · 原文来自 OCR' : '' }}
          </template>
          <template v-else-if="item.ocr">· OCR</template>
        </small>
        <p>
          <span>{{ item.before }}</span>
          <mark>{{ item.match }}</mark>
          <span>{{ item.after }}</span>
        </p>
      </div>
      <ChevronRight />
    </RouterLink>
    <Pager v-model="page" :data="result" :busy="busy" title="检索结果" />
  </section>
</template>
