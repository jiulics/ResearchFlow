import { defineStore } from 'pinia'
import { shallowRef, ref } from 'vue'
import { libraryApi } from '../api/library'
import { api } from '../api/runs'
import { errorText } from '../api/http'
import type { Run } from '../types/experiment'
import type { Folder, Paper, Project, Tag } from '../types/library'

export const useCatalog = defineStore('catalog', () => {
  const papers = shallowRef<Paper[]>([])
  const trash = shallowRef<Paper[]>([])
  const projects = shallowRef<Project[]>([])
  const folders = shallowRef<Folder[]>([])
  const tags = shallowRef<Tag[]>([])
  const runs = shallowRef<Run[]>([])
  const loading = ref(false)
  const error = ref('')
  let revision = 0

  async function reload() {
    const ticket = ++revision
    loading.value = true
    error.value = ''
    try {
      const result = await Promise.all([
        libraryApi.papers(),
        libraryApi.papers(true),
        libraryApi.projects(),
        libraryApi.folders(),
        libraryApi.tags(),
        api.list(),
      ])
      if (ticket !== revision) return
      papers.value = result[0]
      trash.value = result[1]
      projects.value = result[2]
      folders.value = result[3]
      tags.value = result[4]
      runs.value = result[5]
    } catch (e) {
      if (ticket === revision) error.value = errorText(e)
    } finally {
      if (ticket === revision) loading.value = false
    }
  }

  return { papers, trash, projects, folders, tags, runs, error, loading, reload }
})
