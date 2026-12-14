<script setup lang="ts">
import { ref, defineAsyncComponent } from 'vue'
import { Activity, Plus, RefreshCw } from '@lucide/vue'
import { useWorkspace } from '../composables/useWorkspace'
import WelcomePanel from '../components/WelcomePanel.vue'
import RunLibrary from '../components/RunLibrary.vue'
import ComparisonPanel from '../components/comparison/ComparisonPanel.vue'
import DeleteDialog from '../components/dialogs/DeleteDialog.vue'
import ImportDialog from '../components/dialogs/ImportDialog.vue'

const {
  active,
  runs,
  ids,
  ready,
  busy,
  error,
  metric,
  epoch,
  common,
  epochs,
  toggle,
  imported,
  loadSamples,
  remove,
  download,
  reload,
} = useWorkspace()

const LiveTraining = defineAsyncComponent(
  () => import('../features/experiments/live/LiveTraining.vue'),
)
const tracking = ref(false)
const importer = ref<InstanceType<typeof ImportDialog>>()
const deletion = ref<InstanceType<typeof DeleteDialog>>()
</script>

<template>
  <div class="page-heading">
    <h1>实验中心</h1>
    <div class="page-actions">
      <button class="btn" id="open-live" :disabled="busy || !ready" @click="tracking = true">
        <Activity />
        实时曲线
      </button>
      <RouterLink
        v-if="ready && runs.length && !busy && !error"
        class="btn"
        :to="ids.length === 1 ? { name: 'archive', query: { run: ids[0] } } : '/archive'"
      >
        实验档案
      </RouterLink>
      <button
        class="icon"
        title="刷新实验列表"
        aria-label="刷新实验列表"
        :disabled="busy"
        @click="reload"
      >
        <RefreshCw />
      </button>
      <button
        id="open-import"
        class="btn primary"
        :disabled="busy || !ready"
        @click="importer?.open()"
      >
        <Plus />
        导入实验
      </button>
    </div>
  </div>
  <section>
    <p v-if="error" class="notice error page-message" role="alert">
      {{ error }}
      <button class="text-button" :disabled="busy" @click="reload">重试</button>
    </p>
    <p v-if="!ready && busy" role="status" class="loading">正在读取本地实验…</p>
    <WelcomePanel
      v-else-if="ready && !runs.length"
      :busy="busy"
      @request-import="importer?.open()"
      @load-samples="loadSamples"
    />
    <div v-else-if="ready" class="layout">
      <RunLibrary
        :runs="runs"
        :ids="ids"
        :busy="busy"
        @toggle="toggle"
        @request-delete="deletion?.open($event)"
        @load-samples="loadSamples"
      />
      <ComparisonPanel
        v-model:metric="metric"
        v-model:epoch="epoch"
        :active="active"
        :common="common"
        :epochs="epochs"
        :busy="busy"
        @download="download"
      />
    </div>
  </section>
  <LiveTraining v-if="tracking" @close="tracking = false" @imported="imported" />
  <ImportDialog ref="importer" @imported="imported" />
  <DeleteDialog ref="deletion" :remove="remove" />
</template>
