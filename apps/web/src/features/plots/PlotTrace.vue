<script setup lang="ts">
import { computed, ref, shallowRef } from 'vue'
import { LocateFixed, X, ChevronLeft, ChevronRight } from '@lucide/vue'
import SourceDialog from '../../components/dialogs/SourceDialog.vue'
import { errorText } from '../../api/http'
import { send } from '../shared'
import type { Run } from '../../types/experiment'
import { number, type Plot, type Observation, type Member } from './models'

const props = defineProps<{ plot: Plot; runs: Run[] }>()
const dialog = ref<HTMLDialogElement>()
const detail = ref<InstanceType<typeof SourceDialog>>()
const members = ref<Member[]>([])
const id = ref<number>()
const target = ref<number | null>()
const index = ref(0)
const rows = shallowRef<Observation[]>([])
const current = computed(() => rows.value[index.value])
const selected = computed(() => props.runs.find((r) => r.id === id.value))
const failure = ref('')
const missingStep = ref<number | null>(null)
let active = 0

function jump(epoch: number | null) {
  if (epoch == null) index.value = rows.value.length - 1
  else {
    let nearest = 0
    rows.value.forEach((row, i, list) => {
      if (Math.abs(row.epoch - epoch) < Math.abs(list[nearest].epoch - epoch)) nearest = i
    })
    index.value = nearest
  }
  missingStep.value = typeof epoch === 'number' && epoch !== current.value?.epoch ? epoch : null
  target.value = current.value?.epoch
}
function move(offset: number) {
  missingStep.value = null
  index.value += offset
  target.value = current.value?.epoch
}
async function load() {
  const request = ++active
  rows.value = []
  failure.value = ''
  try {
    const items = await send<Observation[]>('/plots/trace?run_id=' + id.value, props.plot)
    if (active !== request) return
    rows.value = items
    jump(members.value.find((m) => m.id === id.value)?.step ?? null)
  } catch (e) {
    if (active === request) failure.value = errorText(e)
  }
}
function open(options: Member[]) {
  members.value = options
  id.value = options[0].id
  dialog.value?.showModal()
  load()
}
function source() {
  if (selected.value && current.value)
    detail.value?.open(selected.value, current.value.epoch, props.plot.metric)
}
defineExpose({ open })
</script>

<template>
  <dialog ref="dialog" aria-label="图表来源">
    <div class="modal-head">
      <LocateFixed />
      <h2>图表来源</h2>
      <button class="icon" aria-label="关闭图表来源" @click="dialog?.close()"><X /></button>
    </div>
    <div class="modal-content">
      <select v-model="id" @change="load" aria-label="来源实验">
        <option v-for="item in members" :key="item.id" :value="item.id">
          #{{ item.id }} · {{ runs.find((r) => r.id === item.id)?.name }}
        </option>
      </select>
      <p v-if="failure" class="notice error" role="alert">{{ failure }}</p>
      <template v-else-if="current">
        <p>{{ plot.metric }} · {{ selected?.filename }}</p>
        <div class="tools-row">
          <button class="icon" :disabled="!index" aria-label="上一条" @click="move(-1)">
            <ChevronLeft />
          </button>
          <label>
            Epoch / Step
            <input
              type="number"
              id="plot-step"
              v-model.number="target"
              @change="jump(target ?? null)"
              @keydown.enter.prevent="jump(target ?? null)"
              min="0"
            />
          </label>
          <button
            class="icon"
            :disabled="index >= rows.length - 1"
            aria-label="下一条"
            @click="move(1)"
          >
            <ChevronRight />
          </button>
        </div>
        <input
          type="range"
          v-model.number="index"
          min="0"
          :max="rows.length - 1"
          aria-label="来源记录"
          :aria-valuetext="'轮次 ' + current.epoch"
          @input="move(0)"
        />
        <dl class="record">
          <dt>轮次</dt>
          <dd>{{ current.epoch }}（第 {{ index + 1 }} / {{ rows.length }} 条）</dd>
          <dt>原始值</dt>
          <dd id="plot-raw">{{ current.raw ?? '缺失' }}</dd>
          <dt>处理值</dt>
          <dd id="plot-processed">{{ number(current.processed) }}</dd>
          <dt>归一化</dt>
          <dd>{{ plot.normalize ? '按实验 Min–Max' : '关闭' }}</dd>
          <dt>平滑</dt>
          <dd>{{ plot.smoothing > 1 ? '向前滑动平均，窗口 ' + plot.smoothing : '关闭' }}</dd>
        </dl>
        <p v-if="missingStep != null" class="notice warning">
          本实验未记录第 {{ missingStep }} 轮，已定位到最接近的第 {{ current.epoch }} 轮。
        </p>
        <p v-else class="footnote">输入轮次可定位最近记录，处理值用于后续统计。</p>
        <button class="btn primary" id="plot-source" @click="source">查看原始记录</button>
      </template>
      <p v-else>正在读取来源…</p>
    </div>
  </dialog>
  <SourceDialog ref="detail" />
</template>
