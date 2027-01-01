<template>
  <div class="practice-review" v-loading="loading">
    <template v-if="review">
      <!-- 成绩概览 -->
      <div class="summary-card">
        <div class="summary-title">练习复盘</div>
        <div class="summary-score">
          <span class="score-num">{{ review.correct_count }}</span>
          <span class="score-total">/ {{ review.total_count }}</span>
        </div>
        <div class="summary-tags">
          <el-tag v-if="review.confident_wrong_count > 0" type="warning" effect="dark" size="small">
            自信但错 {{ review.confident_wrong_count }} 题
          </el-tag>
          <el-tag v-if="review.lucky_guess_count > 0" type="danger" effect="plain" size="small">
            蒙对 {{ review.lucky_guess_count }} 题
          </el-tag>
          <el-tag v-if="review.confident_wrong_count === 0 && review.lucky_guess_count === 0 && review.correct_count === review.total_count" type="success" size="small">
            全对，真棒！
          </el-tag>
        </div>
      </div>

      <!-- 重点区：蒙对 + 自信地错 -->
      <div v-if="focusItems.length > 0" class="section-title focus">
        <el-icon color="#e6a23c"><WarningFilled /></el-icon>
        需要重点看的题
      </div>
      <ReviewCard
        v-for="item in focusItems"
        :key="item.id"
        :item="item"
        :diagnosing="diagnosingId === item.id"
        :diagnosis="diagnoses[item.id]"
        @diagnose="loadDiagnosis(item)"
        @relearn="goExplanation"
        @repractice="rePractice"
      />

      <!-- 其余题目 -->
      <div v-if="normalItems.length > 0" class="section-title">
        <el-icon color="#909399"><List /></el-icon>
        其他题目
      </div>
      <ReviewCard
        v-for="item in normalItems"
        :key="item.id"
        :item="item"
        :diagnosing="diagnosingId === item.id"
        :diagnosis="diagnoses[item.id]"
        @diagnose="loadDiagnosis(item)"
        @relearn="goExplanation"
        @repractice="rePractice"
      />

      <!-- 定卡点启动闭环（定稿 §8.8） -->
      <div class="checkpoint-panel">
        <div class="section-title">定一个可验证卡点</div>
        <el-input
          v-model="checkpointStatement"
          type="textarea"
          :rows="2"
          maxlength="200"
          show-word-limit
          placeholder="例如：不会判断单复数；对+没底的那道是蒙的"
        />
        <div class="checkpoint-actions">
          <el-button type="success" :loading="startingLoop" @click="startCheckpointLoop">
            定卡点并启动闭环
          </el-button>
        </div>
      </div>

      <!-- 完成复盘 -->
      <div class="finish-bar">
        <el-button type="primary" size="large" :loading="finishing" @click="handleFinish">
          <el-icon><CircleCheck /></el-icon>
          完成复盘，返回英语乐园
        </el-button>
      </div>
    </template>

    <el-empty v-else-if="!loading" description="没有找到这次练习">
      <el-button type="primary" @click="router.push('/student/english')">返回英语乐园</el-button>
    </el-empty>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { WarningFilled, List, CircleCheck } from '@element-plus/icons-vue'
import {
  getPracticeReview,
  getQuestionDiagnosis,
  finishPracticeReview,
  createPracticeSession,
} from '@/api/practice'
import type { ReviewData, ReviewItem, DiagnosisContent } from '@/api/practice'
import ReviewCard from './components/PracticeReviewCard.vue'
import { createCheckpoint } from '@/api/learningLoops'

const route = useRoute()
const router = useRouter()
const sessionId = route.params.sessionId as string

const loading = ref(false)
const finishing = ref(false)
const startingLoop = ref(false)
const checkpointStatement = ref('')
const review = ref<ReviewData | null>(null)
const diagnoses = ref<Record<string, DiagnosisContent>>({})
const diagnosingId = ref('')

const focusItems = computed(() =>
  (review.value?.items || []).filter(i => i.signal !== 'normal')
)
const normalItems = computed(() =>
  (review.value?.items || []).filter(i => i.signal === 'normal')
)

async function loadDiagnosis(item: ReviewItem) {
  if (diagnoses.value[item.id] || diagnosingId.value) return
  diagnosingId.value = item.id
  try {
    const result = await getQuestionDiagnosis(sessionId, item.id)
    diagnoses.value[item.id] = result.content
  } catch (error: any) {
    console.error('Failed to load diagnosis:', error)
    ElMessage.error(error?.response?.data?.detail || 'AI诊断失败，请稍后重试')
  } finally {
    diagnosingId.value = ''
  }
}

function goExplanation(kpId: string) {
  router.push(`/explanations?kp=${kpId}`)
}

async function rePractice(kpId: string) {
  try {
    ElMessage.info('正在准备同知识点的新练习…')
    const result = await createPracticeSession([kpId], 5)
    router.push(`/student/english/practice/${result.session_id}`)
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '发起练习失败')
  }
}

async function startCheckpointLoop() {
  const stmt = checkpointStatement.value.trim()
  if (!stmt) {
    ElMessage.warning('请先写清一个可验证的卡点')
    return
  }
  startingLoop.value = true
  try {
    const focus = focusItems.value[0]
    await createCheckpoint({
      statement: stmt,
      knowledge_point_id: focus?.knowledge_point_id || undefined,
      subject: 'EN',
      checkpoint_type: 'concept',
      source: 'practice_review',
      source_ref: sessionId,
    })
    ElMessage.success('卡点已创建，闭环已启动')
    checkpointStatement.value = ''
    router.push({ name: 'StudentLearningLoops' })
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '创建卡点失败')
  } finally {
    startingLoop.value = false
  }
}

async function handleFinish() {
  finishing.value = true
  try {
    await finishPracticeReview(sessionId)
    ElMessage.success('复盘完成！')
    router.replace('/student/english')
  } catch (error) {
    console.error('Failed to finish review:', error)
    router.replace('/student/english')
  } finally {
    finishing.value = false
  }
}

async function loadReview() {
  loading.value = true
  try {
    review.value = await getPracticeReview(sessionId)
    // 已缓存过诊断的题，进入页面即可直接展示入口
  } catch (error) {
    console.error('Failed to load review:', error)
  } finally {
    loading.value = false
  }
}

onMounted(loadReview)
</script>

<style scoped>
.practice-review {
  max-width: 680px;
  margin: 0 auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.checkpoint-panel {
  background: var(--bg-secondary, #fafafa);
  border-radius: 12px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.checkpoint-actions {
  display: flex;
  justify-content: flex-end;
}

.summary-card {
  background: var(--color-primary);
  border-radius: 16px;
  padding: 24px;
  text-align: center;
  color: white;
}

.summary-title {
  font-size: 15px;
  opacity: 0.9;
  margin-bottom: 8px;
}

.summary-score .score-num {
  font-size: 44px;
  font-weight: bold;
}

.summary-score .score-total {
  font-size: 20px;
  opacity: 0.8;
}

.summary-tags {
  margin-top: 10px;
  display: flex;
  gap: 8px;
  justify-content: center;
  flex-wrap: wrap;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  margin-top: 6px;
}

.section-title.focus {
  color: #e6a23c;
}

.finish-bar {
  margin-top: 12px;
  text-align: center;
  padding-bottom: 20px;
}

.finish-bar .el-button {
  min-width: 240px;
}

@media (max-width: 768px) {
  .practice-review {
    padding: 12px;
  }

  .finish-bar .el-button {
    width: 100%;
    min-height: 46px;
  }
}
</style>
