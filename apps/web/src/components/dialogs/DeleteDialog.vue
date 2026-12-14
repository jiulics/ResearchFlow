<script setup lang="ts">
import { ref } from 'vue'
import { Trash2, X } from '@lucide/vue'
import { errorText } from '../../api/http'
import type { Run } from '../../types/experiment'

const props = defineProps<{ remove: (run: Run) => Promise<void> }>()
const deletion = ref<HTMLDialogElement>()
const pending = ref<Run>()
const deleting = ref(false)
const deleteError = ref('')

function open(run: Run) {
  pending.value = run
  deleteError.value = ''
  deletion.value?.showModal()
}
async function confirmDelete() {
  if (!pending.value || deleting.value) return
  deleting.value = true
  try {
    await props.remove(pending.value)
    deletion.value?.close()
  } catch (e) {
    deleteError.value = errorText(e)
  } finally {
    deleting.value = false
  }
}

defineExpose({ open })
</script>

<template>
  <dialog
    ref="deletion"
    id="delete-dialog"
    aria-labelledby="delete-title"
    @cancel="deleting && $event.preventDefault()"
  >
    <div class="modal-head">
      <Trash2 />
      <h2 id="delete-title">删除实验</h2>
      <button
        class="icon"
        :disabled="deleting"
        aria-label="关闭删除确认"
        @click="deletion?.close()"
      >
        <X />
      </button>
    </div>
    <div class="modal-content">
      <p>确定删除「{{ pending?.name }} · #{{ pending?.id }}」的本地快照？原始 CSV 文件将保留。</p>
      <p v-if="deleteError" class="notice error" role="alert">{{ deleteError }}</p>
    </div>
    <div class="modal-actions">
      <button class="btn" :disabled="deleting" @click="deletion?.close()">取消</button>
      <button id="confirm-delete" class="btn danger" :disabled="deleting" @click="confirmDelete">
        确认删除
      </button>
    </div>
  </dialog>
</template>
