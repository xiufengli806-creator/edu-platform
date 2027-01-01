<template>
  <div class="mistake-book-page">
    <PageHeader title="错题本" description="按分类复习错题" >
      <template #actions>
        <el-button plain @click="$router.push({ name: 'StudentLearningMethods', query: { q: '错题' } })">查看错题复盘方法</el-button>
      </template>
    </PageHeader>

    <div class="mistake-book">
      <!-- 左侧树形导航 -->
      <div class="left-sidebar">
        <CategoryTree
          :data="treeData"
          title="错题分类"
          @node-click="handleTreeNodeClick"
          @refresh="loadTreeData"
        />
      </div>

      <!-- 右侧内容区 -->
      <div class="right-content">
        <!-- 统计概览 -->
        <div class="stats-grid">
          <StatCard title="总错题" :value="statistics.total" tone="primary" />
          <StatCard title="已掌握" :value="statistics.mastered" tone="success" />
          <StatCard title="待掌握" :value="statistics.not_mastered" tone="warning" />
          <StatCard title="掌握率" :value="`${masteryRate}%`" tone="accent" />
        </div>

        <!-- 筛选 -->
        <PanelCard class="filter-card">
          <el-select v-model="filter.mastery_level" placeholder="掌握程度" clearable style="width: 150px">
            <el-option label="全部" :value="-1" />
            <el-option label="未掌握" :value="0" />
            <el-option label="初步掌握" :value="1" />
            <el-option label="基本掌握" :value="2" />
            <el-option label="熟练掌握" :value="3" />
          </el-select>
          <el-select v-model="sortMode" style="width: 170px; margin-left: 10px">
            <el-option label="按时间排序" value="time" />
            <el-option label="按认知优先级排序" value="priority" />
          </el-select>
          <el-button type="primary" style="margin-left: 10px" @click="loadMistakes">筛选</el-button>
        </PanelCard>

        <div v-if="selectedIds.length || sortedMistakes.some(canGroup)" class="group-actions">
          <span>已选 {{ selectedIds.length }} 道 Power Up 错题</span>
          <el-button size="small" :disabled="!selectedIds.length" @click="selectedIds = []">清空已选</el-button>
          <el-button type="primary" :disabled="!selectedIds.length" :loading="grouping" @click="createPaper(selectedIds)">
            组卷练习
          </el-button>
        </div>

        <!-- 错题列表 -->
        <PanelCard flush class="mistakes-card">
          <el-table :data="sortedMistakes" style="width: 100%" class="hide-on-mobile">
            <el-table-column v-if="sortedMistakes.some(canGroup)" label="选题" width="64">
              <template #default="{ row }">
                <el-checkbox v-if="canGroup(row)" :model-value="selectedIds.includes(row.id)"
                  :aria-label="`选入试卷：${getQuestionText(row.question_content)}`"
                  @change="toggleQuestion(row.id)" />
              </template>
            </el-table-column>
            <el-table-column label="题目" min-width="300">
              <template #default="{ row }">
                <div class="question-preview">
                  <el-tag size="small" :type="getQuestionTypeTag(row.question_type)">
                    {{ getQuestionTypeText(row.question_type) }}
                  </el-tag>
                  <span class="question-text">{{ getQuestionText(row.question_content) }}</span>
                </div>
              </template>
            </el-table-column>
            <el-table-column label="认知标记" width="150">
              <template #default="{ row }">
                <el-tag
                  v-if="row.entry_reason === 'lucky_guess'"
                  size="small"
                  type="warning"
                  effect="dark"
                >蒙对</el-tag>
                <el-tag
                  v-else-if="row.confidence === 'sure'"
                  size="small"
                  type="danger"
                  effect="dark"
                >自信但答错</el-tag>
                <el-tag
                  v-else-if="row.confidence === 'unsure'"
                  size="small"
                  type="warning"
                  effect="plain"
                >模糊</el-tag>
                <el-tag
                  v-else-if="row.confidence === 'unknown'"
                  size="small"
                  type="danger"
                  effect="plain"
                >不会</el-tag>
                <span v-else class="no-tag">-</span>
              </template>
            </el-table-column>
            <el-table-column label="错误答案" width="150">
              <template #default="{ row }">
                <span class="wrong-answer">{{ row.wrong_answer || '-' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="正确答案" width="150">
              <template #default="{ row }">
                <span class="correct-answer">{{ row.correct_answer || '-' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="掌握程度" width="120">
              <template #default="{ row }">
                <el-progress
                  :percentage="row.mastery_level * 20"
                  :color="getMasteryColor(row.mastery_level)"
                  :show-text="false"
                />
                <span class="mastery-text">{{ getMasteryText(row.mastery_level) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="复习次数" width="100">
              <template #default="{ row }">
                {{ row.review_count }}次
              </template>
            </el-table-column>
            <el-table-column label="操作" width="200" fixed="right">
              <template #default="{ row }">
                <el-button size="small" @click="viewDetail(row)">查看详情</el-button>
                <el-button size="small" type="primary" @click="practice(row)">练习</el-button>
              </template>
            </el-table-column>
          </el-table>

          <!-- 错题列表（移动端卡片） -->
          <div class="mobile-mistake-list show-on-mobile">
            <div v-for="row in sortedMistakes" :key="row.id" class="mobile-mistake-card">
              <div class="m-card-top">
                <el-checkbox v-if="canGroup(row)" :model-value="selectedIds.includes(row.id)"
                  :aria-label="`选入试卷：${getQuestionText(row.question_content)}`"
                  @change="toggleQuestion(row.id)" />
                <el-tag size="small" :type="getQuestionTypeTag(row.question_type)">
                  {{ getQuestionTypeText(row.question_type) }}
                </el-tag>
                <el-tag v-if="row.entry_reason === 'lucky_guess'" size="small" type="warning" effect="dark">蒙对</el-tag>
                <el-tag v-else-if="row.confidence === 'sure'" size="small" type="danger" effect="dark">自信但答错</el-tag>
                <el-tag v-else-if="row.confidence === 'unsure'" size="small" type="warning" effect="plain">模糊</el-tag>
                <el-tag v-else-if="row.confidence === 'unknown'" size="small" type="danger" effect="plain">不会</el-tag>
                <span class="m-review-count">复习{{ row.review_count }}次</span>
              </div>
              <div class="m-question-text">{{ getQuestionText(row.question_content) }}</div>
              <div class="m-answers">
                <span class="wrong-answer">错：{{ row.wrong_answer || '-' }}</span>
                <span class="correct-answer">对：{{ row.correct_answer || '-' }}</span>
              </div>
              <div class="m-mastery">
                <el-progress
                  :percentage="row.mastery_level * 20"
                  :color="getMasteryColor(row.mastery_level)"
                  :show-text="false"
                  style="flex: 1"
                />
                <span class="mastery-text">{{ getMasteryText(row.mastery_level) }}</span>
              </div>
              <div class="m-actions">
                <el-button size="small" @click="viewDetail(row)">查看详情</el-button>
                <el-button size="small" type="primary" @click="practice(row)">练习</el-button>
              </div>
            </div>
          </div>

          <EmptyState v-if="!loading && sortedMistakes.length === 0" title="暂无匹配的错题" description="可以调整分类或掌握程度，查看其他错题" />
          <div class="pagination">
            <el-pagination
              v-model:current-page="pagination.page"
              :page-size="pagination.pageSize"
              :total="pagination.total"
              layout="prev, pager, next"
              @current-change="loadMistakes"
            />
          </div>
        </PanelCard>

        <!-- 详情对话框 -->
        <el-dialog v-model="detailVisible" title="错题详情" width="600px">
          <div v-if="currentMistake" class="mistake-detail">
            <div class="question-content">
              <h4>题目内容</h4>
              <p>{{ getQuestionText(currentMistake.question_content) }}</p>
              <div v-if="currentMistake.question_content?.options" class="options">
                <p v-for="(opt, idx) in currentMistake.question_content.options" :key="idx">
                  {{ String.fromCharCode(65 + idx) }}. {{ opt }}
                </p>
              </div>
            </div>

            <div class="answer-section">
              <div class="wrong">
                <h4>你的错误答案</h4>
                <p>{{ currentMistake.wrong_answer }}</p>
              </div>
              <div class="correct">
                <h4>正确答案</h4>
                <p>{{ currentMistake.correct_answer }}</p>
              </div>
            </div>

            <div class="notes-section">
              <h4>笔记</h4>
              <el-input
                v-model="currentMistake.notes"
                type="textarea"
                :rows="3"
                placeholder="添加笔记..."
              />
              <el-button type="primary" size="small" style="margin-top: 10px" @click="saveNotes">
                保存笔记
              </el-button>
              <el-button type="success" size="small" style="margin-top: 10px; margin-left: 8px" @click="startClosedLoop">
                定卡点启动闭环
              </el-button>
            </div>

            <div class="similar-section" v-if="similarQuestions.length > 0">
              <h4>相似题目推荐</h4>
              <el-button
                v-for="q in similarQuestions"
                :key="q.id"
                size="small"
                style="margin-right: 10px"
                @click="practiceSimilar(q)"
              >
                {{ q.question_type }} - {{ q.difficulty }}星
              </el-button>
            </div>
          </div>
        </el-dialog>

        <!-- 练习对话框 -->
        <el-dialog v-model="practiceVisible" title="错题练习" width="500px">
          <div v-if="currentMistake" class="practice-section">
            <p class="practice-question">{{ getQuestionText(currentMistake.question_content) }}</p>

            <div v-if="currentMistake.question_type === 'choice'" class="practice-options">
              <el-radio-group v-model="practiceAnswer">
                <el-radio
                  v-for="(opt, idx) in currentMistake.question_content?.options"
                  :key="idx"
                  :label="String.fromCharCode(65 + idx)"
                >
                  {{ String.fromCharCode(65 + idx) }}. {{ opt }}
                </el-radio>
              </el-radio-group>
            </div>
            <div v-else class="practice-input">
              <el-input v-model="practiceAnswer" placeholder="请输入答案" />
            </div>

            <div class="practice-actions">
              <el-button @click="checkAnswer(false)">答错了</el-button>
              <el-button type="primary" @click="checkAnswer(true)">答对了</el-button>
            </div>
          </div>
        </el-dialog>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import EmptyState from '@/components/common/EmptyState.vue'
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import request from '@/utils/request'
import { ElMessage } from 'element-plus'
import CategoryTree, { type TreeNode } from '@/components/common/CategoryTree.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import StatCard from '@/components/common/StatCard.vue'
import {
  getMistakes,
  getMistakeStatistics,
  updateMistake,
  submitReview,
  getSimilarQuestions,
  type MistakeRecord,
  type MistakeStatistics as IMistakeStatistics,
  type SimilarQuestion,
} from '@/api/mistakes'
import { startLoopFromMistake } from '@/api/learningLoops'
import { useRouter } from 'vue-router'

const router = useRouter()

const route = useRoute()
const router = useRouter()
const selectedIds = ref<string[]>([])
const grouping = ref(false)
const mistakes = ref<MistakeRecord[]>([])

function canGroup(mistake: MistakeRecord) {
  return mistake.question_content?.source === 'power_up'
}

function toggleQuestion(id: string) {
  if (selectedIds.value.includes(id)) {
    selectedIds.value = selectedIds.value.filter(selected => selected !== id)
  } else if (selectedIds.value.length < 30) {
    selectedIds.value = [...selectedIds.value, id]
  } else {
    ElMessage.warning('一次最多选择 30 道错题')
  }
}

async function createPaper(ids: string[]) {
  if (!ids.length || grouping.value) return
  grouping.value = true
  try {
    const { data } = await request.post<{ session_id: string }>('/api/v1/power-up/mistake-sessions', {
      mistake_ids: ids,
    }, { silentErrors: true })
    await router.push({ path: '/student/english/power-up', query: { mistakeSession: data.session_id } })
  } catch {
    ElMessage.error('组卷失败，请刷新错题本后重试')
  } finally {
    grouping.value = false
  }
}
const statistics = ref<IMistakeStatistics>({
  total: 0,
  mastered: 0,
  not_mastered: 0,
  by_mastery: {},
  by_subject: {},
})

// 树形导航相关
const treeData = ref<TreeNode[]>([])
const currentTreeNode = ref<TreeNode | null>(null)

const filter = ref({
  subject: route.query.subject === 'EN' ? 'EN' : '',
  mastery_level: undefined as number | undefined,
  knowledge_point_id: '',
})

const pagination = ref({
  page: 1,
  pageSize: 10,
  total: 0,
})

const detailVisible = ref(false)
const practiceVisible = ref(false)
const currentMistake = ref<MistakeRecord | null>(null)
const similarQuestions = ref<SimilarQuestion[]>([])
const practiceAnswer = ref('')

const masteryRate = computed(() => {
  if (statistics.value.total === 0) return 0
  return Math.round((statistics.value.mastered / statistics.value.total) * 100)
})

// 排序模式: time=按时间, priority=按认知优先级
const sortMode = ref<'time' | 'priority'>('time')

// 认知优先级: 自信但答错 > 不会答错 > 模糊 > 蒙对 > 未标记
function cognitivePriority(m: MistakeRecord): number {
  if (m.entry_reason === 'lucky_guess') return 3
  if (m.confidence === 'sure') return 0      // 自信但答错（最危险）
  if (m.confidence === 'unknown') return 1   // 不会且答错
  if (m.confidence === 'unsure') return 2    // 模糊
  return 4                                    // 未标记
}

const sortedMistakes = computed(() => {
  if (sortMode.value === 'time') return mistakes.value
  return [...mistakes.value].sort((a, b) => cognitivePriority(a) - cognitivePriority(b))
})

function getQuestionTypeTag(type: string | null): 'primary' | 'success' | 'warning' | 'info' | 'danger' {
  const map: Record<string, 'primary' | 'success' | 'warning' | 'info' | 'danger'> = {
    choice: 'primary',
    fill_blank: 'success',
    short_answer: 'warning',
  }
  return map[type || ''] || 'info'
}

function getQuestionTypeText(type: string | null) {
  const map: Record<string, string> = {
    choice: '选择',
    fill_blank: '填空',
    short_answer: '简答',
    ordering: '组句',
  }
  return map[type || ''] || type || '未知'
}

function getQuestionText(content: Record<string, unknown> | null) {
  if (!content) return ''
  return typeof content.text === 'string' ? content.text : JSON.stringify(content)
}

function getMasteryColor(level: number) {
  const colors = ['#f56c6c', '#e6a23c', '#909399', '#67c23a', '#67c23a', '#67c23a']
  return colors[level] || '#909399'
}

function getMasteryText(level: number) {
  const texts = ['未掌握', '初步', '基本', '熟练', '精通', '精通']
  return texts[level] || '未知'
}

async function loadStatistics() {
  try {
    statistics.value = await getMistakeStatistics()
  } catch (error) {
    console.error('Failed to load statistics:', error)
  }
}

const loading = ref(true)

async function loadMistakes() {
  loading.value = true
  try {
    const result = await getMistakes({
      subject: filter.value.subject || undefined,
      mastery_level: filter.value.mastery_level,
      page: pagination.value.page,
      page_size: pagination.value.pageSize,
    })
    mistakes.value = result.items
    pagination.value.total = result.total
  } catch (error) {
    console.error('Failed to load mistakes:', error)
    ElMessage.error('加载错题失败')
  } finally {
    loading.value = false
  }
}

// 加载树形导航数据
async function loadTreeData() {
  try {
    // 根据统计数据构建树形结构
    const bySubject = statistics.value.by_subject || {}
    
    const subjects: TreeNode[] = [
      { id: 'all', label: '全部错题', stats: statistics.value.total },
    ]
    
    // 按学科分组
    for (const [subject, count] of Object.entries(bySubject)) {
      subjects.push({
        id: `subject-${subject}`,
        label: subject === 'EN' ? '英语' : subject,
        stats: count,
        subject: subject,
      })
    }
    
    treeData.value = subjects
  } catch (error) {
    console.error('加载树形数据失败:', error)
  }
}

// 处理树节点点击
function handleTreeNodeClick(node: TreeNode) {
  currentTreeNode.value = node
  
  if (node.id === 'all') {
    filter.value.subject = ''
  } else if (node.subject) {
    filter.value.subject = node.subject
  }
  
  pagination.value.page = 1
  loadMistakes()
}

async function viewDetail(mistake: MistakeRecord) {
  currentMistake.value = mistake
  detailVisible.value = true
  
  // Load similar questions
  try {
    similarQuestions.value = await getSimilarQuestions(mistake.id, 5)
  } catch (error) {
    similarQuestions.value = []
  }
}

async function saveNotes() {
  if (!currentMistake.value) return
  try {
    await updateMistake(currentMistake.value.id, currentMistake.value.notes || '')
    ElMessage.success('笔记已保存')
  } catch (error) {
    ElMessage.error('保存失败')
  }
}

function practice(mistake: MistakeRecord) {
  if (canGroup(mistake)) return createPaper([mistake.id])
  currentMistake.value = mistake
  practiceAnswer.value = ''
  practiceVisible.value = true
}

async function checkAnswer(isCorrect: boolean) {
  if (!currentMistake.value) return
  try {
    await submitReview(currentMistake.value.id, isCorrect)
    ElMessage.success(isCorrect ? '太棒了！继续保持！' : '加油，多练习几次！')
    practiceVisible.value = false
    loadMistakes()
    loadStatistics()
  } catch (error) {
    ElMessage.error('提交失败')
  }
}

function practiceSimilar(_question: SimilarQuestion) {
  ElMessage.info('可先用「定卡点启动闭环」对准练习；单题跳转仍在完善')
}

async function startClosedLoop() {
  if (!currentMistake.value) return
  const m = currentMistake.value
  const stmt =
    (m.notes && m.notes.trim())
    || `错题复盘：${getQuestionText(m.question_content).slice(0, 80)}`
  try {
    await startLoopFromMistake(m.id, {
      statement: stmt,
      knowledge_point_id: (m as any).knowledge_point_id || undefined,
      subject: m.subject || undefined,
      checkpoint_type: 'concept',
      source: 'mistake',
      source_ref: m.id,
    })
    ElMessage.success('已创建卡点并启动闭环')
    detailVisible.value = false
    router.push({ name: 'StudentLearningLoops' }).catch(() => {
      router.push('/student/learning-loops')
    })
  } catch {
    ElMessage.error('启动闭环失败')
  }
}

onMounted(async () => {
  await loadStatistics()
  await loadTreeData()
  loadMistakes()
})
</script>

<style scoped>
.mistake-book-page {
  padding: var(--spacing-5, 20px);
}

.mistake-book {
  display: flex;
  height: calc(100vh - 180px);
  gap: var(--spacing-4, 16px);
}

.left-sidebar {
  width: 220px;
  flex-shrink: 0;
  border-radius: var(--radius-md, 8px);
  overflow: hidden;
}

.right-content {
  flex: 1;
  min-width: 0;
  overflow-y: auto;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: var(--spacing-4, 16px);
  margin-bottom: var(--spacing-4, 16px);
}

.group-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 12px; }
.group-actions .el-button { margin-left: 0; }

.filter-card {
  margin-bottom: var(--spacing-4, 16px);
}

.mistakes-card {
  margin-bottom: var(--spacing-4, 16px);
}

.question-preview {
  display: flex;
  align-items: center;
  gap: 10px;
}

.question-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.wrong-answer {
  color: var(--color-danger);
}

.correct-answer {
  color: var(--color-success);
}

.mastery-text {
  font-size: 12px;
  color: var(--text-secondary);
}

.pagination {
  margin-top: 20px;
  padding: 0 18px 16px;
  display: flex;
  justify-content: center;
}

.mistake-detail h4 {
  margin: 15px 0 10px 0;
  color: var(--text-primary);
}

.answer-section {
  display: flex;
  gap: 30px;
  margin: 20px 0;
}

.answer-section .wrong {
  flex: 1;
  padding: 15px;
  background: var(--color-danger-light, #fef0f0);
  border-radius: 6px;
}

.answer-section .correct {
  flex: 1;
  padding: 15px;
  background: var(--color-success-light, #f0f9eb);
  border-radius: 6px;
}

.practice-section {
  text-align: center;
}

.practice-question {
  font-size: 16px;
  margin-bottom: 20px;
}

.practice-options {
  text-align: left;
  margin-bottom: 20px;
}

.practice-actions {
  display: flex;
  justify-content: center;
  gap: 20px;
  margin-top: 20px;
}

@media (max-width: 768px) {
  .mistake-book-page {
    padding: 0;
  }

  .mistake-book {
    flex-direction: column;
    height: auto;
    gap: 12px;
  }

  .left-sidebar {
    width: 100%;
    max-height: 200px;
  }

  .stats-grid {
    grid-template-columns: repeat(2, 1fr);
    gap: 12px;
  }

  .filter-card :deep(.panel-card__body) {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  .filter-card :deep(.el-select) {
    flex: 1;
    min-width: 130px;
    margin-left: 0 !important;
  }

  .filter-card .el-button {
    margin-left: 0 !important;
  }
}

.mobile-mistake-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 12px;
}

.mobile-mistake-card {
  background: var(--bg-secondary, var(--bg-page));
  border-radius: var(--radius-lg, 12px);
  padding: 14px;
}

.m-card-top {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}

.m-review-count {
  margin-left: auto;
  font-size: 12px;
  color: var(--text-tertiary);
}

.m-question-text {
  font-size: 14px;
  color: var(--text-primary);
  line-height: 1.5;
  margin-bottom: 8px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.m-answers {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 13px;
  margin-bottom: 8px;
}

.m-mastery {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.m-actions {
  display: flex;
  gap: 8px;
}

.m-actions .el-button {
  flex: 1;
}

@media (max-width: 768px) {
  .stats-grid { gap: 10px; }
  .mistakes-card { background: transparent; border: 0; box-shadow: none; }
  .mobile-mistake-list { padding: 0; gap: 12px; }
  .mobile-mistake-card { padding: 16px; border: 1px solid var(--border-light); border-radius: var(--mobile-card-radius); background: var(--bg-primary); }
  .m-question-text { margin: 12px 0; font-size: 15px; line-height: 1.7; -webkit-line-clamp: 3; overflow-wrap: anywhere; }
  .m-answers { padding: 10px 12px; border-radius: 10px; background: var(--bg-muted); gap: 6px; overflow-wrap: anywhere; }
  .m-mastery { padding: 4px 0; }
  .m-actions { border-top: 1px solid var(--border-light); padding-top: 12px; }
  .m-actions .el-button { min-height: var(--touch-target); margin-left: 0; }
  .filter-card .el-button { width: 100%; }
}
</style>
