<template>
  <div class="recommendation-page">
    <PageHeader
      title="练习推荐"
      description="围绕薄弱知识点，完成有针对性的练习"
    >
      <template #actions>
        <el-button plain @click="$router.push({ name: 'StudentExamRegion' })">升学考区</el-button>
        <el-button plain @click="$router.push({ name: 'StudentLearningLoops' })">学习闭环</el-button>
        <el-button plain @click="$router.push({ name: 'StudentLearningMethods' })">浏览学习方法</el-button>
      </template>
    </PageHeader>

    <PanelCard v-if="regionBanner" title="本考区主路径">
      <div class="region-banner">
        <div>
          <strong>{{ regionBanner.name }}</strong>
          <span class="muted"> · {{ regionBanner.year }}</span>
          <el-tag v-if="profileId" size="small" style="margin-left: 8px">{{ profileId }}</el-tag>
        </div>
        <p class="muted">
          推荐优先未关闭卡点，并按本考区范围过滤（未知考点仍可练，不默认当成全国必考）。
          已映射试点知识点约 {{ scopeHintCount }} 个。
        </p>
      </div>
    </PanelCard>

    <!-- Weak Knowledge Points (v2.0 假会优先) -->
    <PanelCard v-if="weakPoints.length > 0" title="薄弱知识点">
      <template #extra>
        <el-tag type="warning">智能诊断 · 假会优先</el-tag>
      </template>
      <div class="weak-points-grid">
        <div
          v-for="wp in weakPoints"
          :key="wp.knowledge_point_id"
          class="weak-point-item"
          :class="{ 'selected': selectedPoints.includes(wp.knowledge_point_id) }"
          @click="toggleKnowledgePoint(wp.knowledge_point_id)"
        >
          <div class="wp-name">
            {{ wp.knowledge_point_name }}
            <el-tag :type="getMasteryTagType(wp.status)" size="small" effect="dark">
              {{ getMasteryLabel(wp.status) }}
            </el-tag>
            <el-tag
              v-if="openCheckpointIds.includes(wp.knowledge_point_id)"
              type="success"
              size="small"
              effect="plain"
            >未关闭卡点</el-tag>
          </div>
          <div class="wp-reason">
            <el-icon><InfoFilled /></el-icon>
            {{ wp.reason }}
          </div>
          <div class="wp-priority">
            优先级: <el-progress
              :percentage="Math.min(wp.priority_score, 150) * 100 / 150"
              :color="getPriorityColor(wp.status)"
              :show-text="false"
              :stroke-width="6"
            />
          </div>
        </div>
      </div>
      <div class="action-bar">
        <el-button
          type="primary"
          @click="generatePracticeSet"
          :loading="practiceLoading"
          :disabled="selectedPoints.length === 0"
        >
          生成练习题 ({{ selectedPoints.length }}个知识点)
        </el-button>
        <el-button @click="selectedPoints = []">清空选择</el-button>
      </div>
    </PanelCard>

    <!-- Recommendations -->
    <PanelCard title="推荐题目">
      <template #extra>
        <div class="header-actions">
          <el-select v-model="difficultyFilter" placeholder="难度筛选" clearable style="width: 120px">
            <el-option label="全部" :value="''" />
            <el-option label="简单(1-2)" :value="'easy'" />
            <el-option label="中等(3)" :value="'medium'" />
            <el-option label="困难(4-5)" :value="'hard'" />
          </el-select>
          <el-button type="primary" @click="loadRecommendations" :loading="loading">
            刷新推荐
          </el-button>
        </div>
      </template>

      <div v-if="recommendations.length > 0" class="recommendations-list">
        <div
          v-for="(rec, index) in recommendations"
          :key="rec.id"
          class="recommendation-item"
        >
          <div class="rec-header">
            <span class="rec-index">{{ index + 1 }}</span>
            <el-tag :type="getQuestionTypeTag(rec.question_type)">
              {{ getQuestionTypeLabel(rec.question_type) }}
            </el-tag>
            <el-tag :type="getDifficultyTag(rec.difficulty)">
              难度: {{ rec.difficulty }}
            </el-tag>
            <span class="rec-subject">{{ rec.subject }}</span>
          </div>
          <div class="rec-reason" :class="'reason-' + rec.reason_type">
            <el-icon><InfoFilled /></el-icon>
            <el-tag :type="getMasteryTagType(rec.mastery_status)" size="small" effect="dark">
              {{ getMasteryLabel(rec.mastery_status) }}
            </el-tag>
            <span class="reason-text">{{ rec.reason }}</span>
            <span class="priority-info">优先级 {{ rec.priority_score }}</span>
          </div>
          <div class="rec-content">
            <div v-if="rec.content.text" class="question-text">
              {{ rec.content.text }}
            </div>
            <div v-if="rec.content.options" class="question-options">
              <div
                v-for="(opt, optIndex) in rec.content.options"
                :key="optIndex"
                class="option-item"
              >
                <span class="option-label">{{ ['A', 'B', 'C', 'D'][optIndex] }}.</span>
                <span>{{ opt }}</span>
              </div>
            </div>
          </div>
          <div class="rec-actions">
            <el-button type="primary" size="small" @click="startPractice(rec)">
              开始练习
            </el-button>
            <el-button size="small" @click="viewQuestion(rec)">
              查看详情
            </el-button>
          </div>
        </div>
      </div>
      <!-- P1-5：失败态与空态区分，均可重试/行动 -->
      <div v-else-if="!loading && loadError" class="load-error">
        <p>推荐加载失败，请稍后重试</p>
        <el-button type="primary" @click="loadRecommendations">重试</el-button>
      </div>
      <EmptyState v-else-if="!loading" title="暂无推荐题目" description="完成作业后，会根据学习情况推荐练习" action-label="去学习中心" @action="router.push('/portal')" />
    </PanelCard>

    <!-- Practice Set Dialog -->
    <el-dialog
      v-model="practiceDialogVisible"
      title="练习题目"
      width="700px"
      destroy-on-close
    >
      <div v-if="practiceQuestions.length > 0">
        <div class="practice-header">
          <span>共 {{ practiceQuestions.length }} 道题目</span>
        </div>
        <div class="practice-list">
          <div
            v-for="(q, index) in practiceQuestions"
            :key="q.id"
            class="practice-item"
          >
            <div class="practice-header">
              <span class="q-index">{{ index + 1 }}.</span>
              <el-tag size="small" :type="getQuestionTypeTag(q.question_type)">
                {{ getQuestionTypeLabel(q.question_type) }}
              </el-tag>
              <el-tag size="small" :type="getDifficultyTag(q.difficulty)">
                难度: {{ q.difficulty }}
              </el-tag>
              <span class="q-kp">{{ q.knowledge_point }}</span>
            </div>
            <div class="practice-content">
              <div v-if="q.content.text" class="question-text">
                {{ q.content.text }}
              </div>
            </div>
          </div>
        </div>
      </div>
      <EmptyState v-else title="没有找到可练习的题目" />
      <template #footer>
        <el-button @click="practiceDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- Question Detail Dialog -->
    <el-dialog
      v-model="questionDialogVisible"
      title="题目详情"
      width="600px"
    >
      <div v-if="currentQuestion" class="question-detail">
        <div class="detail-row">
          <span class="detail-label">题型:</span>
          <el-tag :type="getQuestionTypeTag(currentQuestion.question_type)">
            {{ getQuestionTypeLabel(currentQuestion.question_type) }}
          </el-tag>
        </div>
        <div class="detail-row">
          <span class="detail-label">难度:</span>
          <el-rate v-model="currentQuestion.difficulty" disabled />
        </div>
        <div class="detail-row">
          <span class="detail-label">题干:</span>
          <div class="detail-content">
            {{ currentQuestion.content?.text || '-' }}
          </div>
        </div>
        <div v-if="currentQuestion.content?.options" class="detail-row">
          <span class="detail-label">选项:</span>
          <div class="detail-options">
            <div
              v-for="(opt, idx) in currentQuestion.content.options"
              :key="idx"
            >
              {{ ['A', 'B', 'C', 'D'][idx] }}. {{ opt }}
            </div>
          </div>
        </div>
        <div class="detail-row">
          <span class="detail-label">推荐原因:</span>
          <div class="detail-content">{{ currentQuestion.reason }}</div>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { InfoFilled } from '@element-plus/icons-vue'
import {
  getRecommendations,
  getPracticeSet,
  type RecommendedQuestion,
  type WeakKnowledgePoint,
  type PracticeQuestion
} from '@/api/analytics'
import { getMyRegion, listScopeBindings } from '@/api/policy'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import EmptyState from '@/components/common/EmptyState.vue'

const router = useRouter()
const route = useRoute()
const loopKp = typeof route.query.kp === 'string' ? route.query.kp : ''

const loading = ref(false)
// P1-5：首屏加载失败标记（失败态 ≠ 空态）
const loadError = ref(false)
const practiceLoading = ref(false)
const recommendations = ref<RecommendedQuestion[]>([])
const weakPoints = ref<WeakKnowledgePoint[]>([])
const selectedPoints = ref<string[]>([])
const difficultyFilter = ref<string | null>('')
const profileId = ref<string | null>(null)
const openCheckpointIds = ref<string[]>([])
const regionBanner = ref<{ name: string; year: string } | null>(null)
const scopeHintCount = ref(0)

const practiceDialogVisible = ref(false)
const practiceQuestions = ref<PracticeQuestion[]>([])

const questionDialogVisible = ref(false)
const currentQuestion = ref<RecommendedQuestion | null>(null)

const loadRecommendations = async () => {
  loading.value = true
  loadError.value = false
  try {
    let minDiff: number | undefined
    let maxDiff: number | undefined

    if (difficultyFilter.value === 'easy') {
      minDiff = 1
      maxDiff = 2
    } else if (difficultyFilter.value === 'medium') {
      minDiff = 3
      maxDiff = 3
    } else if (difficultyFilter.value === 'hard') {
      minDiff = 4
      maxDiff = 5
    }

    const result = await getRecommendations(10, minDiff, maxDiff)
    recommendations.value = result.recommendations
    weakPoints.value = result.weak_knowledge_points
    profileId.value = result.profile_id || null
    openCheckpointIds.value = result.open_checkpoint_kp_ids || []
    loadError.value = false

    if (loopKp && !selectedPoints.value.includes(loopKp)) {
      selectedPoints.value = [loopKp, ...selectedPoints.value]
    }

    if (result.message) {
      ElMessage.info(result.message)
    }
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '加载推荐失败')
    loadError.value = true
  } finally {
    loading.value = false
  }
}

const toggleKnowledgePoint = (kpId: string) => {
  const index = selectedPoints.value.indexOf(kpId)
  if (index === -1) {
    selectedPoints.value.push(kpId)
  } else {
    selectedPoints.value.splice(index, 1)
  }
}

const generatePracticeSet = async () => {
  if (selectedPoints.value.length === 0) {
    ElMessage.warning('请先选择知识点')
    return
  }

  practiceLoading.value = true
  try {
    const result = await getPracticeSet(10, selectedPoints.value)
    practiceQuestions.value = result.questions
    practiceDialogVisible.value = true

    if (result.message) {
      ElMessage.info(result.message)
    }
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '生成练习题失败')
  } finally {
    practiceLoading.value = false
  }
}

const getQuestionTypeLabel = (type: string) => {
  const labels: Record<string, string> = {
    choice: '选择题',
    fill_blank: '填空题',
    short_answer: '简答题',
    essay: '论述题',
  }
  return labels[type] || type
}

const getQuestionTypeTag = (type: string) => {
  const tags: Record<string, 'primary' | 'success' | 'warning' | 'danger' | 'info'> = {
    choice: 'primary',
    fill_blank: 'success',
    short_answer: 'warning',
    essay: 'danger',
  }
  return tags[type] || 'info'
}

const getDifficultyTag = (difficulty: number) => {
  if (difficulty <= 2) return 'success'
  if (difficulty === 3) return 'warning'
  return 'danger'
}

// v2.0 掌握状态标签
const getMasteryLabel = (status: string) => {
  const labels: Record<string, string> = {
    false_mastery: '假会',
    fuzzy: '模糊',
    blank_prerequisite: '前置薄弱',
    mastered: '已掌握',
    weak_area: '薄弱',
  }
  return labels[status] || status
}

const getMasteryTagType = (status: string): 'danger' | 'warning' | 'info' | 'success' => {
  if (status === 'false_mastery') return 'danger'
  if (status === 'fuzzy') return 'warning'
  if (status === 'blank_prerequisite') return 'info'
  return 'success'
}

const getPriorityColor = (status: string) => {
  if (status === 'false_mastery') return 'var(--color-danger)'
  if (status === 'fuzzy') return 'var(--color-warning)'
  return 'var(--text-tertiary)'
}

const startPractice = (question: RecommendedQuestion) => {
  // For now, just show the question detail
  // In a full implementation, this would navigate to a practice page
  currentQuestion.value = question
  questionDialogVisible.value = true
}

const viewQuestion = (question: RecommendedQuestion) => {
  currentQuestion.value = question
  questionDialogVisible.value = true
}

async function loadRegionContext() {
  try {
    const mine = await getMyRegion()
    regionBanner.value = {
      name: mine.region?.name_zh || mine.region_id,
      year: mine.year_id,
    }
    const pid = mine.resolved_zhongkao?.profile_id
    if (pid) {
      const scope = await listScopeBindings({ profile_id: pid })
      scopeHintCount.value = scope.items?.length || 0
      if (!profileId.value) profileId.value = pid
    }
  } catch {
    regionBanner.value = null
  }
}

onMounted(() => {
  loadRecommendations()
  loadRegionContext()
})
</script>

<style scoped>

/* P1-5 失败态 */
.load-error {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 40px 0;
  color: var(--text-secondary);
}

.recommendation-page {
  padding: var(--spacing-5, 20px);
}

.region-banner .muted {
  color: var(--text-secondary);
  font-size: 13px;
}

.region-banner p {
  margin: 8px 0 0;
}

.header-actions {
  display: flex;
  gap: 10px;
  align-items: center;
}

.weak-points-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
  gap: 15px;
  margin-bottom: 20px;
}

.weak-point-item {
  padding: 15px;
  border: 2px solid var(--border-base, #e4e7ed);
  border-radius: var(--radius-md, 8px);
  cursor: pointer;
  transition: border-color 0.2s, background-color 0.2s;
}

.weak-point-item:hover {
  border-color: var(--color-primary);
  background-color: var(--bg-secondary, var(--bg-page));
}

.weak-point-item.selected {
  border-color: var(--color-primary);
  background-color: color-mix(in srgb, var(--color-primary) 6%, var(--bg-primary));
}

.wp-name {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 10px;
  color: var(--text-primary);
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.wp-reason {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  font-size: 12px;
  color: var(--text-secondary);
  margin-bottom: 8px;
  line-height: 1.4;
}

.wp-priority {
  font-size: 12px;
  color: var(--text-tertiary);
  display: flex;
  align-items: center;
  gap: 8px;
}

.wp-priority .el-progress {
  flex: 1;
}

.action-bar {
  display: flex;
  gap: 10px;
  justify-content: center;
  padding-top: 10px;
  border-top: 1px solid var(--border-light);
}

.recommendations-list {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.recommendation-item {
  padding: 15px;
  border: 1px solid var(--border-light);
  border-radius: var(--radius-md, 8px);
  transition: box-shadow 0.3s;
}

.recommendation-item:hover {
  box-shadow: var(--shadow-sm);
}

.rec-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.rec-index {
  width: 28px;
  height: 28px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--color-primary);
  color: var(--text-inverse, #fff);
  border-radius: 50%;
  font-weight: bold;
}

.rec-subject {
  margin-left: auto;
  color: var(--text-tertiary);
  font-size: 14px;
}

.rec-reason {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  padding: 8px 12px;
  border-radius: 6px;
  margin-bottom: 10px;
  flex-wrap: wrap;
}

.rec-reason.reason-false_mastery {
  background: var(--color-danger-light, #fef0f0);
  color: var(--color-danger);
}

.rec-reason.reason-fuzzy {
  background: var(--color-warning-light, #fdf6ec);
  color: var(--color-warning);
}

.rec-reason.reason-blank_prerequisite {
  background: var(--bg-secondary, var(--bg-page));
  color: var(--text-tertiary);
}

.rec-reason.reason-weak_area {
  background: var(--color-warning-light, #fdf6ec);
  color: var(--color-warning);
}

.reason-text {
  flex: 1;
  min-width: 200px;
}

.priority-info {
  margin-left: auto;
  font-size: 12px;
  opacity: 0.7;
}

.rec-content {
  padding: 10px 0;
}

.question-text {
  font-size: 15px;
  line-height: 1.6;
  color: var(--text-primary);
}

.question-options {
  margin-top: 10px;
}

.option-item {
  padding: 5px 0;
  font-size: 14px;
}

.option-label {
  font-weight: bold;
  margin-right: 8px;
}

.rec-actions {
  display: flex;
  gap: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--border-light);
}

.practice-header {
  margin-bottom: 15px;
  font-size: 14px;
  color: var(--text-secondary);
}

.practice-list {
  max-height: 500px;
  overflow-y: auto;
}

.practice-item {
  padding: 15px;
  border: 1px solid var(--border-light);
  border-radius: var(--radius-md, 8px);
  margin-bottom: 10px;
}

.practice-item .practice-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.q-index {
  font-weight: bold;
  color: var(--text-primary);
}

.q-kp {
  margin-left: auto;
  font-size: 12px;
  color: var(--text-tertiary);
}

.practice-content {
  font-size: 14px;
  color: var(--text-secondary);
}

.question-detail {
  padding: 10px 0;
}

.detail-row {
  margin-bottom: 15px;
}

.detail-label {
  font-weight: bold;
  color: var(--text-secondary);
  display: block;
  margin-bottom: 5px;
}

.detail-content {
  padding: 10px;
  background: var(--bg-secondary, var(--bg-page));
  border-radius: var(--radius-sm, 4px);
  line-height: 1.6;
}

.detail-options {
  padding: 10px;
  background: var(--bg-secondary, var(--bg-page));
  border-radius: var(--radius-sm, 4px);
  line-height: 1.8;
}

@media (max-width: 768px) {
  .recommendation-page {
    padding: 0;
  }
  .weak-points-grid { grid-template-columns: minmax(0, 1fr); gap: 10px; margin-bottom: 14px; }
  .weak-point-item { border-width: 1px; padding: 14px; border-radius: 12px; background: var(--bg-muted); }
  .wp-name { justify-content: space-between; font-size: 14px; gap: 6px; }
  .action-bar { flex-wrap: wrap; justify-content: flex-start; gap: 8px; }
  .action-bar .el-button { margin-left: 0; max-width: 100%; }
  .header-actions { width: 100%; flex-wrap: wrap; gap: 8px; }
  .header-actions :deep(.el-select) { flex: 1; min-width: 110px; }
  .recommendation-page :deep(.panel-card__header) { flex-wrap: wrap; }
  .recommendation-page :deep(.panel-card__extra) { max-width: 100%; }
  .recommendation-item { padding: 0 0 16px; border: 0; border-bottom: 1px solid var(--border-light); border-radius: 0; }
  .recommendation-item:last-child { border-bottom: 0; padding-bottom: 0; }
  .rec-header { gap: 6px; flex-wrap: wrap; }
  .rec-header .el-tag { font-size: 11px; }
  .rec-index { width: 24px; height: 24px; font-size: 12px; border-radius: 7px; }
  .rec-reason { padding: 10px; gap: 6px; font-size: 12px; line-height: 1.6; }
  .reason-text { min-width: 0; flex-basis: 100%; overflow-wrap: anywhere; }
  .priority-info { margin-left: 0; }
  .question-text { font-size: 15px; line-height: 1.8; overflow-wrap: anywhere; }
  .rec-actions { gap: 8px; }
  .rec-actions .el-button { flex: 1; min-height: 40px; margin-left: 0; }
  .practice-item .practice-header { flex-wrap: wrap; }
}
</style>
