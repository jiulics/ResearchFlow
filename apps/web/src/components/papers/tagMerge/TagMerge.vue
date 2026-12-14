<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { ArrowLeftRight, X } from '@lucide/vue'
import { errorText } from '../../../api/http'
import { useLibrary } from '../catalog'
import { mergeTags, previewTags, type Preview } from './preview'
import TagImpact from './TagImpact.vue'

const props = defineProps<{ selected?: number }>()
const emit = defineEmits<{ close: []; merged: [result: Preview] }>()
const db = useLibrary()
const modal = ref<HTMLDialogElement>()
const source = ref(db.tags.find((t) => t.id === props.selected)?.id)
const target = ref<number>()
const preview = ref<Preview>()
const loading = ref(false)
const busy = ref(false)
const error = ref('')
let request = 0

function swap() {
  const first = source.value
  source.value = target.value
  target.value = first
}

async function inspect() {
  const ticket = ++request
  preview.value = undefined
  error.value = ''
  loading.value = false
  if (!source.value || !target.value || source.value === target.value) return
  loading.value = true
  try {
    const result = await previewTags(source.value, target.value)
    if (ticket === request) preview.value = result
  } catch (e) {
    if (ticket === request) error.value = errorText(e)
  } finally {
    if (ticket === request) loading.value = false
  }
}

async function confirm() {
  const current = preview.value
  if (
    busy.value ||
    !current ||
    current.source.id !== source.value ||
    current.target.id !== target.value
  )
    return
  busy.value = true
  try {
    const result = await mergeTags(current)
    emit('merged', result)
    modal.value?.close()
  } catch (e) {
    preview.value = undefined
    error.value = errorText(e)
    await db.reload()
  } finally {
    busy.value = false
  }
}

onMounted(() => modal.value?.showModal())
watch([source, target], inspect)
</script>

<template>
  <dialog
    ref="modal"
    class="editor-dialog"
    aria-label="合并重复标签"
    @close="emit('close')"
    @cancel="busy && $event.preventDefault()"
  >
    <div class="modal-head">
      <h2>合并重复标签</h2>
      <button class="icon" aria-label="关闭" :disabled="busy" @click="modal?.close()"><X /></button>
    </div>
    <fieldset :disabled="busy">
      <div class="tag-selectors">
        <label>
          来源标签
          <select v-model="source">
            <option :value="undefined" disabled>选择来源</option>
            <option
              v-for="item in db.tags"
              :key="item.id"
              :value="item.id"
              :disabled="target === item.id"
            >
              {{ item.name }}
            </option>
          </select>
        </label>
        <button
          class="icon"
          title="交换来源和目标"
          aria-label="交换来源和目标"
          :disabled="!source || !target"
          @click="swap"
        >
          <ArrowLeftRight />
        </button>
        <label>
          目标标签
          <select v-model="target">
            <option :value="undefined" disabled>选择目标</option>
            <option
              v-for="item in db.tags"
              :key="item.id"
              :value="item.id"
              :disabled="source === item.id"
            >
              {{ item.name }}
            </option>
          </select>
        </label>
      </div>
      <TagImpact v-if="preview" :preview="preview" />
      <p v-else-if="loading" role="status" class="footnote">正在统计关联资料…</p>
      <template v-else-if="error">
        <p class="notice error" role="alert">{{ error }}</p>
        <button class="text-button" @click="inspect">重新预览</button>
      </template>
      <p v-else class="footnote">选择要归并的来源和希望保留的目标，先查看将受影响的资料。</p>
    </fieldset>
    <div class="modal-actions">
      <button class="btn" :disabled="busy" @click="modal?.close()">取消</button>
      <button class="btn primary" :disabled="!preview || busy" @click="confirm">
        {{ busy ? '正在合并…' : '确认合并' }}
      </button>
    </div>
  </dialog>
</template>

<style scoped>
dialog[open] {
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.modal-head,
.modal-actions {
  flex: none;
}
fieldset {
  min-height: 0;
  overflow: auto;
}
@media (max-height: 720px) {
  .modal-head {
    padding-block: 8px;
  }
  .modal-actions {
    padding-bottom: 12px;
  }
  fieldset {
    padding-block: 12px;
    gap: 10px;
  }
}
.tag-selectors {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
  align-items: end;
  gap: 6px;
}
select {
  width: 100%;
  margin-top: 6px;
  font-weight: 400;
}
</style>
