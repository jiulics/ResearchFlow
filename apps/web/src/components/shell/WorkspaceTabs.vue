<script setup lang="ts">
import { shallowRef, watch, ref, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import FindDialog from '../../features/planning/FindDialog.vue'
import ReminderCenter from '../../features/remote/reminders/ReminderCenter.vue'
import { Menu, Sun, Moon, X } from '@lucide/vue'
import { usePreferences } from '../../stores/preferences'

type Tab = { path: string; target: string; title: string }
const route = useRoute()
const router = useRouter()
const prefs = usePreferences()
const tabs = shallowRef<Tab[]>([])
const list = ref<HTMLElement>()
defineEmits<{ menu: [] }>()

function revealTab() {
  list.value?.querySelector('.current')?.scrollIntoView({ block: 'nearest', inline: 'nearest' })
}
// A reminder can narrow the strip even while the current page stays open.
let observer: ResizeObserver | undefined
onMounted(() => {
  observer = new ResizeObserver(revealTab)
  if (list.value) observer.observe(list.value)
})
onBeforeUnmount(() => observer?.disconnect())

watch(
  () => route.fullPath,
  async () => {
    if (!route.meta.title) return
    const title = route.meta.title + (route.params.id ? ' #' + route.params.id : '')
    const tab = { path: route.path, target: route.fullPath, title }
    const i = tabs.value.findIndex((t) => t.path === route.path)
    tabs.value = i < 0 ? [...tabs.value, tab] : tabs.value.map((t, j) => (j === i ? tab : t))
    await nextTick()
    revealTab()
  },
  { immediate: true },
)

function close(index: number) {
  const active = tabs.value[index].path === route.path
  tabs.value = tabs.value.filter((_, i) => i !== index)
  if (active) router.push(tabs.value[Math.max(0, index - 1)].target)
}
</script>

<template>
  <div class="tab-strip">
    <button class="icon menu-toggle" aria-label="打开导航" @click="$emit('menu')"><Menu /></button>
    <nav ref="list" aria-label="已打开的页面">
      <div
        v-for="(tab, index) in tabs"
        :key="tab.path"
        :class="{ current: route.path === tab.path }"
      >
        <RouterLink :to="tab.target">{{ tab.title }}</RouterLink>
        <button
          v-if="tabs.length > 1"
          :aria-label="'关闭 ' + tab.title"
          class="icon close-tab"
          @click="close(index)"
        >
          <X />
        </button>
      </div>
    </nav>
    <ReminderCenter />
    <FindDialog />
    <button
      class="icon"
      :title="prefs.dark ? '切换至浅色' : '切换至深色'"
      :aria-label="prefs.dark ? '切换至浅色' : '切换至深色'"
      @click="prefs.theme = prefs.dark ? 'light' : 'dark'"
    >
      <Sun v-if="prefs.dark" />
      <Moon v-else />
    </button>
  </div>
</template>
