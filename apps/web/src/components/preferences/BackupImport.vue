<script setup lang="ts">
import { FolderOpen } from '@lucide/vue'
import { bytes } from '../../utils/display'
import { countLabels } from './backupImport'
import { useImport } from './useImport'

defineProps<{ disabled: boolean }>()
const emit = defineEmits<{ busy: [value: boolean]; restored: [previous: string] }>()
const { picker, selected, preview, progress, reading, error, stop, inspect, clear, restore } =
  useImport(
    (busy) => emit('busy', busy),
    (name) => emit('restored', name),
  )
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
      <small>从其他电脑迁入 · 最大 8 GiB</small>
    </div>
    <div v-if="progress" class="tools-row">
      <span role="status">{{ progress }}</span>
      <button v-if="reading" type="button" class="text-button" @click="stop">取消读取</button>
    </div>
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
      <small v-if="preview.staged">
        已校验的临时副本保留 10 分钟。恢复时使用此副本，无需重读文件。
      </small>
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
