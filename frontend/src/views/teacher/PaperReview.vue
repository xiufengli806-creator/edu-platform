<template>
  <div class="paper-review">
    <!-- 列表页 -->
    <template v-if="!selectedPaperId">
      <PageHeader title="试卷入库管理" description="识别试卷照片并校对入库">
        <template #actions>
          <el-radio-group v-model="filterStatus" size="small" @change="loadTeacherList">
            <el-radio-button label="">全部</el-radio-button>
            <el-radio-button label="pending">待处理</el-radio-button>
            <el-radio-button label="reviewed">待校对</el-radio-button>
            <el-radio-button label="completed">已完成</el-radio-button>
          </el-radio-group>
        </template>
      </PageHeader>

      <PanelCard>
        <div v-loading="listLoading" class="paper-list">
          <div
            v-for="paper in papers"
            :key="paper.id"
            class="paper-item"
            @click="goToReview(paper)"
          >
            <div class="paper-top">
              <span class="paper-title">{{ paper.title || '未命名试卷' }}</span>
              <el-tag :type="getStatusType(paper.ai_review_status)" size="small">
                {{ getStatusText(paper.ai_review_status) }}
              </el-tag>
            </div>
            <div class="paper-meta">
              <span>学生：{{ paper.student_name || '未知' }}</span>
              <span v-if="paper.subject">{{ getSubjectName(paper.subject) }}</span>
              <span>{{ formatTime(paper.created_at) }}</span>
              <el-tag v-if="paper.import_status === 'completed'" type="success" size="small">已入库</el-tag>
            </div>
            <div class="paper-photos" v-if="paper.photo_urls?.length">
              <el-image
                v-for="(url, idx) in paper.photo_urls.slice(0, 4)"
                :key="idx"
                :src="url"
                fit="cover"
                class="photo-thumb"
              />
            </div>
            <div class="paper-actions">
              <el-button
                v-if="paper.ai_review_status === 'pending'"
                type="primary"
                size="small"
                @click.stop="handleProcess(paper)"
                :loading="processingId === paper.id"
              >
                开始识别
              </el-button>
              <el-button
                v-if="paper.ai_review_status === 'reviewed'"
                type="warning"
                size="small"
                @click.stop="goToReview(paper)"
              >
                去校对
              </el-button>
              <el-button
                v-if="paper.ai_review_status === 'completed' && paper.import_status !== 'completed'"
                type="primary"
                size="small"
                @click.stop="goToReview(paper)"
              >
                查看
              </el-button>
            </div>
          </div>
          <el-empty v-if="!listLoading && papers.length === 0" description="暂无试卷" />
        </div>

        <el-pagination
          v-if="pagination.total > pagination.pageSize"
          v-model:current-page="pagination.page"
          :page-size="pagination.pageSize"
          :total="pagination.total"
          layout="total, prev, pager, next"
          @current-change="loadTeacherList"
          class="pagination"
        />
      </PanelCard>
    </template>

    <!-- 校对详情页 -->
    <div v-else class="review-detail">
      <div class="review-header">
        <span class="review-title">{{ reviewData?.title || '试卷校对' }}</span>
        <el-tag :type="getStatusType(reviewData?.ai_review_status || '')" size="small">
          {{ getStatusText(reviewData?.ai_review_status || '') }}
        </el-tag>
      </div>

      <div v-loading="reviewLoading" class="review-content">
        <!-- 左右分栏 -->
        <div class="split-view">
          <!-- 左侧：原始照片 -->
          <div class="left-panel">
            <h4>原始照片</h4>
            <div class="photo-gallery">
              <el-image
                v-for="(url, idx) in (reviewData?.photo_urls || [])"
                :key="idx"
                :src="url"
                fit="contain"
                class="full-photo"
                :preview-src-list="reviewData?.photo_urls || []"
              />
            </div>
          </div>

          <!-- 右侧：题目列表 -->
          <div class="right-panel">
            <h4>识别结果（可编辑）</h4>
            <div v-if="reviewData?.questions?.length" class="questions-editor">
              <div
                v-for="(q, idx) in reviewQuestions"
                :key="idx"
                class="question-card"
              >
                <div class="q-header">
                  <el-checkbox v-model="q.import_to_bank" label="入库" />
                  <el-tag size="small" type="info">第{{ q.question_number }}题</el-tag>
                  <el-select v-model="q.question_type" size="small" style="width: 100px">
                    <el-option label="选择题" value="choice" />
                    <el-option label="填空题" value="fill_blank" />
                    <el-option label="计算题" value="calculation" />
                    <el-option label="简答题" value="short_answer" />
                  </el-select>
                  <el-rate v-model="q.difficulty" :max="5" size="small" />
                </div>

                <div class="q-body">
                  <el-input
                    v-model="q.question_text"
                    type="textarea"
                    :rows="2"
                    placeholder="题干"
                    class="q-field"
                  />
                  <el-input
                    v-if="q.question_type === 'choice'"
                    v-model="q.options_text"
                    type="textarea"
                    :rows="2"
                    placeholder="选项（每行一个，如 A. xxx）"
                    class="q-field"
                  />
                  <el-input
                    v-model="q.answer"
                    placeholder="答案"
                    class="q-field"
                  />
                  <el-input
                    v-model="q.analysis"
                    type="textarea"
                    :rows="2"
                    placeholder="解析"
                    class="q-field"
                  />
                  <div class="q-kp">
                    <span class="kp-label">知识点：</span>
                    <el-tag
                      v-for="(kp, ki) in q.knowledge_points"
                      :key="ki"
                      closable
                      size="small"
                      @close="q.knowledge_points.splice(ki, 1)"
                    >
                      {{ kp }}
                    </el-tag>
                    <el-input
                      v-if="q._newKp !== undefined ? true : false"
                      v-model="q._newKp"
                      size="small"
                      style="width: 100px"
                      placeholder="添加"
                      @keyup.enter="addKp(q)"
                    />
                    <el-button v-else size="small" text @click="q._newKp = ''">+知识点</el-button>
                  </div>
                </div>
              </div>
            </div>
            <el-empty v-else description="暂无识别结果，请先点击'开始识别'" />

            <!-- 底部操作 -->
            <div class="review-actions" v-if="reviewData?.questions?.length">
              <div class="action-summary">
                共 {{ reviewQuestions.length }} 题，已选 {{ selectedCount }} 题入库
              </div>
              <el-button
                type="primary"
                size="large"
                :loading="importing"
                :disabled="selectedCount === 0"
                @click="handleImport"
              >
                确认入库（{{ selectedCount }}题）
              </el-button>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, onUnmounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { registerPageBack, unregisterPageBack } from '@/composables/usePageBack'
import { paperApi, type PaperSubmission, type AiQuestion } from '@/api/paperSubmission'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'

interface ReviewQuestionItem {
  question_number: number
  question_text: string
  question_type: string
  options: string[]
  options_text: string
  answer: string
  analysis: string
  difficulty: number
  knowledge_points: string[]
  import_to_bank: boolean
  _newKp?: string
}

const listLoading = ref(false)
const reviewLoading = ref(false)
const importing = ref(false)
const processingId = ref('')
const papers = ref<PaperSubmission[]>([])
const filterStatus = ref('')
const selectedPaperId = ref('')
const reviewData = ref<any>(null)
const reviewQuestions = ref<ReviewQuestionItem[]>([])

const pagination = reactive({
  page: 1,
  pageSize: 10,
  total: 0,
})

const selectedCount = computed(() => reviewQuestions.value.filter(q => q.import_to_bank).length)

function getStatusType(status: string): 'info' | 'warning' | 'success' | 'danger' {
  const map: Record<string, 'info' | 'warning' | 'success' | 'danger'> = {
    pending: 'info',
    processing: 'warning',
    reviewed: 'success',
    completed: 'success',
  }
  return map[status] || 'info'
}

function getStatusText(status: string): string {
  const map: Record<string, string> = {
    pending: '待处理',
    processing: '处理中',
    reviewed: '待校对',
    completed: '已完成',
  }
  return map[status] || status
}

function getSubjectName(code: string): string {
  const map: Record<string, string> = { MA: '数学', ZH: '语文', EN: '英语' }
  return map[code] || code
}

function formatTime(time: string | null): string {
  if (!time) return ''
  return new Date(time).toLocaleString('zh-CN', {
    month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
  })
}

async function loadTeacherList() {
  listLoading.value = true
  try {
    const res = await paperApi.getTeacherList(
      pagination.page,
      pagination.pageSize,
      filterStatus.value || undefined,
    )
    papers.value = res.items
    pagination.total = res.total
  } catch (e) {
    ElMessage.error('加载列表失败')
  } finally {
    listLoading.value = false
  }
}

async function handleProcess(paper: PaperSubmission) {
  processingId.value = paper.id
  try {
    await paperApi.processPaper(paper.id)
    ElMessage.success('识别完成')
    await loadTeacherList()
    // 自动进入校对
    goToReview(paper)
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '识别失败')
  } finally {
    processingId.value = ''
  }
}

async function goToReview(paper: PaperSubmission) {
  selectedPaperId.value = paper.id
  reviewLoading.value = true
  try {
    const data = await paperApi.getReviewData(paper.id)
    reviewData.value = data

    // 将 AI 结果转换为可编辑的题目列表
    const questions: ReviewQuestionItem[] = (data.questions || []).map((q: AiQuestion) => ({
      question_number: q.question_number,
      question_text: q.question_text || '',
      question_type: q.question_type || 'short_answer',
      options: q.options || [],
      options_text: (q.options || []).join('\n'),
      answer: q.ai_answer || '',
      analysis: q.ai_analysis || '',
      difficulty: q.difficulty || 3,
      knowledge_points: q.knowledge_points || [],
      import_to_bank: true,
    }))
    reviewQuestions.value = questions
  } catch (e) {
    ElMessage.error('加载校对数据失败')
  } finally {
    reviewLoading.value = false
  }
}

function backToList() {
  selectedPaperId.value = ''
  reviewData.value = null
  reviewQuestions.value = []
  loadTeacherList()
}

// 接管全局顶栏/物理返回键：校对详情视图先回列表，列表层走路由级后退
function handleBack(): boolean {
  if (selectedPaperId.value) {
    backToList()
    return true
  }
  return false
}

onMounted(() => registerPageBack(handleBack))
onUnmounted(() => unregisterPageBack(handleBack))

function addKp(q: ReviewQuestionItem) {
  if (q._newKp?.trim()) {
    q.knowledge_points.push(q._newKp.trim())
    q._newKp = ''
  }
}

async function handleImport() {
  if (selectedCount.value === 0) {
    ElMessage.warning('请至少选择一道题入库')
    return
  }

  try {
    await ElMessageBox.confirm(
      `确定将选中的 ${selectedCount.value} 道题导入题库吗？`,
      '确认入库',
    )
  } catch {
    return
  }

  importing.value = true
  try {
    const reviewedQuestions = reviewQuestions.value
      .filter(q => q.import_to_bank)
      .map(q => ({
        question_number: q.question_number,
        question_text: q.question_text,
        question_type: q.question_type,
        options: q.question_type === 'choice'
          ? q.options_text.split('\n').filter(Boolean)
          : q.options,
        answer: q.answer,
        analysis: q.analysis,
        difficulty: q.difficulty,
        knowledge_points: q.knowledge_points,
        import_to_bank: true,
      }))

    const result = await paperApi.importPaper(selectedPaperId.value, reviewedQuestions)
    ElMessage.success(`成功导入 ${result.import_result.imported_count} 道题`)
    backToList()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '入库失败')
  } finally {
    importing.value = false
  }
}

onMounted(() => {
  loadTeacherList()
})
</script>

<style scoped>
.paper-review {
  padding: var(--spacing-4);
}

.paper-list {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-3);
}

.paper-item {
  background: var(--bg-secondary);
  border-radius: var(--radius-lg);
  padding: 14px;
  border: 1px solid var(--border-light);
  cursor: pointer;
  transition: box-shadow 0.2s;
}

.paper-item:hover {
  box-shadow: var(--shadow-md);
}

.paper-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
}

.paper-title {
  font-weight: 600;
  font-size: 15px;
  color: var(--text-primary);
}

.paper-meta {
  display: flex;
  gap: var(--spacing-3);
  font-size: var(--font-size-xs);
  color: var(--text-tertiary);
  margin-bottom: var(--spacing-2);
}

.paper-photos {
  display: flex;
  gap: 6px;
  margin-bottom: var(--spacing-2);
}

.photo-thumb {
  width: 60px;
  height: 60px;
  border-radius: var(--radius-md);
}

.paper-actions {
  display: flex;
  gap: var(--spacing-2);
}

.pagination {
  margin-top: var(--spacing-4);
  justify-content: flex-end;
}

/* 校对详情页 */
.review-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.review-title {
  font-size: 16px;
  font-weight: 600;
  flex: 1;
}

.split-view {
  display: flex;
  gap: 16px;
  min-height: 500px;
}

.left-panel {
  flex: 0 0 40%;
  max-height: 70vh;
  overflow-y: auto;
  background: #f5f5f5;
  border-radius: 10px;
  padding: 12px;
}

.left-panel h4,
.right-panel h4 {
  margin: 0 0 12px 0;
  font-size: 14px;
  color: #666;
}

.photo-gallery {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.full-photo {
  width: 100%;
  border-radius: 8px;
}

.right-panel {
  flex: 1;
  overflow-y: auto;
  max-height: 70vh;
}

.questions-editor {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.question-card {
  border: 1px solid #e5e7eb;
  border-radius: 10px;
  padding: 12px;
  background: #fff;
}

.q-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
  flex-wrap: wrap;
}

.q-body {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.q-field {
  width: 100%;
}

.q-kp {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.kp-label {
  font-size: 12px;
  color: #999;
}

.review-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 20px;
  padding: 16px;
  background: #f8fafc;
  border-radius: 10px;
}

.action-summary {
  font-size: 14px;
  color: #666;
}

@media (max-width: 768px) {
  .paper-review {
    padding: 0;
  }

  .split-view {
    flex-direction: column;
  }

  .left-panel {
    flex: none;
    max-height: 300px;
  }
}
</style>
