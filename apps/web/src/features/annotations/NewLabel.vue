<script setup lang="ts">
import { nextTick, ref } from 'vue'
import { Plus, X } from '@lucide/vue'
import { libraryApi } from '../../api/library'
import { errorText } from '../../api/http'
import type { Tag } from '../../types/library'

const emit = defineEmits<{ created: [tag: Tag] }>()
const show = ref(false),
  name = ref(''),
  color = ref('#2855eb')
const failure = ref(''),
  busy = ref(false)
const input = ref<HTMLInputElement>()

function open() {
  show.value = true
  nextTick(() => input.value?.focus())
}
async function create() {
  busy.value = true
  failure.value = ''
  try {
    const tag = await libraryApi.tag({ name: name.value, color: color.value })
    emit('created', tag)
    name.value = ''
    show.value = false
  } catch (e) {
    failure.value = errorText(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <button v-if="!show" class="text-button" @click="open">
    <Plus />
    新建标签
  </button>
  <form v-else class="new-label" @submit.prevent="create">
    <input
      ref="input"
      aria-label="标签名称"
      v-model.trim="name"
      placeholder="如 方法待核"
      maxlength="500"
      required
    />
    <input aria-label="标签颜色" type="color" v-model="color" />
    <button class="btn" :disabled="busy || !name">创建</button>
    <button type="button" class="icon" aria-label="取消新建标签" @click="show = false">
      <X />
    </button>
    <small v-if="failure" role="alert">{{ failure }}</small>
  </form>
</template>

<style scoped>
.new-label {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  align-items: center;
}
.new-label input:first-child {
  flex: 1 1 90px;
}
.new-label input[type='color'] {
  width: 32px;
  height: 32px;
  padding: 3px;
  cursor: pointer;
}
.new-label button {
  min-height: 32px;
  padding-inline: 8px;
}
.new-label small {
  width: 100%;
}
svg {
  width: 16px;
  height: 16px;
}
</style>
