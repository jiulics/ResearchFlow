<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { usePreferences } from './stores/preferences'
import NavigationRail from './components/shell/NavigationRail.vue'
import WorkspaceTabs from './components/shell/WorkspaceTabs.vue'
import { isExample } from './api/workspaceMode'
import ExampleBar from './features/example/ExampleBar.vue'
const prefs = usePreferences()
const route = useRoute()
const menu = ref(false)
watch(
  () => route.fullPath,
  () => {
    menu.value = false
  },
)
</script>
<template>
  <div
    class="app-shell"
    :class="{ mini: prefs.collapsed, expanded: menu }"
    @keydown.esc="menu = false"
  >
    <button v-if="menu" class="nav-overlay" aria-label="收起导航" @click="menu = false"></button>
    <NavigationRail @navigate="menu = false" />
    <div class="page-area" :class="{ 'in-example': isExample }">
      <ExampleBar v-if="isExample" />
      <WorkspaceTabs @menu="menu = !menu" />
      <main class="content-area" :class="{ bleed: route.meta.fullBleed }">
        <RouterView v-slot="{ Component }">
          <component
            :is="Component"
            :key="route.path + (route.name === 'reader' ? String(route.query.version || '') : '')"
          />
        </RouterView>
      </main>
    </div>
  </div>
</template>
