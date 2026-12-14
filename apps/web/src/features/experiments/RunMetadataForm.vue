<script setup lang="ts">
import type { RunFields } from './useRunDrafts'

defineProps<{ name: string; saving: boolean; feedback: string }>()
const draft = defineModel<RunFields>({ required: true })
defineEmits<{ save: [] }>()
</script>

<template>
  <form class="panel rf-stack" @submit.prevent="$emit('save')">
    <h2>{{ name }}</h2>
    <div class="rf-actions">
      <label>
        实验分组
        <input v-model="draft.group" />
      </label>
      <label>
        标签
        <input v-model="draft.tags" placeholder="逗号分隔" />
      </label>
      <label>
        代码版本
        <input v-model="draft.code_version" placeholder="Git 提交或快照编号" />
      </label>
      <label>
        运行环境
        <input v-model="draft.environment" />
      </label>
      <label>
        链路种子
        <input type="number" v-model.number="draft.link_seed" />
      </label>
      <label>
        交叉验证折次
        <input type="number" v-model.number="draft.fold" />
      </label>
      <label>
        重采样种子
        <input type="number" v-model.number="draft.resampling_seed" />
      </label>
    </div>
    <label>
      超参数 JSON
      <textarea v-model="draft.params" rows="3" />
    </label>
    <label>
      实验备注
      <textarea v-model="draft.notes" rows="3" />
    </label>
    <div class="rf-actions">
      <button class="btn primary" :disabled="saving">保存配置</button>
      <label>
        <input v-model="draft.archived" type="checkbox" />
        归档此实验
      </label>
      <span v-if="feedback" role="status">{{ feedback }}</span>
    </div>
  </form>
</template>

<style scoped>
label input[type='number'],
label input:not([type]) {
  display: block;
  width: 175px;
}
</style>
