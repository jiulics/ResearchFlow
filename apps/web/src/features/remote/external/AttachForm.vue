<script setup lang="ts">
import { ref } from 'vue'
import type { Target } from './types'

defineProps<{ cancelable: boolean; busy: boolean }>()
const emit = defineEmits<{ attach: [target: Target]; cancel: [] }>()
const name = ref('')
const pid = ref<number>()
const path = ref('')

function connect() {
  if (pid.value && name.value)
    emit('attach', { name: name.value, pid: pid.value, log_path: path.value })
}
</script>
<template>
  <form class="stack" @submit.prevent="connect">
    <div class="field-pair">
      <label>
        观察名称
        <input required v-model.trim="name" maxlength="150" placeholder="如：验证集拟合" />
      </label>
      <label>
        进程号 PID
        <input required type="number" v-model.number="pid" min="1" max="4194304" step="1" />
      </label>
    </div>
    <label>
      日志绝对路径（可选）
      <input maxlength="1024" v-model="path" placeholder="/srv/training/run.log" />
    </label>
    <small>
      选择当前 SSH 账号的进程和普通日志文件。接入后可查看状态与资源占用，日志正文只在当前页面显示。
    </small>
    <div class="tools-row">
      <button type="submit" class="btn primary" :disabled="busy">核对并接入</button>
      <button v-if="cancelable" type="button" class="btn" :disabled="busy" @click="emit('cancel')">
        取消
      </button>
    </div>
  </form>
</template>
