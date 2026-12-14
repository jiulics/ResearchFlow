<script setup lang="ts">
import { ref } from 'vue'
import { api } from '../../../api/runs'
import type { Run } from '../../../types/experiment'
import EditorDialog from '../../../components/dialogs/EditorDialog.vue'
import { freeze, type Snapshot } from './source'

const props = defineProps<{ snapshot: Snapshot; displayPath?: string }>()
const emit = defineEmits<{ close: []; imported: [run: Run] }>()
const name = ref(props.snapshot.name.replace(/\.csv$/i, '') + ' · ' + props.snapshot.changedAt)
const dataset = ref('')
const seed = ref<number>()
const evaluation = ref('')
async function save() {
  if (!name.value.trim()) throw new Error('请填写实验名称')
  const form = new FormData()
  form.set('file', freeze(props.snapshot))
  form.set('name', name.value.trim())
  if (dataset.value.trim()) form.set('dataset', dataset.value.trim())
  if (typeof seed.value === 'number') form.set('seed', String(seed.value))
  if (evaluation.value.trim()) form.set('evaluation', evaluation.value.trim())
  const run = await api.import(form)
  emit('imported', run)
}
</script>
<template>
  <EditorDialog title="导入训练快照" :save="save" submit="确认导入" @close="emit('close')">
    <p class="footnote snapshot-info">
      {{ displayPath || snapshot.name }} · {{ snapshot.csv.rows.length }} 条记录 ·
      {{ snapshot.offset }} 字节
      <template v-if="snapshot.csv.pending.length">。正在写入的末行留待下次导入。</template>
    </p>
    <label>
      实验名称
      <input v-model="name" name="snapshot-name" required maxlength="256" autofocus />
    </label>
    <div class="form-line">
      <label>
        数据集
        <input v-model="dataset" name="snapshot-dataset" maxlength="512" />
      </label>
      <label>
        训练种子
        <input
          v-model.number="seed"
          type="number"
          min="0"
          max="9007199254740991"
          name="snapshot-seed"
        />
      </label>
    </div>
    <label>
      评估设置
      <textarea v-model="evaluation" name="snapshot-evaluation" rows="2" maxlength="4096" />
    </label>
  </EditorDialog>
</template>

<style scoped>
.snapshot-info {
  overflow-wrap: anywhere;
}
</style>
