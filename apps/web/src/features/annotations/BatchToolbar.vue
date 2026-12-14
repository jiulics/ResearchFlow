<script setup lang="ts">
import { computed, ref } from 'vue'
import { Tag, X } from '@lucide/vue'
import { errorText } from '../../api/http'
import type { Tag as Label } from '../../types/library'
import { changeTags } from './records'

const props = defineProps<{ tags: Label[]; ids: number[]; loading: boolean }>()
const emit = defineEmits<{ changed: [] }>()
const selected = defineModel<Set<number>>({ required: true })
const tag = ref(0),
  busy = ref(false),
  failure = ref(''),
  message = ref('')
const count = computed(() => props.ids.filter((id) => selected.value.has(id)).length)
function toggle() {
  const clear = count.value === props.ids.length
  for (const id of props.ids) {
    if (clear) selected.value.delete(id)
    else selected.value.add(id)
  }
  failure.value = message.value = ''
}
async function apply(mode: 'add' | 'remove') {
  busy.value = true
  message.value = failure.value = ''
  const name = props.tags.find((item) => item.id === tag.value)?.name
  try {
    const { changed } = await changeTags([...selected.value], tag.value, mode)
    const verb = mode === 'add' ? '添加' : '移除'
    message.value = changed
      ? '已为 ' + changed + ' 条批注' + verb + '「' + name + '」'
      : '标签无需更改'
    selected.value.clear()
    emit('changed')
  } catch (e) {
    failure.value = errorText(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="annotation-batch rf-actions">
    <label>
      <input
        type="checkbox"
        :disabled="busy || loading || !ids.length"
        :checked="ids.length > 0 && count === ids.length"
        :indeterminate="count > 0 && count < ids.length"
        @change="toggle"
      />
      全选本页
    </label>
    <template v-if="selected.size">
      <strong>已选 {{ selected.size }} 条</strong>
      <template v-if="tags.length">
        <select aria-label="选择批注标签" v-model="tag" :disabled="busy">
          <option :value="0" disabled>选择标签</option>
          <option v-for="item in tags" :value="item.id" :key="item.id">{{ item.name }}</option>
        </select>
        <button class="btn primary" :disabled="!tag || busy || loading" @click="apply('add')">
          <Tag />
          添加标签
        </button>
        <button class="btn" :disabled="!tag || busy || loading" @click="apply('remove')">
          移除标签
        </button>
      </template>
      <small v-else>先新建标签即可批量整理</small>
      <button class="icon" :disabled="busy" aria-label="清空选择" @click="selected.clear()">
        <X />
      </button>
    </template>
    <small v-else-if="message" role="status">{{ message }}</small>
    <small v-if="failure" role="alert">{{ failure }}</small>
  </div>
</template>
