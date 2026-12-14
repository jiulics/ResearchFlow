<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Cpu, Check } from '@lucide/vue'
import { errorText, json } from '../../api/http'
import { send, defaultModel, type Model } from '../shared'

const model = ref(defaultModel())
const key = ref('')
const clearKey = ref(false)
const status = ref('')
const busy = ref(false)
const loaded = ref(false)
function persist(event: Event) {
  const form = new FormData(event.currentTarget as HTMLFormElement)
  model.value.url = String(form.get('endpoint') || '').trim()
  model.value.model = String(form.get('modelName') || '').trim()
  model.value.glossary = String(form.get('glossary') || '').trim()
  return run()
}
async function run(check = false) {
  status.value = ''
  busy.value = true
  try {
    if (check) {
      await send('/model/check', {})
      status.value = '模型已响应'
    } else {
      model.value = await send<Model>(
        '/model',
        { ...model.value, key: key.value, clear_key: clearKey.value },
        'PUT',
      )
      key.value = ''
      clearKey.value = false
      status.value = '配置已保存'
    }
  } catch (e) {
    status.value = errorText(e)
  } finally {
    busy.value = false
  }
}
onMounted(async () => {
  try {
    model.value = await json('/model')
    loaded.value = true
  } catch (e) {
    status.value = errorText(e)
  }
})
</script>
<template>
  <section class="panel model-settings">
    <h2>
      <Cpu />
      模型与专业术语
    </h2>
    <p class="footnote">
      接入本机或兼容 OpenAI 的模型服务。发起翻译和问答时，所选文字会发送至此地址。
    </p>
    <p v-if="!loaded" role="status">{{ status || '正在载入模型配置…' }}</p>
    <form v-else @submit.prevent="persist">
      <label>
        接口地址
        <input
          name="endpoint"
          type="url"
          required
          v-model.trim="model.url"
          placeholder="https://…/v1"
        />
      </label>
      <label>
        模型名称
        <input name="modelName" v-model.trim="model.model" placeholder="输入服务端提供的模型 ID" />
      </label>
      <label>
        API 密钥
        <input
          autocomplete="new-password"
          type="password"
          v-model="key"
          :placeholder="model.key_saved ? '已保存在系统凭据库，留空沿用' : '本地服务可留空'"
        />
      </label>
      <label v-if="model.key_saved">
        <input type="checkbox" v-model="clearKey" />
        移除已存密钥
      </label>
      <label>
        术语表
        <textarea
          name="glossary"
          v-model="model.glossary"
          rows="4"
          placeholder="每行一条，例如 Object Detection = 目标检测"
        ></textarea>
      </label>
      <div>
        <button class="btn primary" :disabled="busy">
          <Check />
          保存配置
        </button>
        <button class="btn" type="button" :disabled="busy || !model.configured" @click="run(true)">
          测试已保存的连接
        </button>
      </div>
      <span role="status">{{ status }}</span>
    </form>
  </section>
</template>
<style scoped>
.model-settings {
  padding: 24px;
  display: grid;
  gap: 14px;
}
form,
label {
  display: grid;
  gap: 10px;
}
label {
  font-size: 14px;
  color: var(--body);
}
label:has([type='checkbox']) {
  display: block;
}
input:not([type='checkbox']),
textarea {
  width: 100%;
  padding: 10px;
  border: 1px solid var(--edge);
  border-radius: 8px;
  font: inherit;
  color: var(--ink);
  background: var(--surface);
}
[role='status'] {
  font-size: 13px;
  color: var(--blue);
}
</style>
