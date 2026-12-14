<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ChevronLeft, ChevronRight } from '@lucide/vue'

const props = defineProps<{ epochs: number[] }>()
const epoch = defineModel<number>({ required: true })
const index = computed(() => props.epochs.indexOf(epoch.value))
const jumpError = ref('')

function slide(event: Event) {
  const input = event.target as HTMLInputElement
  epoch.value = props.epochs[input.valueAsNumber]
}

function jump(event: Event) {
  const input = event.target as HTMLInputElement
  if (props.epochs.includes(input.valueAsNumber)) {
    epoch.value = input.valueAsNumber
    jumpError.value = ''
  } else {
    jumpError.value = '这一轮没有记录，可用滑块选择已有轮次。'
    input.value = String(epoch.value)
  }
}
watch([epoch, () => props.epochs], () => {
  jumpError.value = ''
})
</script>

<template>
  <div class="epoch-controls">
    <label for="epoch">Epoch</label>
    <input
      id="epoch"
      type="number"
      :value="epoch"
      min="0"
      step="1"
      @change="jump"
      @keydown.enter.prevent="jump"
    />
    <button
      class="icon"
      aria-label="上一轮"
      :disabled="index === 0"
      @click="epoch = epochs[index - 1]"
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
      :aria-valuetext="'Epoch ' + epoch"
      aria-label="选择已记录轮次"
      @input="slide"
    />
    <button
      class="icon"
      aria-label="下一轮"
      :disabled="index === epochs.length - 1"
      @click="epoch = epochs[index + 1]"
    >
      <ChevronRight />
    </button>
  </div>
  <p v-if="jumpError" class="notice error" role="alert">{{ jumpError }}</p>
</template>
