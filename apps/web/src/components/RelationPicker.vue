<script setup lang="ts">
import { ref, computed } from 'vue'
const props = defineProps<{ title: string; items: { id: number; name: string }[] }>()
const chosen = defineModel<number[]>({ required: true })
const search = ref('')
const matches = computed(() =>
  props.items.filter((item) => item.name.toLowerCase().includes(search.value.toLowerCase())),
)
</script>

<template>
  <details v-if="items.length" class="relation-picker">
    <summary>{{ title }} · {{ chosen.length }}</summary>
    <input v-if="items.length > 8" type="search" v-model="search" :placeholder="'搜索' + title" />
    <div>
      <label v-for="item in matches" :key="item.id">
        <input v-model="chosen" type="checkbox" :value="item.id" />
        {{ item.name }}
      </label>
      <small v-if="!matches.length">未找到匹配项</small>
    </div>
  </details>
</template>
