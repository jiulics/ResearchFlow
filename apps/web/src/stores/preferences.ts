import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'

export type Theme = 'light' | 'dark' | 'system'

export const usePreferences = defineStore('preferences', () => {
  const saved = localStorage.getItem('researchflow.theme')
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
  watch(theme, (value) => localStorage.setItem('researchflow.theme', value))
  const collapsed = ref(localStorage.getItem('researchflow.sidebar') === 'mini')
  watch(collapsed, (value) => localStorage.setItem('researchflow.sidebar', value ? 'mini' : 'full'))
  return { theme, dark, collapsed }
})
