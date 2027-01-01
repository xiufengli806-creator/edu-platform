<template>
  <div class="dictation-result" v-loading="loading">
    <LearnHubHeader title="听写结果" :description="result ? `完成于 ${formatTime(result.submitted_at)}` : ''">
      <template #icon>
        <el-icon><Trophy /></el-icon>
      </template>
    </LearnHubHeader>

    <template v-if="result">
      <!-- 成绩卡片 -->
      <div class="score-card">
        <div class="score-circle" :class="scoreClass">
          <div class="score-num">{{ result.accuracy }}%</div>
          <div class="score-label">正确率</div>
        </div>
        <div class="score-details">
          <div class="score-row">
            <span class="score-row-label">总题数</span>
            <span class="score-row-val">{{ result.total_count }}</span>
          </div>
          <div class="score-row">
            <span class="score-row-label">正确</span>
            <span class="score-row-val correct">{{ result.correct_count }}</span>
          </div>
          <div class="score-row">
            <span class="score-row-label">错误</span>
            <span class="score-row-val wrong">{{ result.total_count - result.correct_count }}</span>
          </div>
          <div class="score-row">
            <span class="score-row-label">用时</span>
            <span class="score-row-val">{{ formatDuration(result.duration_seconds) }}</span>
          </div>
        </div>
      </div>

      <!-- 逐题回顾 -->
      <div class="review-section">
        <h3 class="review-title">逐题回顾</h3>
        <div class="review-list">
          <div
            v-for="item in result.items"
            :key="item.index"
            class="review-item"
            :class="item.is_correct ? 'correct' : 'wrong'"
          >
            <div class="review-status">
              <span class="status-icon">{{ item.is_correct ? '✓' : '✗' }}</span>
            </div>
            <div class="review-content">
              <template v-if="result.mode === 'word'">
                <div class="review-word">
                  <span class="review-target">{{ item.word }}</span>
                  <span v-if="!item.is_correct" class="review-student">→ {{ item.student_answer || '(空)' }}</span>
                </div>
                <div class="review-meaning">{{ item.meaning }}</div>
                <div v-if="item.phonetic" class="review-phonetic">{{ item.phonetic }}</div>
              </template>
              <template v-else>
                <div class="review-sentence">
                  <span class="review-target">{{ item.text }}</span>
                </div>
                <div v-if="!item.is_correct" class="review-student-sentence">
                  你的答案：{{ item.student_answer || '(空)' }}
                </div>
                <div v-if="item.word_results" class="word-results">
                  <span
                    v-for="(wr, wi) in item.word_results"
                    :key="wi"
                    class="word-result-tag"
                    :class="wr.is_correct ? 'correct' : 'wrong'"
                  >
                    {{ wr.word }}
                  </span>
                </div>
                <div class="review-meaning">{{ item.meaning }}</div>
              </template>
            </div>
          </div>
        </div>
      </div>

      <!-- 操作按钮 -->
      <div class="action-buttons">
        <button class="action-btn retry" @click="retry">
          再练一次
        </button>
        <button class="action-btn home" @click="goHome">
          返回听写
        </button>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { Trophy } from '@element-plus/icons-vue'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'
import { getDictationResult, type DictationResult } from '@/api/dictation'

const router = useRouter()
const route = useRoute()
const sessionId = route.query.sessionId as string
const loading = ref(true)
const result = ref<DictationResult | null>(null)

const scoreClass = computed(() => {
  if (!result.value) return ''
  const acc = result.value.accuracy
  if (acc >= 90) return 'excellent'
  if (acc >= 70) return 'good'
  if (acc >= 50) return 'fair'
  return 'poor'
})

function formatDuration(seconds: number): string {
  const m = Math.floor(seconds / 60)
  const s = seconds % 60
  if (m > 0) return `${m}分${s}秒`
  return `${s}秒`
}

function formatTime(iso?: string): string {
  if (!iso) return ''
  const d = new Date(iso)
  return `${d.getMonth() + 1}月${d.getDate()}日 ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

function retry() {
  router.push('/student/english/dictation')
}

function goHome() {
  router.push('/student/english')
}

onMounted(async () => {
  if (!sessionId) {
    router.push('/student/english/dictation')
    return
  }
  try {
    result.value = await getDictationResult(sessionId)
  } catch (err) {
    console.error('加载听写结果失败:', err)
  }
  loading.value = false
})
</script>

<style scoped>
.dictation-result {
  max-width: 680px;
  margin: 0 auto;
  padding: 4px 0 24px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

/* 成绩卡片 */
.score-card {
  display: flex;
  align-items: center;
  gap: 24px;
  padding: 24px;
  border-radius: var(--radius-xl);
  background: var(--bg-primary);
  box-shadow: var(--shadow-sm);
}

.score-circle {
  width: 120px;
  height: 120px;
  border-radius: 50%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  border: 4px solid;
}

.score-circle.excellent { border-color: #22c55e; background: rgba(34, 197, 94, 0.08); }
.score-circle.good { border-color: #3b82f6; background: rgba(59, 130, 246, 0.08); }
.score-circle.fair { border-color: #f59e0b; background: rgba(245, 158, 11, 0.08); }
.score-circle.poor { border-color: #ef4444; background: rgba(239, 68, 68, 0.08); }

.score-num {
  font-size: 32px;
  font-weight: 700;
}

.score-circle.excellent .score-num { color: #22c55e; }
.score-circle.good .score-num { color: #3b82f6; }
.score-circle.fair .score-num { color: #f59e0b; }
.score-circle.poor .score-num { color: #ef4444; }

.score-label {
  font-size: 12px;
  color: var(--text-tertiary);
}

.score-details {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.score-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.score-row-label {
  font-size: 14px;
  color: var(--text-secondary);
}

.score-row-val {
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary);
}

.score-row-val.correct { color: #22c55e; }
.score-row-val.wrong { color: #ef4444; }

/* 回顾区 */
.review-section {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.review-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  margin: 0;
  padding-left: 4px;
}

.review-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.review-item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 14px 16px;
  border-radius: var(--radius-lg);
  background: var(--bg-primary);
  box-shadow: var(--shadow-xs);
}

.review-item.correct {
  border-left: 3px solid #22c55e;
}

.review-item.wrong {
  border-left: 3px solid #ef4444;
}

.review-status {
  flex-shrink: 0;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  font-weight: 700;
}

.review-item.correct .status-icon { color: #22c55e; }
.review-item.wrong .status-icon { color: #ef4444; }

.review-content {
  flex: 1;
  min-width: 0;
}

.review-word {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.review-target {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-primary);
}

.review-student {
  font-size: 14px;
  color: #ef4444;
}

.review-sentence {
  font-size: 16px;
  font-weight: 500;
  color: var(--text-primary);
  margin-bottom: 4px;
}

.review-student-sentence {
  font-size: 13px;
  color: #ef4444;
  margin-bottom: 6px;
}

.word-results {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-bottom: 6px;
}

.word-result-tag {
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 13px;
  font-weight: 500;
}

.word-result-tag.correct {
  background: rgba(34, 197, 94, 0.12);
  color: #22c55e;
}

.word-result-tag.wrong {
  background: rgba(239, 68, 68, 0.12);
  color: #ef4444;
  text-decoration: line-through;
}

.review-meaning {
  font-size: 13px;
  color: var(--text-tertiary);
  margin-top: 2px;
}

.review-phonetic {
  font-size: 12px;
  color: #888;
}

/* 操作按钮 */
.action-buttons {
  display: flex;
  gap: 12px;
  padding-top: 8px;
}

.action-btn {
  flex: 1;
  padding: 14px;
  border-radius: var(--radius-full);
  border: none;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  transition: opacity 0.2s, transform 0.1s;
}

.action-btn:hover {
  opacity: 0.9;
  transform: translateY(-1px);
}

.action-btn.retry {
  background: linear-gradient(135deg, var(--color-primary), var(--color-accent));
  color: #fff;
}

.action-btn.home {
  background: var(--bg-primary);
  border: 1.5px solid var(--border-light);
  color: var(--text-secondary);
}
</style>
