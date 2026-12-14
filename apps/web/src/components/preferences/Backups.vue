<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Archive, Database, Download } from '@lucide/vue'
import { libraryApi } from '../../api/library'
import { errorText } from '../../api/http'
import { isExample, viewStorage, tabStorage } from '../../api/workspaceMode'
import BackupImport from './BackupImport.vue'
import { confirmRestore } from './backupImport'
import type { Backup } from '../../types/library'
import { bytes, displayDate } from '../../utils/display'
import { download } from '../../features/shared'
const entries = ref<Backup[]>([])
const busy = ref(false)
const failure = ref('')
const importing = ref(false)
const locked = computed(() => busy.value || importing.value)
const recovery = tabStorage.getItem('rf.backup.recovery')
tabStorage.removeItem('rf.backup.recovery')

async function refresh(action?: () => Promise<unknown>) {
  if (locked.value) return
  busy.value = true
  failure.value = ''
  try {
    await action?.()
    entries.value = await libraryApi.backups()
  } catch (e) {
    failure.value = errorText(e)
  } finally {
    busy.value = false
  }
}
function restored(previous: string) {
  viewStorage.removeItem('researchflow.view.v1')
  tabStorage.removeItem('rf.draft.note')
  tabStorage.removeItem('rf.draft.report')
  tabStorage.setItem('rf.backup.recovery', previous)
  location.reload()
}
function restore(name: string) {
  if (!confirmRestore(name)) return
  refresh(async () => {
    const response = await libraryApi.restoreBackup(name)
    const result = await response.json()
    restored(result.previous.name)
  })
}
onMounted(() => refresh())
</script>

<template>
  <section class="panel settings-panel">
    <div class="section-head">
      <h2>
        <Database />
        数据备份
      </h2>
      <button class="btn" :disabled="locked" @click="refresh(libraryApi.backup)">
        <Archive />
        创建备份
      </button>
    </div>
    <p v-if="recovery" role="status" class="recovery">
      工作库已恢复。原库恢复点为
      <code>{{ recovery }}</code>
    </p>
    <BackupImport
      v-if="!isExample"
      :disabled="busy"
      @busy="importing = $event"
      @restored="restored"
    />
    <p v-if="failure" class="notice error" role="alert">{{ failure }}</p>
    <p v-else-if="!entries.length" class="footnote">尚未创建本地备份</p>
    <div v-for="entry in entries" :key="entry.name" class="section-head backup-item">
      <span>
        {{ entry.name }}
        <small>{{ displayDate(entry.created_at) }} · {{ bytes(entry.size) }}</small>
      </span>
      <div class="tools-row">
        <button
          class="text-button"
          :disabled="locked"
          @click="refresh(() => download('/backups/' + encodeURIComponent(entry.name), entry.name))"
        >
          <Download />
          下载
        </button>
        <button class="btn" :disabled="locked" @click="restore(entry.name)">恢复</button>
      </div>
    </div>
  </section>
</template>
<style scoped>
.recovery {
  padding: 12px;
  border-radius: 8px;
  background: var(--tint);
  font-size: 14px;
  overflow-wrap: anywhere;
}
</style>
