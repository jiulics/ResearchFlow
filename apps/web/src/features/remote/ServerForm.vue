<script setup lang="ts">
import { reactive } from 'vue'
import { KeyRound, Server } from '@lucide/vue'
import type { Profile } from './types'
defineProps<{ busy: boolean; cancelable: boolean }>()
defineEmits<{ save: [profile: Omit<Profile, 'id'>]; cancel: [] }>()
const profile = reactive({ name: '', host: '', username: '', port: 22 })
</script>
<template>
  <section class="panel setup">
    <form class="stack" @submit.prevent="$emit('save', { ...profile })">
      <h2>
        <Server />
        添加 Linux 服务器
      </h2>
      <label>
        名称
        <input
          v-model.trim="profile.name"
          placeholder="例如 实验室 GPU 机"
          maxlength="150"
          required
        />
      </label>
      <div class="field-pair">
        <label>
          主机地址
          <input v-model.trim="profile.host" placeholder="主机名或 IPv4" required />
        </label>
        <label>
          SSH 端口
          <input v-model.number="profile.port" type="number" min="1" max="65535" required />
        </label>
      </div>
      <label>
        用户名
        <input v-model.trim="profile.username" autocomplete="off" required />
      </label>
      <div class="tools-row">
        <button class="btn primary" :disabled="busy">保存配置</button>
        <button v-if="cancelable" type="button" class="btn" @click="$emit('cancel')">取消</button>
      </div>
    </form>
    <div class="setup-guide stack">
      <h2>
        <KeyRound />
        连接准备
      </h2>
      <p>
        先使用本机 OpenSSH 核对主机指纹，并把可信记录保存到
        <code>~/.ssh/known_hosts</code>
        。在 SSH Agent 中加载对应密钥。
      </p>
      <p>
        保存配置只写入本地。点击「读取指标」后，研流才会连接服务器，采集 CPU、内存、主目录磁盘和
        NVIDIA GPU 的使用情况。
      </p>
      <p>读取指标需要 Python 3。提交训练还需要 SFTP 和 systemd 用户服务。</p>
    </div>
  </section>
</template>
