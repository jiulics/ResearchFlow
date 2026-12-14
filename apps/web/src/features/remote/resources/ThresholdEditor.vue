<script setup lang="ts">
import { ref } from 'vue'
import EditorDialog from '../../../components/dialogs/EditorDialog.vue'
import { defaults, valid, type Limits } from './limits'

const props = defineProps<{ limits: Limits }>()
const emit = defineEmits<{ close: []; apply: [value: Limits] }>()
const usage = ref<number | string>(props.limits.usage ?? '')
const disk = ref<number | string>(props.limits.diskGiB ?? '')
const gpu = ref<number | string>(props.limits.gpuMiB ?? '')
function reset() {
  usage.value = defaults().usage ?? ''
  disk.value = gpu.value = ''
}
const value = (raw: number | string) => (raw === '' ? null : Number(raw))
async function save() {
  const settings = {
    usage: value(usage.value),
    diskGiB: value(disk.value),
    gpuMiB: value(gpu.value),
  }
  if (!valid(settings)) throw new Error('请检查使用率和可用空间的输入值。')
  emit('apply', settings)
}
</script>
<template>
  <EditorDialog title="资源提醒设置" :save="save" submit="保存设置" @close="emit('close')">
    <p>按当前服务器单独保存。留空可以关闭对应提醒，编辑设置不会连接服务器。</p>
    <label>
      使用率达到（%）
      <input type="number" min="1" max="100" step="1" placeholder="不提醒" v-model.number="usage" />
    </label>
    <small>检查 CPU、内存、主目录磁盘和每张 GPU 的利用率。</small>
    <label>
      磁盘可用空间低于（GiB）
      <input type="number" min="0.01" step="0.01" placeholder="不提醒" v-model.number="disk" />
    </label>
    <label>
      单卡可用显存低于（MiB）
      <input type="number" min="1" step="1" placeholder="不提醒" v-model.number="gpu" />
    </label>
    <small>逐卡检查，例如训练需要 8 GiB 显存，可填写 8192 MiB。</small>
    <template #actions>
      <button type="button" class="text-button" @click="reset">恢复默认</button>
    </template>
  </EditorDialog>
</template>
<style scoped>
p,
small {
  color: var(--muted);
  font-size: 13px;
  line-height: 1.65;
}
</style>
