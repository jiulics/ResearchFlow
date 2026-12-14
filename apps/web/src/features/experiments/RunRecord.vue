<script setup lang="ts">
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
  draft,
  error,
  params,
  tags,
  showArchived,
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
        <button class="btn" @click="archive">
          {{ showArchived ? '返回在研实验' : '查看已归档实验' }}
        </button>
        <small>选择最多 8 次实验，点击名称编辑配置</small>
        <div class="rf-actions" v-for="r in visible" :key="r.id">
          <input
            type="checkbox"
            :aria-label="'对比 ' + r.name"
            v-model="ids"
            :value="r.id"
            :disabled="ids.length >= 8 && !ids.includes(r.id)"
          />
          <button class="text-button" @click="key = r.id">{{ r.name }}</button>
          <small>{{ records[r.id]?.group }}</small>
        </div>
      </aside>
      <div class="rf-stack">
        <p v-if="error" role="status">{{ error }}</p>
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
            <input v-if="mode === 'epoch'" type="number" aria-label="指定轮次" v-model="epoch" />
            <select v-model="direction" aria-label="指标方向">
              <option value="max">越大越好</option>
              <option value="min">越小越好</option>
            </select>
            <button class="btn primary" :disabled="!metric || !ids.length" @click="rank">
              生成排名
            </button>
          </div>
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
        <form v-if="draft" class="panel rf-stack" @submit.prevent="save">
          <h2>{{ runs.find((r) => r.id === key)?.name }}</h2>
          <div class="rf-actions">
            <label>
              实验分组
              <input v-model="draft.group" />
            </label>
            <label>
              标签
              <input v-model="tags" placeholder="逗号分隔" />
            </label>
            <label>
              代码版本
              <input v-model="draft.code_version" placeholder="Git 提交或快照编号" />
            </label>
            <label>
              运行环境
              <input v-model="draft.environment" />
            </label>
            <label>
              链路种子
              <input type="number" v-model.number="draft.link_seed" />
            </label>
            <label>
              交叉验证折次
              <input type="number" v-model.number="draft.fold" />
            </label>
            <label>
              重采样种子
              <input type="number" v-model.number="draft.resampling_seed" />
            </label>
          </div>
          <label>
            超参数 JSON
            <textarea v-model="params" rows="3" />
          </label>
          <label>
            实验备注
            <textarea v-model="draft.notes" rows="3" />
          </label>
          <div class="rf-actions">
            <button class="btn primary">保存配置</button>
            <label>
              <input v-model="draft.archived" type="checkbox" />
              归档此实验
            </label>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>
<style scoped>
label input[type='number'],
label input:not([type]) {
  display: block;
  width: 175px;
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
