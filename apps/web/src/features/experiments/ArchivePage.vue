<script setup lang="ts">
import { ref, onMounted } from 'vue'
import type { Run } from '../../types/experiment'
import { errorText } from '../../api/http'
import { api } from '../../api/runs'
import RunRecord from './RunRecord.vue'
const runs = ref<Run[]>(),
  error = ref('')
onMounted(async () => {
  try {
    runs.value = await api.list()
  } catch (e) {
    error.value = errorText(e)
  }
})
</script>
<template>
  <RunRecord v-if="runs" :runs="runs" />
  <p v-if="error" class="notice error">{{ error }}</p>
</template>
