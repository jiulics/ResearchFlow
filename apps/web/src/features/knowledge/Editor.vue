<script setup lang="ts">
import { ref } from 'vue'
import { Save, Plus, Download, Trash2, History } from '@lucide/vue'
import DocumentHistory from './DocumentHistory.vue'
import CitationTools from './citations/CitationTools.vue'
import { templates, type Kind } from './types'
import { useEditor } from './useEditor'
import MediaLibrary from './MediaLibrary.vue'
import Sources from './Sources.vue'
import MarkdownView from './MarkdownView.vue'
import '../workspace.css'
const historyOpen = ref(false)
const editor = ref<HTMLTextAreaElement>()
const props = defineProps<{ kind: Kind }>()
const {
  report,
  label,
  busy,
  dirty,
  stale,
  latest,
  restored,
  refresh,
  draft,
  list,
  search,
  mode,
  status,
  format,
  matches,
  links,
  select,
  save,
  remove,
  references,
} = useEditor(props)
</script>
<template>
  <section class="rf-stack">
    <h1>{{ report ? '成果中心' : '知识笔记' }}</h1>
    <fieldset class="rf-grid" :disabled="busy" :aria-busy="busy">
      <aside class="rf-stack">
        <button class="btn primary" @click="select()">
          <Plus />
          新建{{ label }}
        </button>
        <input v-model="search" :placeholder="'搜索' + label" />
        <div class="rf-stack rf-scroll">
          <button
            v-for="item in matches"
            :key="item.id"
            class="rf-card"
            :class="{ selected: item.id === draft.id }"
            @click="select(item)"
          >
            <strong>{{ item.title }}</strong>
            <br />
            <small>{{ item.body.slice(0, 55) }}</small>
          </button>
        </div>
      </aside>
      <div class="rf-stack panel">
        <div class="rf-actions">
          <button
            v-for="option in ['编辑', '预览']"
            :key="option"
            class="btn"
            :class="{ primary: option === mode }"
            @click="mode = option"
          >
            {{ option }}
          </button>
          <select aria-label="所属项目" v-model="draft.project_id">
            <option :value="null">独立文档</option>
            <option v-for="p in list[2]" :key="p.id" :value="p.id">{{ p.name }}</option>
          </select>
          <button class="btn" :disabled="stale" @click="save()">
            <Save />
            保存{{ label }}
          </button>
          <button v-if="draft.id" class="btn" @click="historyOpen = true">
            <History />
            版本历史 · v{{ draft.version }}
          </button>
          <button
            v-if="draft.id"
            :disabled="stale"
            class="icon"
            aria-label="删除文档"
            @click="remove"
          >
            <Trash2 />
          </button>
        </div>
        <div v-if="stale" class="rf-card rf-stack" role="alert">
          <p>
            {{
              latest ? '文档已更新到 v' + latest.version : '文档已移出当前列表'
            }}。当前输入仍保留在编辑器中。
          </p>
          <div class="rf-actions">
            <button class="btn primary" @click="save(false, true)">另存为副本</button>
            <button v-if="latest" class="btn" @click="select(latest)">打开最新版本</button>
          </div>
        </div>
        <p v-if="status && !stale" role="status">{{ status }}</p>
        <template v-if="mode === '编辑'">
          <input v-model="draft.title" placeholder="文档标题" class="rf-title" />
          <div v-if="!draft.body" class="rf-actions">
            <small>插入模板</small>
            <button
              class="btn"
              v-for="(value, key) in templates"
              :key="key"
              @click="draft.body = value"
            >
              {{ key }}
            </button>
          </div>
          <textarea
            v-model="draft.body"
            ref="editor"
            aria-label="Markdown 正文"
            placeholder="支持 Markdown 和 $LaTeX$ 公式"
            rows="13"
          />
          <MediaLibrary v-model="draft" />
          <CitationTools v-model="draft" :editor="editor" />
          <details v-for="link in links" :key="link.field">
            <summary>关联{{ link.label }} · {{ draft[link.field].length }}</summary>
            <div class="rf-actions">
              <label v-for="item in link.options" :key="item.id">
                <input type="checkbox" v-model="draft[link.field]" :value="item.id" />
                {{ item.name }}
              </label>
            </div>
            <button
              v-if="link.field === 'papers' && draft.papers.length"
              class="btn"
              @click="references"
            >
              插入参考文献
            </button>
          </details>
        </template>
        <template v-else>
          <h2>{{ draft.title }}</h2>
          <MarkdownView :body="draft.body" />
        </template>
        <Sources :items="draft.evidence" />
        <div class="rf-actions">
          <select v-model="format" aria-label="文档格式">
            <option value="docx">Word</option>
            <option value="pdf">PDF</option>
            <option value="md">Markdown</option>
          </select>
          <button class="btn" :disabled="stale" @click="save(true)">
            <Download />
            保存并导出
          </button>
        </div>
      </div>
    </fieldset>
    <DocumentHistory
      v-if="historyOpen && draft.id"
      :id="draft.id"
      :version="draft.version || 1"
      :dirty="dirty"
      @close="historyOpen = false"
      @restored="restored"
      @stale="refresh"
    />
  </section>
</template>
<style scoped>
fieldset {
  border: 0;
  min-inline-size: 0;
  margin: 0;
  padding: 0;
}
.rf-title {
  font-weight: 600;
  font-size: 19px;
}
summary {
  cursor: pointer;
  color: var(--body);
}
</style>
