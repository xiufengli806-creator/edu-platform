<template>
  <div class="review-card" :class="item.signal">
    <!-- 信号角标 -->
    <div v-if="item.signal === 'confident_wrong'" class="signal-badge warning">自信但错</div>
    <div v-else-if="item.signal === 'lucky_guess'" class="signal-badge danger">蒙对了</div>

    <!-- 题目与事实回放 -->
    <div class="q-text" v-html="questionTextHtml"></div>

    <!-- 选择题选项 -->
    <div v-if="item.content.options?.length" class="q-options">
      <div
        v-for="(opt, idx) in item.content.options"
        :key="idx"
        class="q-option"
        :class="optionClass(opt, idx)"
      >{{ opt }}</div>
    </div>

    <!-- 填空题词库 -->
    <div v-if="item.question_type === 'fill_blank' && item.content.word_bank?.length" class="q-word-bank">
      <span
        v-for="(w, idx) in item.content.word_bank"
        :key="idx"
        class="q-word-chip"
        :class="wordChipClass(w)"
      >{{ w }}</span>
    </div>

    <div class="fact-row">
      <span class="fact" :class="item.is_correct === 1 ? 'right' : 'wrong'">
        <el-icon v-if="item.is_correct === 1"><CircleCheck /></el-icon>
        <el-icon v-else><CircleClose /></el-icon>
        我选了「{{ item.student_answer }}」{{ item.is_correct === 1 ? '，答对了' : `，正确答案是「${item.answer.correct}」` }}
      </span>
      <span class="fact confidence">当时标的：{{ confidenceLabel }}</span>
    </div>

    <div v-if="item.analysis" class="analysis-box">
      <span class="analysis-label">解析</span>{{ item.analysis }}
    </div>

    <!-- 考点连接 + 掌握状态 -->
    <div class="kp-row">
      <span class="kp-label">考的是：</span>
      <el-tag
        v-for="kp in item.knowledge_points"
        :key="kp.id"
        size="small"
        :type="statusTagType(kp.status)"
        effect="plain"
        class="kp-tag"
      >
        {{ kp.name }} · {{ kp.status_label }}
      </el-tag>
    </div>

    <!-- AI错因诊断（自信错题重点提供） -->
    <div v-if="diagnosis" class="diagnosis-box">
      <div class="diagnosis-title">AI 错因分析</div>
      <div v-if="diagnosis.cognitive_diagnosis" class="diagnosis-text">{{ diagnosis.cognitive_diagnosis }}</div>
      <div v-if="diagnosis.suggestions" class="diagnosis-suggestion">💡 {{ diagnosis.suggestions }}</div>
    </div>

    <!-- 行动入口 -->
    <div class="action-row">
      <el-button
        v-if="item.signal === 'confident_wrong' && !diagnosis"
        type="warning"
        size="small"
        plain
        :loading="diagnosing"
        @click="$emit('diagnose')"
      >看看错因</el-button>
      <el-button
        v-if="firstKpId"
        size="small"
        plain
        @click="$emit('relearn', firstKpId)"
      >再学一遍</el-button>
      <el-button
        v-if="firstKpId"
        type="primary"
        size="small"
        plain
        @click="$emit('repractice', firstKpId)"
      >再练几题</el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { CircleCheck, CircleClose } from '@element-plus/icons-vue'
import type { ReviewItem, DiagnosisContent, MasteryStatus } from '@/api/practice'

const props = defineProps<{
  item: ReviewItem
  diagnosing: boolean
  diagnosis?: DiagnosisContent
}>()

defineEmits<{
  (e: 'diagnose'): void
  (e: 'relearn', kpId: string): void
  (e: 'repractice', kpId: string): void
}>()

const confidenceLabel = computed(() => {
  const labels: Record<string, string> = { sure: '确认会', unsure: '模棱两可', unknown: '不会' }
  return labels[props.item.confidence || ''] || '未标记'
})

// 题目文本（填空题高亮 ____）
const questionTextHtml = computed(() => {
  const text = props.item.content.text || ''
  if (props.item.question_type === 'fill_blank') {
    return text.replace(/_{2,}/g, '<span class="blank-slot">____</span>')
  }
  return text
})

// 填空题词库样式
function wordChipClass(word: string) {
  const correct = (props.item.answer.correct || '').trim().toLowerCase()
  const student = (props.item.student_answer || '').trim().toLowerCase()
  const w = word.trim().toLowerCase()
  return {
    'is-correct': w === correct,
    'is-chosen-wrong': w === student && student !== correct,
  }
}

const firstKpId = computed(() => props.item.knowledge_points[0]?.id || '')

function statusTagType(status: MasteryStatus): 'success' | 'warning' | 'info' | 'danger' {
  if (status === 'mastered') return 'success'
  if (status === 'false_mastery') return 'warning'
  if (status === 'fuzzy') return 'info'
  return 'danger'
}

/** 选项样式：正确答案标绿；学生选错的标红 */
function optionClass(opt: string, idx: number) {
  const letter = /^([A-Da-d])[.、:：]/.exec(opt.trim())?.[1]?.toUpperCase()
    || String.fromCharCode(65 + idx)
  const correct = (props.item.answer.correct || '').toUpperCase().charAt(0)
  const chosen = (props.item.student_answer || '').toUpperCase().charAt(0)
  return {
    'is-correct': letter === correct,
    'is-chosen-wrong': letter === chosen && chosen !== correct,
  }
}
</script>

<style scoped>
.review-card {
  position: relative;
  background: var(--bg-primary);
  border-radius: 12px;
  padding: 16px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
  border-left: 4px solid var(--border-light);
}

.review-card.confident_wrong {
  border-left-color: #e6a23c;
}

.review-card.lucky_guess {
  border-left-color: #f56c6c;
}

.signal-badge {
  position: absolute;
  top: 0;
  right: 0;
  padding: 3px 12px;
  font-size: 12px;
  font-weight: 600;
  color: white;
  border-radius: 0 12px 0 12px;
}

.signal-badge.warning {
  background: #e6a23c;
}

.signal-badge.danger {
  background: #f56c6c;
}

.q-text {
  font-size: 15px;
  line-height: 1.6;
  color: var(--text-primary);
  margin-bottom: 10px;
  padding-right: 70px;
}

.q-options {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 10px;
}

.q-option {
  font-size: 13px;
  color: var(--text-secondary);
  padding: 6px 10px;
  border-radius: 8px;
  background: var(--bg-secondary);
}

.q-option.is-correct {
  background: #f0f9eb;
  color: #67c23a;
  font-weight: 600;
}

.q-option.is-chosen-wrong {
  background: #fef0f0;
  color: #f56c6c;
  text-decoration: line-through;
}

/* 填空题词库 */
.q-word-bank {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 10px;
}

.q-word-chip {
  padding: 4px 12px;
  border-radius: 12px;
  font-size: 13px;
  background: #f4f4f5;
  color: #555;
}

.q-word-chip.is-correct {
  background: #f0f9eb;
  color: #67c23a;
  font-weight: 600;
}

.q-word-chip.is-chosen-wrong {
  background: #fef0f0;
  color: #f56c6c;
  text-decoration: line-through;
}

.blank-slot {
  display: inline-block;
  min-width: 50px;
  border-bottom: 2px solid var(--color-primary);
  color: var(--color-primary);
  font-weight: 600;
}

.fact-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
  margin-bottom: 10px;
}

.fact {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
}

.fact.right {
  color: #67c23a;
}

.fact.wrong {
  color: #f56c6c;
}

.fact.confidence {
  color: var(--text-secondary);
}

.analysis-box {
  font-size: 13px;
  line-height: 1.6;
  color: var(--text-secondary);
  background: var(--bg-secondary);
  border-radius: 8px;
  padding: 8px 10px;
  margin-bottom: 10px;
}

.analysis-label {
  display: inline-block;
  font-weight: 600;
  color: var(--color-primary);
  margin-right: 6px;
}

.kp-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 10px;
}

.kp-label {
  font-size: 13px;
  color: var(--text-tertiary);
}

.diagnosis-box {
  background: #fdf6ec;
  border-radius: 8px;
  padding: 10px 12px;
  margin-bottom: 10px;
}

.diagnosis-title {
  font-size: 13px;
  font-weight: 600;
  color: #e6a23c;
  margin-bottom: 4px;
}

.diagnosis-text,
.diagnosis-suggestion {
  font-size: 13px;
  line-height: 1.6;
  color: var(--text-secondary);
}

.diagnosis-suggestion {
  margin-top: 6px;
}

.action-row {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
</style>
