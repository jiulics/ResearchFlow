<script setup lang="ts">
import { computed } from 'vue'
import { describe, type Target } from './targets'
import type { Pair } from './pairing'
import type { Decision } from './commit'
import TargetSearch from './TargetSearch.vue'

const props = defineProps<{ pair: Pair; entries: Target[]; choice: Decision }>()
const emit = defineEmits<{ choose: [choice: Decision] }>()
const pdf = computed(() => props.pair.pdf)
const chosen = computed(() => (typeof props.choice === 'string' ? undefined : props.choice))
const code = computed(() => (typeof props.choice === 'string' ? props.choice : props.choice.key))
const hit = computed(() => props.pair.hits.find(({ target }) => target.key === code.value))
const display = computed(() =>
  [pdf.value.title, ...pdf.value.dois, ...pdf.value.arxiv_ids].join(' · '),
)

function select(event: Event) {
  const key = (event.target as HTMLSelectElement).value
  if (key === 'skip' || key === 'new') emit('choose', key)
  else emit('choose', props.pair.hits.find(({ target }) => target.key === key)?.target ?? '')
}
</script>

<template>
  <article :class="{ unresolved: !choice }">
    <strong>{{ pdf.file.webkitRelativePath || pdf.file.name }}</strong>
    <small v-if="pair.copies.length > 1">
      内容相同的 {{ pair.copies.length }} 个文件只存一份，保留各自目录。
    </small>
    <small>{{ display }}</small>
    <label>
      <span>
        {{ chosen ? (hit?.reason ?? '手动指定') : choice === 'skip' ? '本次跳过' : pair.message }}
      </span>
      <select
        :value="code"
        :aria-label="'选择所属题录 · ' + (pdf.file.webkitRelativePath || pdf.file.name)"
        @change="select"
        required
      >
        <option value="" disabled>请选择处理方式</option>
        <option v-if="chosen && !hit" :value="chosen.key">{{ describe(chosen) }}</option>
        <option
          v-for="{ target, reason } in pair.hits"
          :key="target.key"
          :value="target.key"
          :disabled="target.record.trashed"
        >
          {{ pair.hits.length > 1 ? reason + ' · ' + describe(target) : target.record.title
          }}{{ target.record.trashed ? '（回收站）' : '' }}
        </option>
        <option v-if="!pdf.owner_id" value="new">单独新建文献</option>
        <option value="skip">本次跳过 PDF</option>
      </select>
    </label>
    <small v-if="chosen" class="destination">{{ describe(chosen) }}</small>
    <TargetSearch v-if="!pdf.owner_id" :entries="entries" @choose="emit('choose', $event)" />
  </article>
</template>

<style scoped>
article {
  display: grid;
  gap: 5px;
  padding: 11px 12px;
  min-width: 0;
  border: 1px solid var(--edge);
  border-radius: 9px;
  line-height: 1.4;
  font-size: 14px;
}
.unresolved {
  border-color: #cd8c22;
  background: #fffbf2;
}
.unresolved span {
  color: #8a4806;
}
article small {
  color: var(--body);
  font-size: 12px;
}
article span,
.destination {
  color: #215443;
  font-size: 13px;
}
article select {
  max-width: 100%;
  min-width: 0;
  text-overflow: ellipsis;
}
</style>
