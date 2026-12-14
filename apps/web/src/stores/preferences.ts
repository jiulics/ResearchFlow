import { viewStorage } from '../api/workspaceMode'
import { json } from '../api/http'
import { send } from '../features/shared'
import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'

export type Theme = 'light' | 'dark' | 'system'

export const usePreferences = defineStore('preferences', () => {
  const saved = viewStorage.getItem('researchflow.theme')
  const theme = ref<Theme>(saved === 'dark' || saved === 'light' ? saved : 'system')
  const system = matchMedia('(prefers-color-scheme: dark)')
  const prefersDark = ref(system.matches)
  system.addEventListener('change', () => {
    prefersDark.value = system.matches
  })
  const dark = computed(
    () => theme.value === 'dark' || (theme.value === 'system' && prefersDark.value),
  )
  watch(
    dark,
    (enabled) => {
      document.documentElement.dataset.theme = enabled ? 'dark' : 'light'
    },
    { immediate: true },
  )
  watch(theme, (value) => viewStorage.setItem('researchflow.theme', value))
  const collapsed = ref(viewStorage.getItem('researchflow.sidebar') === 'mini')
  watch(collapsed, (value) => viewStorage.setItem('researchflow.sidebar', value ? 'mini' : 'full'))
  let initialized = false
  json<{ theme: Theme; collapsed: boolean }>('/planning/preferences')
    .then((config) => {
      theme.value = config.theme
      collapsed.value = config.collapsed
    })
    .catch(() => {})
    .finally(() => {
      initialized = true
    })
  watch([theme, collapsed], () => {
    if (initialized)
      send(
        '/planning/preferences',
        { theme: theme.value, collapsed: collapsed.value },
        'PUT',
      ).catch(() => {})
  })
  return { theme, dark, collapsed }
})
