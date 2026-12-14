<script setup lang="ts">
import { ref } from 'vue'
import { FileCheck } from '@lucide/vue'
import { errorText } from '../../api/http'
import { send } from '../shared'

type Report = { matches: string[]; changed: string[]; missing: string[]; redirected: string[] }
const props = defineProps<{ serverId: number; jobId: string }>()
const report = ref<Report>()
const busy = ref(false)
const error = ref('')

async function check() {
  busy.value = true
  error.value = ''
  report.value = undefined
  try {
    report.value = await send<Report>(
      '/servers/' + props.serverId + '/jobs/' + props.jobId + '/verify',
      {},
    )
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="stack">
    <div>
      <button type="button" class="btn" :disabled="busy" @click="check">
        <FileCheck />
        {{ busy ? '正在核对…' : '核对远端代码' }}
      </button>
    </div>
    <p v-if="error" class="notice error" role="alert">{{ error }}</p>
    <div v-if="report" role="status" class="stack">
      <small>与提交快照一致 {{ report.matches.length }} 个文件</small>
      <small v-for="name in report.changed" :key="name">已修改 · {{ name }}</small>
      <small v-for="name in report.missing" :key="name">已缺失 · {{ name }}</small>
      <small v-for="name in report.redirected" :key="name">路径已改变 · {{ name }}</small>
      <p
        v-if="report.changed.length + report.missing.length + report.redirected.length"
        class="notice warning"
      >
        远端代码有变动。请核对变动来自哪次训练，并从本机重新上传要运行的版本。
      </p>
    </div>
  </div>
</template>
