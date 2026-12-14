<script setup lang="ts">
import { Palette, Monitor, Sun, Moon } from '@lucide/vue'
import { usePreferences } from '../stores/preferences'
import Backups from '../components/preferences/Backups.vue'
import Updates from '../components/preferences/Updates.vue'
import ModelSettings from '../features/ai/ModelSettings.vue'
const prefs = usePreferences()
const modes = [
  { value: 'system', name: '跟随系统', icon: Monitor },
  { value: 'light', name: '浅色', icon: Sun },
  { value: 'dark', name: '深色', icon: Moon },
] as const
</script>

<template>
  <div class="page-heading"><h1>设置</h1></div>
  <div class="settings-stack stack">
    <section class="panel settings-panel">
      <h2>
        <Palette />
        外观
      </h2>
      <div class="tools-row" role="group" aria-label="主题">
        <button
          v-for="mode in modes"
          :key="mode.value"
          class="btn"
          :class="{ primary: mode.value === prefs.theme }"
          :aria-pressed="prefs.theme === mode.value"
          @click="prefs.theme = mode.value"
        >
          <component :is="mode.icon" />
          {{ mode.name }}
        </button>
      </div>
    </section>
    <ModelSettings />
    <Backups />
    <Updates />
  </div>
</template>
