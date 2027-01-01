<template>
  <article class="method">
    <header>
      <h2>{{ method.problem }}</h2>
      <el-tag effect="plain">{{ method.subject }}</el-tag>
    </header>
    <p>{{ method.scenario }}</p>
    <h3>可以怎么做</h3>
    <ol><li v-for="step in method.steps" :key="step">{{ step }}</li></ol>
    <h3>下次练习怎么检查</h3>
    <p>{{ method.follow_up }}</p>
    <details>
      <summary>当事人的经验与出处</summary>
      <p>{{ method.person.name }}：{{ method.case }}</p>
      <p>
        {{ method.space.name }} · {{ method.space.source_type }} ·
        <a :href="method.work.url" target="_blank" rel="noopener noreferrer">{{ method.work.title }}</a>
        {{ timestamp(method.clip.start_seconds) }}–{{ timestamp(method.clip.end_seconds, true) }}
      </p>
      <p class="source-status">
        个人经验 · {{ method.work.review_status === 'audio_reviewed' ? '已回听核对' : '转写待回听核对' }}
      </p>
    </details>
  </article>
</template>

<script setup lang="ts">
import type { LearningMethod } from '@/api/learningMethods'

defineProps<{ method: LearningMethod }>()

function timestamp(seconds: number, end = false) {
  const whole = end ? Math.ceil(seconds) : Math.floor(seconds)
  const minutes = String(Math.floor(whole / 60)).padStart(2, '0')
  return `${minutes}:${String(whole % 60).padStart(2, '0')}`
}
</script>

<style scoped>
.method { padding: 16px 20px; border: 1px solid var(--el-border-color); border-top: 3px solid var(--el-color-primary); border-radius: 8px; background: var(--el-bg-color); }
.method header { display: flex; align-items: baseline; flex-wrap: wrap; gap: 8px; }
.method h2 { margin: 0; font-size: 1.125rem; }
.method h3 { margin-bottom: 4px; font-size: 1rem; }
.method p, .method ol { margin-block: 6px 12px; line-height: 1.6; }
.method ol { padding-left: 1.5em; }
.method details { border-top: 1px solid var(--el-border-color-lighter); padding-top: 10px; }
.method summary, .method a { color: var(--el-color-primary); }
.method summary { cursor: pointer; }
.source-status { color: var(--el-text-color-secondary); }
</style>
