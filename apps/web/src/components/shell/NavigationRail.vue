<script setup lang="ts">
import { HardDrive, PanelLeftClose, PanelLeftOpen, Layers } from '@lucide/vue'
import { navigation } from '../../router'
import { usePreferences } from '../../stores/preferences'
const prefs = usePreferences()
const emit = defineEmits<{ navigate: [] }>()
</script>

<template>
  <aside class="nav-rail">
    <RouterLink to="/overview" class="wordmark" title="研流 ResearchFlow" @click="emit('navigate')">
      <img src="../../assets/mark.svg" width="32" height="32" alt="研流" />
      <span>ResearchFlow</span>
    </RouterLink>
    <nav aria-label="应用导航">
      <RouterLink
        v-for="item in navigation"
        :key="item.path"
        :to="item.path"
        :title="item.meta?.title"
        :aria-label="item.meta?.title"
        @click="emit('navigate')"
      >
        <component :is="item.meta?.icon || Layers" />
        <span>{{ item.meta?.title }}</span>
      </RouterLink>
    </nav>
    <div class="rail-footer">
      <HardDrive />
      <span>本地空间</span>
      <button
        class="icon"
        :aria-label="prefs.collapsed ? '展开侧栏' : '收起侧栏'"
        @click="prefs.collapsed = !prefs.collapsed"
      >
        <PanelLeftOpen v-if="prefs.collapsed" />
        <PanelLeftClose v-else />
      </button>
    </div>
  </aside>
</template>
