<template>
  <div class="ocr-confirm">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>确认识别结果</span>
          <el-tag v-if="overallConfidence !== null" :type="getConfidenceType(overallConfidence)">
            整体置信度：{{ Math.round(overallConfidence * 100) }}%
          </el-tag>
        </div>
      </template>

      <div v-loading="loading" class="question-list">
        <div
          v-for="item in ocrResults"
          :key="item.question_id"
          class="question-item"
          :class="getConfidenceClass(item.confidence)"
        >
          <div class="q-header">
            <span class="q-num">{{ item.order_num }}.</span>
            <span class="q-type">{{ item.question_type === 'choice' ? '选择题' : '填空题' }}</span>
            <el-tag :type="getConfidenceType(item.confidence)" size="small">
              {{ Math.round(item.confidence * 100) }}%
            </el-tag>
          </div>

          <div class="q-content">
            <span class="q-label">识别结果：</span>
            <!-- 选择题：单选按钮组 -->
            <div v-if="item.question_type === 'choice'" class="choice-input">
              <el-radio-group v-model="answers[item.question_id]" size="small">
                <el-radio-button label="A">A</el-radio-button>
                <el-radio-button label="B">B</el-radio-button>
                <el-radio-button label="C">C</el-radio-button>
                <el-radio-button label="D">D</el-radio-button>
              </el-radio-group>
            </div>
            <!-- 填空题：文本输入 -->
            <div v-else class="fill-input">
              <el-input
                v-model="answers[item.question_id]"
                placeholder="输入答案"
                size="small"
                style="width: 200px"
              />
            </div>
          </div>

          <div v-if="item.raw_text" class="raw-text">
            <span class="q-label">原始文本：</span>
            <span class="raw-content">{{ item.raw_text }}</span>
          </div>
        </div>

        <el-empty v-if="!loading && ocrResults.length === 0" description="无识别结果" />
      </div>

      <div class="submit-bar">
        <el-button type="primary" size="large" :loading="submitting" @click="submitAnswers">
          确认并提交批改
        </el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { homeworkApi, type OcrQuestionResult } from '@/api/homework'

const router = useRouter()
const route = useRoute()
const submissionId = route.params.id as string

const loading = ref(false)
const submitting = ref(false)
const ocrResults = ref<OcrQuestionResult[]>([])
const overallConfidence = ref<number | null>(null)
const answers = reactive<Record<string, string>>({})

function getConfidenceType(confidence: number): 'success' | 'warning' | 'danger' {
  if (confidence >= 0.8) return 'success'
  if (confidence >= 0.5) return 'warning'
  return 'danger'
}

function getConfidenceClass(confidence: number): string {
  if (confidence >= 0.8) return 'confidence-high'
  if (confidence >= 0.5) return 'confidence-medium'
  return 'confidence-low'
}

async function loadOcrResults() {
  loading.value = true
  try {
    const detail = await homeworkApi.getPhotoSubmission(submissionId)
    if (detail.ocr_result) {
      ocrResults.value = detail.ocr_result
      // Pre-fill answers from OCR
      for (const item of detail.ocr_result) {
        answers[item.question_id] = item.answer || ''
      }
    }
    overallConfidence.value = detail.ocr_confidence
  } catch (e) {
    ElMessage.error('加载识别结果失败')
  } finally {
    loading.value = false
  }
}

async function submitAnswers() {
  // Validate
  const emptyAnswers = ocrResults.value.filter(item => !answers[item.question_id]?.trim())
  if (emptyAnswers.length > 0) {
    ElMessage.warning(`还有 ${emptyAnswers.length} 题未填写答案`)
    return
  }

  submitting.value = true
  try {
    // Convert to array format for backend
    const answerList = ocrResults.value.map(item => ({
      question_id: item.question_id,
      answer: answers[item.question_id] || '',
    }))
    await homeworkApi.ocrSubmit(submissionId, answerList as any)
    ElMessage.success('提交成功，正在批改')
    router.push(`/student/homework/report/${submissionId}`)
  } catch (e: any) {
    ElMessage.error('提交失败：' + (e?.response?.data?.detail || '未知错误'))
  } finally {
    submitting.value = false
  }
}

onMounted(() => {
  loadOcrResults()
})
</script>

<style scoped>
.ocr-confirm {
  padding: 16px;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 12px;
}

.question-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.question-item {
  padding: 12px;
  border-radius: 8px;
  border-left: 4px solid #e5e7eb;
  background: var(--bg-secondary);
}

.question-item.confidence-high {
  border-left-color: #10b981;
  background: #f0fdf4;
}

.question-item.confidence-medium {
  border-left-color: #f59e0b;
  background: #fffbeb;
}

.question-item.confidence-low {
  border-left-color: #ef4444;
  background: #fef2f2;
}

.q-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.q-num {
  font-weight: 600;
  font-size: 15px;
}

.q-type {
  color: var(--text-secondary);
  font-size: 13px;
}

.q-content {
  display: flex;
  align-items: center;
  gap: 8px;
}

.q-label {
  color: var(--text-secondary);
  font-size: 13px;
  white-space: nowrap;
}

.raw-text {
  margin-top: 6px;
  font-size: 12px;
}

.raw-content {
  color: var(--text-tertiary);
  font-style: italic;
}

.submit-bar {
  display: flex;
  justify-content: center;
  margin-top: 24px;
}

@media (max-width: 768px) {
  .ocr-confirm {
    padding: 0;
  }
}
</style>
