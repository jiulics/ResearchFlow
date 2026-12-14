<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ChevronLeft, ChevronRight } from '@lucide/vue'
import { priorIndex } from './elapsed'

const props = defineProps<{ epochs: number[]; timed?: boolean }>()
const position = defineModel<number>({ required: true })
const index = computed(() => priorIndex(props.epochs, position.value))
const previous = computed(() => index.value - Number(props.epochs[index.value] === position.value))
const id = computed(() => (props.timed ? 'budget-seconds' : 'epoch'))
const jumpError = ref('')

function slide(event: Event) {
  const input = event.target as HTMLInputElement
  position.value = props.epochs[input.valueAsNumber]
}

function jump(event: Event) {
  const input = event.target as HTMLInputElement
  const target = input.valueAsNumber
  const valid = props.timed
    ? target >= props.epochs[0] && target <= props.epochs.at(-1)!
    : props.epochs.includes(target)
  if (valid) {
    position.value = target
    jumpError.value = ''
  } else {
    jumpError.value = props.timed
      ? '请输入共同记录范围内的秒数。'
      : '这一轮没有记录，可用滑块选择已有轮次。'
    input.value = String(position.value)
  }
}
watch([position, () => props.epochs], () => {
  jumpError.value = ''
})
</script>

<template>
  <div class="epoch-controls">
    <label :for="id">{{ timed ? '预算（秒）' : 'Epoch' }}</label>
    <input
      :id="id"
      type="number"
      :value="position"
      :min="timed ? epochs[0] : 0"
      :max="timed ? epochs.at(-1) : undefined"
      :step="timed ? 'any' : 1"
      @change="jump"
      @keydown.enter.prevent="jump"
    />
    <button
      class="icon"
      :aria-label="timed ? '上一个耗时点' : '上一轮'"
      :disabled="previous < 0"
      @click="position = epochs[previous]"
    >
      <ChevronLeft />
    </button>
    <input
      class="slider"
      type="range"
      :value="index"
      min="0"
      :max="epochs.length - 1"
      :disabled="epochs.length === 1"
      :aria-valuetext="timed ? position + ' 秒' : 'Epoch ' + position"
      :aria-label="timed ? '选择耗时预算' : '选择已记录轮次'"
      @input="slide"
    />
    <button
      class="icon"
      :aria-label="timed ? '下一个耗时点' : '下一轮'"
      :disabled="index >= epochs.length - 1"
      @click="position = epochs[index + 1]"
    >
      <ChevronRight />
    </button>
  </div>
  <p v-if="jumpError" class="notice error" role="alert">{{ jumpError }}</p>
</template>

<style scoped>
#budget-seconds {
  width: clamp(74px, 14vw, 116px);
}
label {
  white-space: nowrap;
}
.slider {
  min-width: 0;
}
</style>
