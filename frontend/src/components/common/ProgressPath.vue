<template>
  <div class="progress-path" :class="{ 'show-labels': showLabels }">
    <!-- 顶栏：总体进度（可选） -->
    <div v-if="showBar" class="pp-bar">
      <div class="pp-bar-fill" :style="{ width: fillPercent + '%' }"></div>
    </div>

    <!-- 节点 + 连线：未开始 / 学习中 / 已掌握 -->
    <ol v-if="steps && steps.length" class="pp-track">
      <li
        v-for="(step, i) in steps"
        :key="i"
        class="pp-item"
        :class="`is-${step.state}` + (step.current ? ' is-current' : '')"
      >
        <span class="pp-connector" v-if="i > 0" :class="{ filled: reached(i) }"></span>
        <span class="pp-node">
          <span v-if="step.state === 'done'" class="pp-check">✓</span>
          <b v-else>{{ i + 1 }}</b>
        </span>
        <span v-if="showLabels && step.label" class="pp-label">{{ step.label }}</span>
      </li>
    </ol>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { LearningState } from '@/styles/tokens'

/**
 * ProgressPath —— 统一「未开始 / 学习中 / 已掌握」的节点、连线与进度反馈。
 * 各学习模块共用同一套状态色与形态，避免每页各写进度条。
 */
interface ProgressStep {
  state: LearningState
  label?: string
  /** 当前所处位置（高亮环） */
  current?: boolean
}

const props = withDefaults(
  defineProps<{
    steps?: ProgressStep[]
    /** 直接给定百分比（0–100）；不给则按 steps 推算 */
    percent?: number
    /** 是否显示顶部进度条 */
    showBar?: boolean
    /** 是否显示节点标签 */
    showLabels?: boolean
  }>(),
  {
    steps: undefined,
    percent: undefined,
    showBar: true,
    showLabels: false,
  },
)

/** 已掌握计满、学习中计半，得到总体完成度 */
const computedPercent = computed(() => {
  const list = props.steps || []
  if (!list.length) return 0
  const score = list.reduce(
    (acc, s) => acc + (s.state === 'done' ? 1 : s.state === 'learning' ? 0.5 : 0),
    0,
  )
  return Math.round((score / list.length) * 100)
})

const fillPercent = computed(() => props.percent ?? computedPercent.value)

/** 第 i 个节点的左侧连线是否已“走通”（前一个为 done） */
function reached(i: number): boolean {
  const prev = props.steps?.[i - 1]
  return !!prev && prev.state === 'done'
}
</script>

<style scoped>
.progress-path {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
}

.pp-bar {
  height: 6px;
  border-radius: var(--radius-full);
  background: var(--bg-tertiary);
  overflow: hidden;
}

.pp-bar-fill {
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--subject-base, var(--color-primary)), var(--color-success));
  transition: width var(--transition-slow);
}

.pp-track {
  display: flex;
  align-items: flex-start;
  list-style: none;
  margin: 0;
  padding: 0;
  overflow-x: auto;
  scrollbar-width: none;
}

.pp-track::-webkit-scrollbar {
  display: none;
}

.pp-item {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
  min-width: 34px;
}

/* 连线：位于节点左侧，连接上一节点 */
.pp-connector {
  position: absolute;
  top: 13px;
  right: calc(50% + 13px);
  width: 100%;
  height: 2px;
  background: var(--border-base);
}

.pp-connector.filled {
  background: var(--color-success);
}

.pp-node {
  width: 26px;
  height: 26px;
  border-radius: var(--radius-md);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  background: var(--bg-tertiary);
  border: 1px solid var(--border-base);
  color: var(--text-tertiary);
  transition: all var(--transition-fast);
}

/* 未开始 → 中性；学习中 → 警示；已掌握 → 成功（与全模块一致） */
.is-learning .pp-node {
  background: color-mix(in srgb, var(--color-warning) 16%, var(--bg-primary));
  border-color: color-mix(in srgb, var(--color-warning) 34%, transparent);
  color: var(--color-warning);
}

.is-done .pp-node {
  background: color-mix(in srgb, var(--color-success) 16%, var(--bg-primary));
  border-color: color-mix(in srgb, var(--color-success) 40%, transparent);
  color: var(--color-success);
}

.pp-check {
  font-size: 13px;
  line-height: 1;
}

.is-current .pp-node {
  background: var(--subject-base, var(--color-primary));
  border-color: var(--subject-base, var(--color-primary));
  color: var(--subject-on-surface, #fff);
  transform: translateY(-2px);
  box-shadow: 0 4px 10px -4px color-mix(in srgb, var(--subject-base, var(--color-primary)) 90%, transparent);
}

.pp-label {
  font-size: 11px;
  color: var(--text-tertiary);
  max-width: 64px;
  text-align: center;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
