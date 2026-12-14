<script setup lang="ts">
import RunMetadataForm from './RunMetadataForm.vue'
import { useArchive } from './useArchive'
import type { Run } from '../../types/experiment'
import '../workspace.css'
const props = defineProps<{ runs: Run[] }>()
const {
  ids,
  key,
  metric,
  mode,
  direction,
  epoch,
  records,
  editor,
  feedback,
  dirty,
  error,
  ready,
  ranking,
  rankError,
  canRank,
  showArchived,
  missingRun,
  choose,
  ranked,
  visible,
  metrics,
  fields,
  save,
  rank,
  archive,
} = useArchive(props)
</script>
<template>
  <div class="rf-stack">
    <h1>实验档案</h1>
    <div class="rf-grid">
      <aside class="rf-stack">
        <button class="btn" :disabled="!ready" @click="archive">
          {{ showArchived ? '返回在研实验' : '查看已归档实验' }}
        </button>
        <small v-if="ready">选择最多 8 次实验，点击名称编辑配置</small>
        <small v-else-if="!error" role="status">正在读取实验配置…</small>
        <div class="rf-actions" v-for="r in visible" :key="r.id">
          <input
            type="checkbox"
            :aria-label="'对比 ' + r.name"
            v-model="ids"
            :value="r.id"
            :disabled="ids.length >= 8 && !ids.includes(r.id)"
          />
          <button
            class="text-button"
            :aria-current="key === r.id ? 'true' : undefined"
            @click="choose(r.id)"
          >
            {{ r.name }}
          </button>
          <small v-if="records[r.id]?.group">{{ records[r.id]?.group }}</small>
          <small v-if="dirty(r.id)" class="unsaved">未保存</small>
        </div>
      </aside>
      <div class="rf-stack">
        <p v-if="error" role="status">{{ error }}</p>
        <p v-if="missingRun" role="status" class="notice warning">
          未找到链接中的实验，请从列表重新选择。
        </p>
        <section class="rf-stack panel">
          <h2>指标排名与配置差异</h2>
          <div class="rf-actions">
            <select v-model="metric" aria-label="排名指标">
              <option v-for="m in metrics" :key="m">{{ m }}</option>
            </select>
            <select v-model="mode" aria-label="轮次">
              <option value="best">最佳轮次</option>
              <option value="last">最终轮次</option>
              <option value="epoch">指定轮次</option>
            </select>
            <input
              v-if="mode === 'epoch'"
              type="number"
              min="0"
              aria-label="指定轮次"
              v-model="epoch"
            />
            <select v-model="direction" aria-label="指标方向">
              <option value="max">越大越好</option>
              <option value="min">越小越好</option>
            </select>
            <button class="btn primary" :disabled="!canRank" @click="rank">生成排名</button>
          </div>
          <small v-if="ranking" role="status">正在生成排名…</small>
          <small v-else-if="rankError" role="status">{{ rankError }}</small>
          <div v-if="ranked.length" class="rf-table">
            <table>
              <thead>
                <tr>
                  <th>实验</th>
                  <th>{{ metric }}</th>
                  <th>Epoch</th>
                  <th>训练种子</th>
                  <th>代码版本</th>
                  <th v-for="k in fields" :key="k">{{ k }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="r in ranked" :key="r.id">
                  <td>
                    <RouterLink :to="'/experiments?run=' + r.id">{{ r.name }}</RouterLink>
                  </td>
                  <td>
                    <details v-if="r.source">
                      <summary>{{ r.value ?? '缺失' }}</summary>
                      <p>
                        {{ r.source.filename }} · 记录 {{ r.source.line }} · {{ r.source.metric }}
                      </p>
                      <code>{{ r.source.raw_row }}</code>
                      <p>{{ r.source.sha256 }}</p>
                    </details>
                    <span v-else>未记录</span>
                  </td>
                  <td>{{ r.source?.epoch ?? '—' }}</td>
                  <td>{{ runs.find((item) => item.id === r.id)?.seed ?? '—' }}</td>
                  <td>{{ records[r.id]?.code_version || '—' }}</td>
                  <td v-for="k in fields" :key="k">{{ records[r.id]?.parameters[k] ?? '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
        <RunMetadataForm
          v-if="editor"
          :key="key"
          v-model="editor.fields"
          :name="runs.find((r) => r.id === key)?.name ?? ''"
          :saving="editor.saving"
          :feedback="feedback"
          @save="save"
        />
      </div>
    </div>
  </div>
</template>
<style scoped>
.text-button[aria-current='true'] {
  text-decoration: underline;
  text-underline-offset: 4px;
}
.unsaved {
  color: var(--blue);
}
.rf-table {
  overflow: auto;
}
table {
  border-collapse: collapse;
  width: 100%;
  text-align: left;
}
td,
th {
  padding: 9px;
  border-bottom: 1px solid var(--edge);
  min-width: 92px;
}
summary {
  cursor: pointer;
  color: var(--blue);
}
</style>
