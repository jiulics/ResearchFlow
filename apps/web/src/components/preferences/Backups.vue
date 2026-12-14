<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Archive, Database, Download } from '@lucide/vue'
import { libraryApi } from '../../api/library'
import { errorText } from '../../api/http'
import type { Backup } from '../../types/library'
import { bytes, displayDate } from '../../utils/display'
import { download } from '../../features/shared'
const entries = ref<Backup[]>([])
const busy = ref(false)
const failure = ref('')

async function refresh(action?: () => Promise<unknown>) {
  if (busy.value) return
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
function restore(name: string) {
  if (!window.confirm('将当前工作台恢复到备份「' + name + '」？现有数据将被覆盖。')) return
  refresh(async () => {
    await libraryApi.restoreBackup(name)
    localStorage.removeItem('researchflow.view.v1')
    location.reload()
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
      <button class="btn" :disabled="busy" @click="refresh(libraryApi.backup)">
        <Archive />
        创建备份
      </button>
    </div>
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
          :disabled="busy"
          @click="refresh(() => download('/backups/' + encodeURIComponent(entry.name), entry.name))"
        >
          <Download />
          下载
        </button>
        <button class="btn" :disabled="busy" @click="restore(entry.name)">恢复</button>
      </div>
    </div>
  </section>
</template>
