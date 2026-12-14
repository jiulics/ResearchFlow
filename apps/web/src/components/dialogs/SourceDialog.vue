<script setup lang="ts">
import { computed, ref, shallowRef } from 'vue'
import { Download, LocateFixed, X } from '@lucide/vue'
import { download } from '../../features/shared'
import { api } from '../../api/runs'
import { errorText } from '../../api/http'
import type { Run, Source } from '../../types/experiment'
import { displayValue } from '../../utils/comparison'

const dialog = ref<HTMLDialogElement>()
const record = shallowRef<Source>()
const name = ref('')
const id = ref(0)
const csv = computed(() => record.value?.filename.toLowerCase().endsWith('.csv'))
const excel = computed(() => record.value?.filename.toLowerCase().endsWith('.xlsx'))
const table = computed(() => csv.value || excel.value)
const tensor = computed(
  () => !table.value && !/\.(jsonl|ndjson)$/i.test(record.value?.filename || ''),
)
const exportError = ref('')
async function original() {
  try {
    await download('/runs/' + id.value + '/original', record.value!.filename)
  } catch (e) {
    exportError.value = errorText(e)
  }
}
const failure = ref('')
let request = 0

async function open(run: Pick<Run, 'id' | 'name' | 'sha256'>, epoch: number, metric: string) {
  const current = ++request
  name.value = run.name
  id.value = run.id
  exportError.value = ''
  failure.value = ''
  record.value = undefined
  dialog.value?.showModal()
  try {
    const source = await api.source(run.id, epoch, metric)
    if (request !== current) return
    if (source.sha256 !== run.sha256) {
      failure.value = '当前文件与引用时的文件不同，请检查项目或历史备份。'
      return
    }
    record.value = source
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
            <span id="source-line" v-if="record.line">
              第 {{ record.line }} {{ tensor ? '条事件' : '行' }}
            </span>
            <span v-else>该步未记录此指标</span>
            ·
            <span id="source-column" v-if="record.column">
              第 {{ record.column }} {{ table ? '列' : tensor ? '项标量' : '个字段' }}
            </span>
            <span v-else>指标缺失</span>
          </dd>
          <dt>{{ table ? '原始单元格' : '记录值' }}</dt>
          <dd>
            <code id="source-value">{{ record.raw_value || (table ? '空单元格' : '未记录') }}</code>
          </dd>
          <dt>SHA-256</dt>
          <dd>
            <code id="source-hash">{{ record.sha256 }}</code>
          </dd>
        </dl>
        <h4>
          {{ csv ? '原始表头' : excel ? '工作表与单元格' : tensor ? '标量标签' : '字段路径' }}
        </h4>
        <pre id="source-header" tabindex="0">{{ record.raw_header }}</pre>
        <h4>{{ tensor ? '事件解码' : excel ? '工作表行数据' : '原始记录' }}</h4>
        <pre id="source-row" tabindex="0">{{ record.raw_row }}</pre>
        <p v-if="csv" class="footnote">行号从 1 起算，包含表头和空行。</p>
        <button class="text-button" @click="original">
          <Download />
          下载原始日志
        </button>
        <p v-if="exportError" class="notice error" role="alert">{{ exportError }}</p>
      </template>
    </div>
  </dialog>
</template>
