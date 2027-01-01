<template>
  <div class="homework-report">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>作业报告</span>
        </div>
      </template>

      <div v-loading="loading">
        <!-- 总分概览 -->
        <div class="score-overview">
          <div class="score-circle" :class="scoreClass">
            <span class="score-value">{{ totalScore }}</span>
            <span class="score-max">/ {{ maxScore }}</span>
          </div>
          <div class="score-info">
            <h3>{{ assignmentTitle }}</h3>
            <p class="student-name">{{ studentName }}</p>
            <el-tag :type="scoreTagType" size="large">
              {{ scorePercent >= 90 ? '优秀' : scorePercent >= 70 ? '良好' : scorePercent >= 60 ? '及格' : '需努力' }}
            </el-tag>
          </div>
        </div>

        <el-divider />

        <!-- 逐题详情 -->
        <h4>逐题详情</h4>
        <div class="question-results">
          <div
            v-for="item in questionResults"
            :key="item.question_id"
            class="question-result-item"
            :class="{ correct: item.is_correct === 1, wrong: item.is_correct === 0 }"
          >
            <div class="qr-header">
              <span class="qr-num">{{ item.order_num }}.</span>
              <el-tag v-if="item.is_correct === 1" type="success" size="small">正确</el-tag>
              <el-tag v-else-if="item.is_correct === 0" type="danger" size="small">错误</el-tag>
              <el-tag v-else type="info" size="small">未判</el-tag>
              <span class="qr-score">{{ item.score }} / {{ item.max_score }}分</span>
            </div>
            <div class="qr-body">
              <div class="qr-answer">
                <span class="label">你的答案：</span>
                <span class="value">{{ item.student_answer || '-' }}</span>
              </div>
              <div v-if="item.is_correct === 0" class="qr-correct">
                <span class="label">正确答案：</span>
                <span class="value correct-value">{{ item.correct_answer_text || '-' }}</span>
              </div>
              <div v-if="item.feedback" class="qr-feedback">
                <span class="label">解析：</span>
                {{ item.feedback }}
              </div>
            </div>
          </div>

          <el-empty v-if="questionResults.length === 0" description="暂无批改结果" />
        </div>

        <!-- 底部操作 -->
        <div class="bottom-actions">
          <el-button type="primary" @click="$router.push('/student/homework')">
            返回作业列表
          </el-button>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { homeworkApi } from '@/api/homework'

const route = useRoute()
const submissionId = route.params.id as string

const loading = ref(false)
const assignmentTitle = ref('')
const studentName = ref('')
const totalScore = ref(0)
const maxScore = ref(100)

interface QuestionResult {
  question_id: string
  order_num: number
  student_answer: string
  correct_answer_text: string
  is_correct: number
  score: number
  max_score: number
  feedback: string
}

const questionResults = ref<QuestionResult[]>([])

const scorePercent = computed(() => {
  if (!maxScore.value) return 0
  return Math.round((totalScore.value / maxScore.value) * 100)
})

const scoreClass = computed(() => {
  if (scorePercent.value >= 90) return 'excellent'
  if (scorePercent.value >= 70) return 'good'
  if (scorePercent.value >= 60) return 'pass'
  return 'fail'
})

const scoreTagType = computed((): 'success' | 'primary' | 'warning' | 'danger' => {
  if (scorePercent.value >= 90) return 'success'
  if (scorePercent.value >= 70) return 'primary'
  if (scorePercent.value >= 60) return 'warning'
  return 'danger'
})

async function loadReport() {
  loading.value = true
  try {
    const detail = await homeworkApi.getPhotoSubmission(submissionId)
    assignmentTitle.value = detail.assignment_title || '作业'
    studentName.value = detail.student_name || ''
    totalScore.value = detail.total_score || 0
    maxScore.value = detail.max_score || 100

    // Build question results from grading_result + questions
    const gradingMap: Record<string, any> = {}
    if (detail.grading_result) {
      for (const item of detail.grading_result) {
        gradingMap[item.question_id] = item
      }
    }

    if (detail.questions && detail.questions.length > 0) {
      questionResults.value = detail.questions.map((q: any) => {
        const grading = gradingMap[q.id] || {}
        let correctAnswerText = ''
        if (q.correct_answer) {
          if (typeof q.correct_answer === 'object') {
            correctAnswerText = q.correct_answer.answer || q.correct_answer.text || JSON.stringify(q.correct_answer)
          } else {
            correctAnswerText = String(q.correct_answer)
          }
        }
        return {
          question_id: q.id,
          order_num: q.order_num || 0,
          student_answer: q.student_answer || '',
          correct_answer_text: correctAnswerText,
          is_correct: grading.is_correct ?? q.is_correct ?? -1,
          score: grading.score ?? q.score ?? 0,
          max_score: grading.max_score ?? q.max_score ?? 0,
          feedback: grading.feedback || q.feedback || '',
        }
      })
    }
  } catch (e) {
    ElMessage.error('加载报告失败')
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadReport()
})
</script>

<style scoped>
.homework-report {
  padding: 16px;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 12px;
}

.score-overview {
  display: flex;
  align-items: center;
  gap: 24px;
  padding: 20px;
}

.score-circle {
  display: flex;
  align-items: baseline;
  justify-content: center;
  width: 100px;
  height: 100px;
  border-radius: 50%;
  border: 4px solid #e5e7eb;
  flex-shrink: 0;
}

.score-circle.excellent { border-color: #10b981; color: #10b981; }
.score-circle.good { border-color: #3b82f6; color: #3b82f6; }
.score-circle.pass { border-color: #f59e0b; color: #f59e0b; }
.score-circle.fail { border-color: #ef4444; color: #ef4444; }

.score-value {
  font-size: 32px;
  font-weight: 700;
}

.score-max {
  font-size: 14px;
  color: #999;
  margin-left: 2px;
}

.score-info h3 {
  margin: 0 0 4px 0;
  font-size: 18px;
}

.student-name {
  margin: 0 0 8px 0;
  color: #666;
}

.question-results {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.question-result-item {
  padding: 12px;
  border-radius: 8px;
  background: #fafafa;
  border-left: 4px solid #e5e7eb;
}

.question-result-item.correct {
  border-left-color: #10b981;
  background: #f0fdf4;
}

.question-result-item.wrong {
  border-left-color: #ef4444;
  background: #fef2f2;
}

.qr-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.qr-num {
  font-weight: 600;
}

.qr-score {
  margin-left: auto;
  font-size: 13px;
  color: #666;
}

.qr-body {
  font-size: 14px;
}

.qr-answer, .qr-correct, .qr-feedback {
  margin: 4px 0;
}

.label {
  color: #666;
}

.value {
  font-weight: 500;
}

.correct-value {
  color: #10b981;
}

.qr-feedback {
  color: #666;
  font-size: 13px;
  margin-top: 6px;
  padding-top: 6px;
  border-top: 1px dashed #e5e7eb;
}

.bottom-actions {
  display: flex;
  justify-content: center;
  margin-top: 24px;
}

@media (max-width: 768px) {
  .homework-report {
    padding: 0;
  }
  .score-overview {
    flex-direction: column;
    text-align: center;
  }
}
</style>
