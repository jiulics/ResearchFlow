<script setup lang="ts">
import { ref, shallowRef } from 'vue'
import { FolderOpen } from '@lucide/vue'
import { errorText } from '../../api/http'
import { bytes } from '../../utils/display'
import {
  countLabels,
  confirmRestore,
  inspectBackup,
  restoreExternal,
  type Preview,
} from './backupImport'

defineProps<{ disabled: boolean }>()
const emit = defineEmits<{ busy: [value: boolean]; restored: [previous: string] }>()
const picker = ref<HTMLInputElement>()
const selected = shallowRef<File>()
const preview = ref<Preview>()
const progress = ref('')
const error = ref('')

function clear() {
  preview.value = undefined
  selected.value = undefined
  error.value = ''
}

async function perform(message: string, action: () => Promise<void>) {
  progress.value = message
  emit('busy', true)
  try {
    await action()
  } catch (e) {
    clear()
    error.value = errorText(e)
  } finally {
    progress.value = ''
    emit('busy', false)
  }
}

async function inspect() {
  const file = picker.value?.files?.[0]
  if (!file || !picker.value) return
  picker.value.value = ''
  clear()
  if (file.size > 100 * 1024 * 1024) {
    error.value = '请选择 100 MiB 以内的工作库备份。'
    return
  }
  await perform('正在只读预检备份…', async () => {
    preview.value = await inspectBackup(file)
    selected.value = file
  })
}

async function restore() {
  const file = selected.value
  const metadata = preview.value
  if (!file || !metadata || !confirmRestore(file.name)) return
  await perform('正在重新校验文件、创建原库恢复点并恢复数据…', async () => {
    const result = await restoreExternal(file, metadata)
    emit('restored', result.previous.name)
  })
}
</script>
<template>
  <div class="portable">
    <div class="tools-row">
      <input
        ref="picker"
        type="file"
        accept=".sqlite3,.sqlite,.db"
        aria-label="工作库备份文件"
        hidden
        @change="inspect"
      />
      <button class="btn" type="button" :disabled="disabled || !!progress" @click="picker?.click()">
        <FolderOpen />
        选择备份文件
      </button>
      <small>从其他电脑迁入 · 最多 100 MiB</small>
    </div>
    <p v-if="progress" role="status">{{ progress }}</p>
    <p v-if="error" role="alert" class="notice error">{{ error }}</p>
    <article v-if="selected && preview" aria-label="备份预检">
      <strong>只读预检通过 · {{ selected.name }}</strong>
      <p>
        {{ bytes(preview.size) }} · 数据库版本 v{{ preview.version }}
        <span v-if="preview.version !== preview.current_version">
          ，恢复时升级至 v{{ preview.current_version }}
        </span>
      </p>
      <dl>
        <div v-for="(label, key) in countLabels" :key="key">
          <dt>{{ label }}</dt>
          <dd>{{ preview.counts[key] }}</dd>
        </div>
      </dl>
      <code>SHA-256 {{ preview.sha256 }}</code>
      <p>
        请核对文件和记录数量。恢复会替换当前工作库并保留原库恢复点。模型密钥需在新设备上重新配置。
      </p>
      <div class="tools-row">
        <button class="btn primary" :disabled="disabled || !!progress" @click="restore">
          恢复所选备份
        </button>
        <button class="btn" :disabled="disabled || !!progress" @click="clear">取消</button>
      </div>
    </article>
  </div>
</template>
<style scoped>
.portable,
article {
  display: grid;
  gap: 12px;
  font-size: 14px;
  line-height: 1.65;
  overflow-wrap: anywhere;
}
article {
  padding: 16px;
  background: var(--soft);
  border-radius: 12px;
  gap: 8px;
}
small,
dt,
p {
  color: var(--body);
}
dl {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 8px;
  padding: 10px 0;
  margin: 0;
}
dd {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  color: var(--ink);
}
code {
  font-size: 12px;
  user-select: all;
}
@media (max-width: 520px) {
  dl {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
</style>
