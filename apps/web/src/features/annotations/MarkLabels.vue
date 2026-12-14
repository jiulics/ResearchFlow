<script setup lang="ts">
import { ref } from 'vue'
import { Check, Tags } from '@lucide/vue'
import type { Tag } from '../../types/library'
import type { Mark } from '../reader/pdf'
import { errorText } from '../../api/http'
import { changeTags, originOf } from './records'
import NewLabel from './NewLabel.vue'
import LabelChips from './LabelChips.vue'

const props = defineProps<{ mark: Mark; tags: Tag[] }>()
const emit = defineEmits<{ refresh: []; created: [tag: Tag] }>()
const expanded = ref(false)
const busy = ref(false),
  failure = ref('')

async function toggle(tag: Tag) {
  busy.value = true
  failure.value = ''
  try {
    await changeTags(
      [props.mark.id],
      tag.id,
      props.mark.tag_ids?.includes(tag.id) ? 'remove' : 'add',
    )
    emit('refresh')
  } catch (e) {
    failure.value = errorText(e)
  } finally {
    busy.value = false
  }
}

function created(tag: Tag) {
  emit('created', tag)
  toggle(tag)
}
</script>
<template>
  <div class="mark-labels" @click.stop>
    <RouterLink v-if="mark.origin" :to="originOf(mark)">
      原始出处 · PDF #{{ mark.origin.version_id }} 第 {{ mark.origin.page }} 页
    </RouterLink>
    <details @toggle="expanded = ($event.target as HTMLDetailsElement).open">
      <summary aria-label="管理批注标签">
        <Tags />
        标签
        <LabelChips :tags="tags" :ids="mark.tag_ids" />
      </summary>
      <div class="choices" v-if="expanded">
        <button
          v-for="tag in tags"
          :key="tag.id"
          :disabled="busy"
          :aria-pressed="Boolean(mark.tag_ids?.includes(tag.id))"
          @click="toggle(tag)"
        >
          <i class="color-dot" :style="{ backgroundColor: tag.color }" />
          {{ tag.name }}
          <Check v-if="mark.tag_ids?.includes(tag.id)" />
        </button>
      </div>
      <NewLabel v-if="expanded" @created="created" />
      <small v-if="failure" role="alert">{{ failure }}</small>
    </details>
  </div>
</template>
<style scoped>
.mark-labels {
  cursor: default;
  margin-top: 8px;
  font-size: 13px;
}
summary,
.choices button {
  display: flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  min-height: 30px;
}
summary {
  flex-wrap: wrap;
  color: var(--blue);
}
.choices {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-block: 6px;
}
.choices button {
  padding: 2px 8px;
  border: 1px solid var(--edge);
  border-radius: 7px;
  overflow-wrap: anywhere;
}
.choices button[aria-pressed='true'] {
  background: var(--tint);
  border-color: var(--blue);
}
</style>
