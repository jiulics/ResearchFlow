<script setup lang="ts">
import { ref } from 'vue'
import { json } from '../../../api/http'
import EditorDialog from '../../../components/dialogs/EditorDialog.vue'
import ArtifactFields from '../ArtifactFields.vue'
import type { JobResult } from '../types'
import type { Curve } from './curve'

const props = defineProps<{ base: string; path: string; view: Curve }>()
const emit = defineEmits<{ close: []; archived: [result: JobResult] }>()
const fields = ref<InstanceType<typeof ArtifactFields>>()
const { receipt, data, csv } = props.view

async function save() {
  const form = new FormData()
  form.set('config', JSON.stringify({ path: props.path, receipt, ...fields.value?.values() }))
  form.set('file', data.slice(0, receipt.length, 'text/csv'), props.path.split('/').at(-1)!)
  const result = await json<{ id: number; sha256: string }>(props.base + '/snapshot', {
    method: 'POST',
    body: form,
  })
  emit('archived', { run_id: result.id, relative_path: props.path, sha256: result.sha256 })
}
</script>

<template>
  <EditorDialog title="导入已锁定的曲线" submit="确认导入" :save="save" @close="emit('close')">
    <div class="stack">
      <p>本次导入 {{ csv.rows.length }} 条完整记录，共 {{ receipt.length }} 字节。已暂停跟踪。</p>
      <code>{{ path }} · {{ new Date(receipt.observed_at).toLocaleString() }}</code>
      <code>SHA-256 {{ receipt.sha256 }}</code>
      <ArtifactFields ref="fields" />
    </div>
  </EditorDialog>
</template>
