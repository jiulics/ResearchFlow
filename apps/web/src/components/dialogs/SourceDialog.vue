<script setup lang="ts">
import { ref, shallowRef } from 'vue'
import { LocateFixed, X } from '@lucide/vue'
import { api } from '../../api/runs'
import { errorText } from '../../api/http'
import type { Run, Source } from '../../types/experiment'
import { displayValue } from '../../utils/comparison'

const dialog = ref<HTMLDialogElement>()
const record = shallowRef<Source>()
const name = ref('')
const failure = ref('')
let request = 0

async function open(run: Run, epoch: number, metric: string) {
  const current = ++request
  name.value = run.name
  failure.value = ''
  record.value = undefined
  dialog.value?.showModal()
  try {
    const source = await api.source(run.id, epoch, metric)
    if (request === current) record.value = source
  } catch (e) {
    if (request === current) failure.value = errorText(e)
  }
}

defineExpose({ open })
</script>

<template>
  <dialog id="source-dialog" ref="dialog" aria-labelledby="source-title">
    <div class="modal-head">
      <LocateFixed />
      <h2 id="source-title">指标来源</h2>
      <button class="icon" aria-label="关闭来源" @click="dialog?.close()"><X /></button>
    </div>
    <div class="modal-content">
      <p v-if="failure" class="notice error" role="alert">{{ failure }}</p>
      <p v-else-if="!record" role="status">正在读取本地快照…</p>
      <template v-else>
        <h3>{{ name }} · Epoch {{ record.epoch }}</h3>
        <p class="source-number">{{ record.metric }} = {{ displayValue(record.value) }}</p>
        <dl class="record">
          <dt>文件</dt>
          <dd id="source-filename">{{ record.filename }}</dd>
          <dt>位置</dt>
          <dd>
            <span id="source-line">第 {{ record.line }} 行</span>
            ·
            <span id="source-column">第 {{ record.column }} 列</span>
          </dd>
          <dt>原始单元格</dt>
          <dd>
            <code id="source-value">{{ record.raw_value || '空单元格' }}</code>
          </dd>
          <dt>SHA-256</dt>
          <dd>
            <code id="source-hash">{{ record.sha256 }}</code>
          </dd>
        </dl>
        <h4>原始表头</h4>
        <pre id="source-header" tabindex="0">{{ record.raw_header }}</pre>
        <h4>原始记录</h4>
        <pre id="source-row" tabindex="0">{{ record.raw_row }}</pre>
        <p class="footnote">行号从 1 起算，包含表头和空行。</p>
      </template>
    </div>
  </dialog>
</template>
