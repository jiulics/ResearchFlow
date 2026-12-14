<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { X } from '@lucide/vue'
import { errorText } from '../../api/http'

const props = defineProps<{
  title: string
  save: () => Promise<unknown>
  submit?: string
  locked?: boolean
}>()
const emit = defineEmits<{ close: []; saved: [] }>()
const modal = ref<HTMLDialogElement>()
const busy = ref(false)
const error = ref('')
async function confirm() {
  if (busy.value || props.locked) return
  error.value = ''
  busy.value = true
  try {
    await props.save()
    emit('saved')
    modal.value?.close()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
onMounted(() => modal.value?.showModal())
</script>

<template>
  <dialog
    class="editor-dialog"
    ref="modal"
    :aria-label="title"
    @close="emit('close')"
    @cancel="(locked || busy) && $event.preventDefault()"
  >
    <div class="modal-head">
      <h2>{{ title }}</h2>
      <button class="icon" aria-label="关闭" :disabled="locked || busy" @click="modal?.close()">
        <X />
      </button>
    </div>
    <form @submit.prevent="confirm">
      <fieldset :disabled="busy">
        <slot />
        <p v-if="error" role="alert" class="notice error">{{ error }}</p>
      </fieldset>
      <div class="modal-actions">
        <slot name="actions" />
        <button type="button" class="btn" :disabled="locked || busy" @click="modal?.close()">
          取消
        </button>
        <button type="submit" class="btn primary" :disabled="locked || busy">
          {{ busy ? '处理中…' : submit || '保存' }}
        </button>
      </div>
    </form>
  </dialog>
</template>
