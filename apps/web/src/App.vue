<script setup lang="ts">
import { ref } from 'vue'
import { HardDrive, Plus, RefreshCw } from '@lucide/vue'
import { useWorkspace } from './composables/useWorkspace'
import WelcomePanel from './components/WelcomePanel.vue'
import RunLibrary from './components/RunLibrary.vue'
import ComparisonPanel from './components/comparison/ComparisonPanel.vue'
import DeleteDialog from './components/dialogs/DeleteDialog.vue'
import ImportDialog from './components/dialogs/ImportDialog.vue'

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

const importer = ref<InstanceType<typeof ImportDialog>>()
const deletion = ref<InstanceType<typeof DeleteDialog>>()
</script>

<template>
  <header>
    <div class="wrap app-bar">
      <div class="brand">
        <img src="./assets/mark.svg" width="34" height="34" alt="" />
        ResearchFlow
        <span>研流</span>
      </div>
      <div class="storage">
        <HardDrive />
        本地工作台
      </div>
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
  </header>
  <main class="wrap">
    <p v-if="error" class="notice error" role="alert">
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
  </main>
  <ImportDialog ref="importer" @imported="imported" />
  <DeleteDialog ref="deletion" :remove="remove" />
</template>
