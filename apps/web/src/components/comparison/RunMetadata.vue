<script setup lang="ts">
import { FileText } from '@lucide/vue'
import type { Run } from '../../types/experiment'

defineProps<{ active: Run[] }>()
</script>

<template>
  <section class="panel metadata">
    <h2>
      <FileText />
      实验信息
    </h2>
    <div class="meta-grid">
      <dl v-for="run in active" :key="run.id">
        <dt>实验</dt>
        <dd>
          <strong>{{ run.name }} · #{{ run.id }}</strong>
        </dd>
        <dt>数据集</dt>
        <dd>{{ run.dataset ?? '未填写' }}</dd>
        <dt>训练种子</dt>
        <dd>{{ run.seed ?? '未填写' }}</dd>
        <dt>评估设置</dt>
        <dd>{{ run.evaluation ?? '未填写' }}</dd>
        <dt>原始文件</dt>
        <dd>{{ run.filename }}</dd>
      </dl>
    </div>
  </section>
</template>
