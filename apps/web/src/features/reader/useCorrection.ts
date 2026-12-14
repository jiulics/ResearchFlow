import { computed, reactive, ref, watch, type Ref } from 'vue'
import { errorText } from '../../api/http'
import { send } from '../shared'
import { correctionCache, draftKey, type Correction, type TranslationRow } from './correctionCache'

export function useCorrection(
  base: string,
  current: Ref<TranslationRow | undefined>,
  project: Ref<number | null>,
  reload: () => Promise<void>,
) {
  const cache = correctionCache()
  const text = ref('')
  const conflict = ref<Correction>()
  const message = ref('')
  const failure = ref('')
  const pendingSaves = reactive(new Set<string>())
  const saving = computed(() => !!current.value && pendingSaves.has(draftKey(current.value)))
  const unavailable = ref(false)
  const dirty = computed(() => !!current.value && text.value !== current.value.translated)
  const locked = computed(() => !!(conflict.value || current.value?.source_changed || saving.value))
  const canResume = computed(
    () =>
      !!conflict.value &&
      !current.value?.source_changed &&
      conflict.value.fingerprint === current.value?.fingerprint,
  )
  const draft = computed({ get: () => text.value, set: edit })

  function reset() {
    conflict.value = undefined
    message.value = ''
    failure.value = ''
    unavailable.value = false
    const row = current.value
    text.value = row?.translated ?? ''
    if (!row) return
    const key = draftKey(row)
    const stored = cache.read(key)
    if (!stored) return
    unavailable.value = cache.inMemory(key)
    if (stored.text === row.translated) {
      cache.write(key, null)
    } else if (row.source_changed || stored.revision !== row.revision) {
      conflict.value = stored
    } else {
      text.value = stored.text
      message.value = '已恢复本页草稿'
    }
  }
  watch(() => current.value?.revision, reset, { immediate: true })

  function edit(value: string) {
    const row = current.value
    if (!row || locked.value) return
    text.value = value
    const pending = dirty.value
      ? { text: value, fingerprint: row.fingerprint, revision: row.revision }
      : null
    unavailable.value = !cache.write(draftKey(row), pending)
    message.value = pending ? '草稿已暂存至当前标签页' : ''
    failure.value = ''
  }

  function discard() {
    const row = current.value
    if (!row || !confirm('丢弃本页草稿并显示已保存的译文？')) return
    cache.write(draftKey(row), null)
    reset()
  }

  function resume() {
    if (!canResume.value || !conflict.value) return
    const previous = conflict.value.text
    conflict.value = undefined
    edit(previous)
  }

  async function refresh() {
    try {
      await reload()
      failure.value = ''
    } catch (error) {
      failure.value = errorText(error)
    }
  }

  async function save() {
    const row = current.value
    if (!row || !dirty.value || locked.value || !text.value.trim()) return
    const key = draftKey(row)
    const translated = text.value
    pendingSaves.add(key)
    failure.value = ''
    try {
      await send(
        base + '/translations/' + row.page,
        {
          language: row.language,
          project_id: project.value,
          fingerprint: row.fingerprint,
          expected_revision: row.revision,
          translated,
        },
        'PUT',
      )
      cache.clearSubmitted(key, row.revision, translated)
      await reload()
      if (
        current.value &&
        draftKey(current.value) === key &&
        current.value.translated === translated
      )
        message.value = '已保存校订'
    } catch (error) {
      if (current.value?.revision === row.revision) failure.value = errorText(error)
    } finally {
      pendingSaves.delete(key)
    }
  }

  const controls = reactive({
    locked,
    dirty,
    canResume,
    conflict,
    message,
    failure,
    saving,
    unavailable,
    canSave: computed(() => dirty.value && !locked.value && !!text.value.trim()),
    discard,
    resume,
    refresh,
    save,
  })
  return { draft, controls }
}
