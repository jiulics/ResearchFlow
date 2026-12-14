<script setup lang="ts">
import { ref } from 'vue'
import { FileSpreadsheet, X } from '@lucide/vue'
import { api } from '../../api/runs'
import { errorText } from '../../api/http'
import type { Run } from '../../types/experiment'

const emit = defineEmits<{ imported: [run: Run] }>()
const dialog = ref<HTMLDialogElement>()
const form = ref<HTMLFormElement>()
const failure = ref('')
const sending = ref(false)
const paste = ref(false)
const text = ref('')

function open() {
  paste.value = false
  text.value = ''
  form.value?.reset()
  failure.value = ''
  dialog.value?.showModal()
}

async function submit() {
  if (sending.value || !form.value) return
  failure.value = ''
  const data = new FormData(form.value)
  if (paste.value) {
    const csv = text.value.includes('\t')
      ? text.value
          .split('\n')
          .map((row) =>
            row
              .split('\t')
              .map((cell) => (/[",]/.test(cell) ? '"' + cell.replaceAll('"', '""') + '"' : cell))
              .join(','),
          )
          .join('\n')
      : text.value
    data.set('file', new File([csv], 'manual.csv', { type: 'text/csv' }))
  }
  if (!String(data.get('name')).trim()) {
    failure.value = '请输入实验名。'
    return
  }
  if ((data.get('file') as File).size > 10 * 1024 * 1024) {
    failure.value = '训练日志不能超过 10 MiB。'
    return
  }
  for (const key of ['dataset', 'seed', 'evaluation']) {
    if (!String(data.get(key)).trim()) data.delete(key)
  }
  sending.value = true
  try {
    const run = await api.import(data)
    dialog.value?.close()
    emit('imported', run)
  } catch (e) {
    failure.value = errorText(e)
  } finally {
    sending.value = false
  }
}

defineExpose({ open })
</script>

<template>
  <dialog
    ref="dialog"
    id="import-dialog"
    aria-labelledby="import-title"
    @cancel="sending && $event.preventDefault()"
  >
    <div class="modal-head">
      <FileSpreadsheet />
      <h2 id="import-title">导入实验</h2>
      <button class="icon" :disabled="sending" aria-label="关闭导入" @click="dialog?.close()">
        <X />
      </button>
    </div>
    <form ref="form" @submit.prevent="submit">
      <fieldset :disabled="sending">
        <div class="segment">
          <button type="button" :aria-pressed="!paste" @click="paste = false">选择文件</button>
          <button id="paste-log" type="button" :aria-pressed="paste" @click="paste = true">
            手动录入
          </button>
        </div>
        <label v-if="paste">
          表格数据
          <textarea
            id="manual-log"
            v-model="text"
            required
            rows="5"
            :placeholder="'epoch,score,loss\n1,0.4,0.6\n2,0.5,0.4'"
          ></textarea>
          <small>粘贴含 epoch 表头的逗号或制表符分隔数据，将保存为 manual.csv。</small>
        </label>
        <label v-else class="file-box">
          训练日志
          <input type="file" name="file" required />
          <small>
            CSV（epoch 列）、XLSX（第一张表）、JSONL 或 TensorBoard 标量文件。最大 10 MiB。
          </small>
        </label>
        <label>
          实验名称
          <input name="name" maxlength="256" required placeholder="例如 Baseline" />
        </label>
        <div class="form-line">
          <label>
            数据集
            <small>选填</small>
            <input name="dataset" maxlength="512" placeholder="名称、版本或划分" />
          </label>
          <label>
            训练种子
            <small>选填</small>
            <input
              type="number"
              name="seed"
              min="0"
              max="9007199254740991"
              step="1"
              placeholder="非负整数"
            />
          </label>
        </div>
        <label>
          评估设置
          <small>选填</small>
          <textarea
            name="evaluation"
            rows="2"
            maxlength="4096"
            placeholder="例如验证集、图像分辨率、IoU 阈值"
          ></textarea>
        </label>
        <p v-if="failure" id="import-error" class="notice error" role="alert">{{ failure }}</p>
      </fieldset>
      <div class="modal-actions">
        <button type="button" class="btn" :disabled="sending" @click="dialog?.close()">取消</button>
        <button id="submit-import" class="btn primary" type="submit" :disabled="sending">
          {{ sending ? '导入中…' : '确认导入' }}
        </button>
      </div>
    </form>
  </dialog>
</template>
