<script setup lang="ts">
import { Plus, RefreshCw, Unplug } from '@lucide/vue'
import { useRemote } from './useRemote'
import { endpoint } from './types'
import ServerForm from './ServerForm.vue'
import MetricsPanel from './MetricsPanel.vue'
import WatchPanel from './external/WatchPanel.vue'
import JobList from './JobList.vue'
import TrainingForm from './TrainingForm.vue'
import './remote.css'
const {
  servers,
  selected,
  active,
  creating,
  data,
  source,
  history,
  jobs,
  focusedJob,
  log,
  busy,
  automatic,
  error,
  choose,
  save,
  forget,
  submit,
  act,
  sample,
} = useRemote()
function addServer() {
  automatic.value = false
  creating.value = true
}
</script>
<template>
  <div class="remote-workspace" :aria-busy="busy">
    <header class="page-heading">
      <div>
        <h1>服务器</h1>
        <p>查看 Linux 主机资源，跟踪已有进程，管理本工作台提交的训练。</p>
      </div>
      <button
        v-if="!creating && servers.length"
        class="btn primary"
        :disabled="busy"
        @click="addServer"
      >
        <Plus />
        添加服务器
      </button>
    </header>
    <div class="stack">
      <p v-if="error" class="notice error" role="alert">{{ error }}</p>
      <ServerForm
        v-if="creating || !servers.length"
        :busy="busy"
        :cancelable="!!servers.length"
        @cancel="creating = false"
        @save="save"
      />
      <template v-else-if="active">
        <section class="panel section-head">
          <div class="tools-row host-selector">
            <select
              :value="selected"
              aria-label="当前服务器"
              :disabled="busy"
              @change="choose(Number(($event.target as HTMLSelectElement).value))"
            >
              <option v-for="server in servers" :key="server.id" :value="server.id">
                {{ server.name }}
              </option>
            </select>
            <code>{{ endpoint(active) }}</code>
            <button
              class="icon"
              :disabled="busy"
              aria-label="移除本地配置"
              title="移除本地配置"
              @click="forget"
            >
              <Unplug />
            </button>
          </div>
          <div class="tools-row">
            <label class="auto">
              <input type="checkbox" v-model="automatic" />
              每 30 秒采样
            </label>
            <button class="btn primary" :disabled="busy" @click="sample">
              <RefreshCw />
              读取指标
            </button>
          </div>
        </section>
        <MetricsPanel
          :key="'metrics-' + active.id"
          :server-id="active.id"
          :source="source"
          :data="data"
          :history="history"
        />
        <WatchPanel :key="'observe-' + active.id + $route.fullPath" :server-id="active.id" />
        <TrainingForm
          :jobs="jobs"
          :profile="active"
          :key="active.id"
          :busy="busy"
          @submit="submit"
        />
        <JobList
          :key="'jobs-' + active.id + $route.fullPath"
          :server-id="active.id"
          :server-name="active.name"
          :focused-job="focusedJob"
          :jobs="jobs"
          :busy="busy"
          :log="log"
          @act="act"
          @updated="(job) => (jobs = jobs.map((row) => (row.id === job.id ? job : row)))"
        />
      </template>
      <p class="footnote" v-if="busy" role="status">正在处理请求…</p>
    </div>
  </div>
</template>
