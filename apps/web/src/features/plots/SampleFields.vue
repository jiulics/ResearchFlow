<script setup lang="ts">
import type { Conditions } from './models'

defineProps<{ sample: Conditions }>()
</script>

<template>
  <dt>数据集</dt>
  <dd>{{ sample.dataset || '—' }}</dd>
  <dt>评估设置</dt>
  <dd>{{ sample.evaluation || '—' }}</dd>
  <dt>训练种子</dt>
  <dd>{{ sample.seed ?? '—' }}</dd>
  <template v-if="sample.fold != null">
    <dt>交叉验证折次</dt>
    <dd>{{ sample.fold }}</dd>
  </template>
  <template v-if="sample.link_seed != null">
    <dt>链路种子</dt>
    <dd>{{ sample.link_seed }}</dd>
  </template>
  <template v-if="sample.resampling_seed != null">
    <dt>重采样种子</dt>
    <dd>{{ sample.resampling_seed }}</dd>
  </template>
</template>
