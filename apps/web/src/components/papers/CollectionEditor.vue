<script setup lang="ts">
import { ref, computed } from 'vue'
import { libraryApi } from '../../api/library'
import { errorText } from '../../api/http'
import { useCatalog } from '../../stores/catalog'
import { folderTree, descendants } from '../../utils/folders'
import type { CollectionKind } from '../../types/library'
import EditorDialog from '../dialogs/EditorDialog.vue'

const props = defineProps<{ kind: CollectionKind; id?: number }>()
const emit = defineEmits<{ close: []; removed: [] }>()
const db = useCatalog()
const folder = db.folders.find((f) => f.id === props.id)
const tag = db.tags.find((t) => t.id === props.id)
const isTag = props.kind === 'tags'
const label = isTag ? '标签' : '文件夹'
const name = ref((isTag ? tag?.name : folder?.name) ?? '')
const color = ref(tag?.color || '#2855eb')
const parent = ref(folder?.parent_id ?? null)
const failure = ref('')
const parents = computed(() => {
  const blocked = props.id ? descendants(db.folders, props.id) : new Set<number>()
  return folderTree(db.folders).filter((item) => !blocked.has(item.id))
})
async function submit() {
  if (isTag) await libraryApi.tag({ name: name.value, color: color.value }, props.id)
  else await libraryApi.folder({ name: name.value, parent_id: parent.value }, props.id)
  await db.reload()
}
async function remove() {
  if (!props.id || !window.confirm('删除' + label + '「' + name.value + '」？文献将保留。')) return
  try {
    await libraryApi.remove(props.kind, props.id)
    await db.reload()
    emit('removed')
    emit('close')
  } catch (e) {
    failure.value = errorText(e)
  }
}
</script>

<template>
  <EditorDialog :title="(id ? '编辑' : '新建') + label" :save="submit" @close="emit('close')">
    <label>
      {{ label }}名称
      <input name="category-name" v-model.trim="name" required maxlength="500" />
    </label>
    <label v-if="isTag">
      颜色
      <input type="color" v-model="color" />
    </label>
    <label v-else>
      上级文件夹
      <select v-model="parent">
        <option :value="null">根目录</option>
        <option v-for="f in parents" :key="f.id" :value="f.id">{{ f.name }}</option>
      </select>
    </label>
    <p v-if="failure" role="alert" class="notice error">{{ failure }}</p>
    <template #actions>
      <button v-if="id" class="btn danger" type="button" @click="remove">删除</button>
    </template>
  </EditorDialog>
</template>
