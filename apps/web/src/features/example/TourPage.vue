<script setup lang="ts">
import { ArrowRight, Route, Telescope } from '@lucide/vue'
import { isExample } from '../../api/workspaceMode'
import { begin, error, exitExample, loading, ready, steps } from './tour'
import CaseChart from './CaseChart.vue'
</script>
<template>
  <div class="tour">
    <div class="lead panel">
      <div>
        <p class="overline">
          <Telescope />
          果园目标检测 · 合成案例
        </p>
        <h1>
          报告里的
          <em>0.1166</em>
          <br />
          是怎么算出来的？
        </h1>
        <p class="intro">读一篇论文，核对两次训练的评估条件，再把曲线和结论放进同一份报告。</p>
        <button v-if="!isExample" class="btn primary" @click="begin" :disabled="loading">
          {{ loading ? '正在准备示例…' : '打开临时工作区' }}
          <ArrowRight />
        </button>
        <RouterLink v-else-if="ready && steps[0].path" :to="steps[0].path" class="btn primary">
          从论文开始
          <ArrowRight />
        </RouterLink>
        <button v-else-if="error" class="btn" @click="exitExample">返回个人工作区</button>
        <small>示例自带中英对照，无需配置模型。退出时清除示例改动，个人资料库保持原样。</small>
        <p v-if="error" role="alert" class="notice error">{{ error }}</p>
      </div>
      <CaseChart />
    </div>
    <h2>
      <Route />
      {{ ready ? '选择要体验的环节' : '六步完成一次实验复盘' }}
    </h2>
    <section class="steps" aria-label="示例项目步骤">
      <component
        :is="ready ? 'RouterLink' : 'article'"
        v-for="(item, i) in steps"
        :key="item.label"
        :to="ready ? item.path : undefined"
        class="panel step"
      >
        <div>
          <component :is="item.icon" />
          <span>0{{ i + 1 }}</span>
          <ArrowRight v-if="ready" />
        </div>
        <h3>{{ item.label }}</h3>
        <p>{{ item.summary }}</p>
      </component>
    </section>
  </div>
</template>
<style scoped src="./tour.css"></style>
