<script setup lang="ts">
import { ref } from 'vue'
import { usePage, useSearch } from './requests'
import { caption } from './links'
import Pager from './Pager.vue'
import type { Summary } from './models'
const props = defineProps<{ title: string; kind: 'papers' | 'runs' }>()
const selected = defineModel<number[]>({ required: true })
const open = ref(false)
const { input, query } = useSearch()
const { page, data, busy, failure } = usePage<Summary>(() =>
  open.value
    ? '/projects/resources/' + props.kind + '?scope=all&q=' + encodeURIComponent(query.value)
    : '',
)
</script>
<template>
  <details class="relation-picker" @toggle="open = ($event.target as HTMLDetailsElement).open">
    <summary>{{ title }} · {{ selected.length }}</summary>
    <input
      type="search"
      maxlength="500"
      v-model="input"
      :aria-label="'搜索' + title"
      :placeholder="'搜索' + title"
    />
    <small v-if="failure" role="alert">{{ failure }}</small>
    <div v-if="data" :inert="busy">
      <label v-for="item in data.items" :key="item.id">
        <input type="checkbox" v-model="selected" :value="item.id" :aria-label="item.name" />
        <span>
          {{ item.name }}
          <small>{{ caption(kind, item) }}</small>
        </span>
      </label>
      <small v-if="!data.total">没有匹配项</small>
    </div>
    <Pager v-if="data" :title="title" v-model="page" :data="data" :busy="busy" />
  </details>
</template>
<style scoped>
.relation-picker span {
  overflow-wrap: anywhere;
}
.relation-picker label {
  align-items: baseline;
}
</style>
