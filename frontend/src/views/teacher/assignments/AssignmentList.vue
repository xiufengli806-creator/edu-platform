<template>
  <div class="assignment-list">
    <PageHeader title="作业管理" description="布置、发布与跟进班级作业">
      <template #actions>
        <el-button type="warning" @click="router.push('/teacher/paper-review')">
          <el-icon><Camera /></el-icon>
          试卷入库
        </el-button>
        <el-button type="primary" @click="showCreateDialog">
          <el-icon><Plus /></el-icon>
          新建作业
        </el-button>
      </template>
    </PageHeader>

    <PanelCard flat>
      <FilterBar :loading="loading" @search="searchAssignments" @reset="resetFilters">
      <el-form :inline="true" class="search-form">
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部状态" clearable>
            <el-option label="草稿" value="draft" />
            <el-option label="已发布" value="published" />
            <el-option label="已结束" value="closed" />
          </el-select>
        </el-form-item>
        <el-form-item label="班级">
          <el-select v-model="filters.class_id" placeholder="全部班级" clearable>
            <el-option v-for="c in classes" :key="c.id" :label="c.name" :value="c.id" />
          </el-select>
        </el-form-item>
      </el-form>
      </FilterBar>
    </PanelCard>

    <PanelCard flat flush aria-label="作业列表">
      <div v-loading="loading" class="list-state-shell">
      <EmptyState
        v-if="!loading && loadError"
        variant="error"
        :description="loadError"
        action-label="重新加载"
        @action="loadAssignments"
      />
      <EmptyState
        v-else-if="!loading && assignments.length === 0"
        :variant="hasActiveFilters ? 'search' : 'empty'"
        :title="hasActiveFilters ? '没有匹配的作业' : '还没有作业'"
        :description="hasActiveFilters ? '请调整班级或状态筛选后再试。' : '新建作业后，可在这里发布并跟进学生完成情况。'"
        :action-label="hasActiveFilters ? '清除筛选' : '新建作业'"
        @action="hasActiveFilters ? resetFilters() : showCreateDialog()"
      />
      <el-table v-else-if="assignments.length > 0" :data="assignments" stripe>
        <el-table-column prop="title" label="作业名称" min-width="200" />
        <el-table-column label="试卷" width="150">
          <template #default="{ row }">{{ row.exam_title || '—' }}</template>
        </el-table-column>
        <el-table-column label="班级" width="120">
          <template #default="{ row }">{{ row.class_name || '—' }}</template>
        </el-table-column>
        <el-table-column label="提交情况" width="120">
          <template #default="{ row }">
            {{ row.submitted_count }}/{{ row.student_count }}
          </template>
        </el-table-column>
        <el-table-column prop="due_time" label="截止时间" width="160">
          <template #default="{ row }">
            {{ row.due_time ? formatDate(row.due_time) : '—' }}
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="getStatusTagType(row.status)">
              {{ getStatusName(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <!-- P1-3：主操作（查看）+ 更多菜单；结束/删除等不可逆操作固定 danger 语义并置底 -->
            <el-button type="primary" link @click="viewAssignment(row)">查看</el-button>
            <el-button type="primary" link @click="openEssayReviews(row.id)">批阅作品与表现记录</el-button>
            <el-dropdown trigger="click" class="row-more">
              <el-button link><el-icon><MoreFilled /></el-icon></el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item v-if="row.status === 'draft'" @click="publishAssignment(row)">发布</el-dropdown-item>
                  <el-dropdown-item @click="viewStatistics(row)">统计</el-dropdown-item>
                  <el-dropdown-item v-if="row.status === 'published'" @click="exportSheet(row)">导出作业单</el-dropdown-item>
                  <el-dropdown-item v-if="row.status === 'published'" @click="viewClassReport(row)">班级报告</el-dropdown-item>
                  <el-dropdown-item v-if="row.status === 'published'" divided class="danger-item" @click="closeAssignment(row)">结束</el-dropdown-item>
                  <el-dropdown-item v-if="row.status === 'draft'" divided class="danger-item" @click="deleteAssignment(row)">删除</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        v-if="assignments.length > 0"
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.pageSize"
        :total="pagination.total"
        :page-sizes="[10, 20, 50, 100]"
        layout="total, sizes, prev, pager, next"
        @size-change="loadAssignments"
        @current-change="loadAssignments"
        class="pagination"
      />
      </div>
    </PanelCard>

    <!-- 新建作业对话框 -->
    <el-dialog v-model="createDialogVisible" title="新建作业" width="600px">
      <el-form :model="formData" :rules="rules" ref="formRef" label-width="100px">
        <el-form-item label="作业名称" prop="title">
          <el-input v-model="formData.title" placeholder="请输入作业名称" />
        </el-form-item>
        <el-form-item label="选择试卷" prop="exam_id">
          <el-select v-model="formData.exam_id" placeholder="选择试卷" style="width: 100%">
            <el-option v-for="e in exams" :key="e.id" :label="e.title" :value="e.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="选择班级" prop="class_id">
          <el-select v-model="formData.class_id" placeholder="选择班级" style="width: 100%">
            <el-option v-for="c in classes" :key="c.id" :label="c.name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="截止时间">
          <el-date-picker
            v-model="formData.due_time"
            type="datetime"
            placeholder="选择截止时间"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="及格分数">
          <el-input-number v-model="formData.passing_score" :min="0" :max="100" />
        </el-form-item>
        <el-form-item label="允许迟交">
          <el-switch v-model="allowLate" />
        </el-form-item>
        <el-form-item label="作业描述">
          <el-input v-model="formData.description" type="textarea" :rows="3" placeholder="作业说明（可选）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitCreate" :loading="submitting">创建</el-button>
      </template>
    </el-dialog>

    <!-- 查看作业对话框 -->
    <el-dialog v-model="viewDialogVisible" :title="viewingAssignment?.title" width="800px">
      <div v-if="viewingAssignment" class="assignment-preview">
        <div class="assignment-info">
          <p><strong>试卷:</strong> {{ viewingAssignment.exam?.title }}</p>
          <p><strong>班级:</strong> {{ viewingAssignment.class_info?.name }}</p>
          <p><strong>总分:</strong> {{ viewingAssignment.total_score }}分</p>
          <p><strong>及格分:</strong> {{ viewingAssignment.passing_score }}分</p>
          <p><strong>截止时间:</strong> {{ viewingAssignment.due_time ? formatDate(viewingAssignment.due_time) : '未设置' }}</p>
        </div>
        <el-divider />
        <h4>题目列表</h4>
        <div class="questions">
          <div v-for="q in viewingAssignment.exam?.questions" :key="q.id" class="question-block">
            <p class="question-title">
              {{ q.order_num }}. ({{ q.score }}分) {{ q.content.text }}
            </p>
            <div v-if="q.question_type === 'choice'" class="options">
              <p v-for="(opt, i) in q.content.options" :key="i">
                {{ String.fromCharCode(65 + i) }}. {{ stripOptionPrefix(opt) }}
              </p>
            </div>
          </div>
        </div>
      </div>
      <template #footer>
        <el-button @click="viewDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- 统计对话框 -->
    <el-dialog v-model="statisticsDialogVisible" title="作业统计" width="700px">
      <div v-if="statistics" class="statistics">
        <el-row :gutter="20">
          <el-col :span="6">
            <el-statistic title="学生总数" :value="statistics.total_students" />
          </el-col>
          <el-col :span="6">
            <el-statistic title="已提交" :value="statistics.submitted_count" />
          </el-col>
          <el-col :span="6">
            <el-statistic title="已批改" :value="statistics.graded_count" />
          </el-col>
          <el-col :span="6">
            <el-statistic title="提交率" :value="statistics.submission_rate" suffix="%" />
          </el-col>
        </el-row>
        <el-divider />
        <h4>学生提交状态</h4>
        <el-table :data="students" max-height="300">
          <el-table-column prop="name" label="姓名" width="120" />
          <el-table-column prop="student_number" label="学号" width="120" />
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="getSubmissionStatusType(row.status)">
                {{ getSubmissionStatusName(row.status) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="score" label="得分" width="100">
            <template #default="{ row }">
              {{ row.score ?? '-' }}
            </template>
          </el-table-column>
          <el-table-column prop="submitted_at" label="提交时间">
            <template #default="{ row }">
              {{ row.submitted_at ? formatDate(row.submitted_at) : '-' }}
            </template>
          </el-table-column>
        </el-table>
      </div>
      <template #footer>
        <el-button @click="statisticsDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>
    <el-dialog v-model="essayDialogVisible" title="批阅作品与表现记录" width="min(640px, 95vw)" :close-on-click-modal="false">
      <div v-loading="essayLoading">
        <el-empty v-if="!essayLoading && !essayReviews.length" description="暂无可批阅的单项表现任务" />
        <el-form v-for="item in essayReviews" :key="item.id" label-position="top">
          <h3>{{ item.student_name }}</h3>
          <p style="white-space: pre-wrap">{{ item.answer }}</p>
          <OralRecording v-if="item.oral_recording_enabled" :submission-id="item.id" />
            <SubmissionArtifact v-if="item.artifact_attachment_enabled" :submission-id="item.id" />
          <p v-if="item.feedback" style="white-space: pre-wrap">{{ item.feedback }}</p>
          <template v-if="item.revision">
            <h4>学生修改稿</h4>
            <p style="white-space: pre-wrap">{{ item.revision.text }}</p>
            <OralRecording v-if="item.oral_recording_enabled" :submission-id="item.id" revision />
            <SubmissionArtifact v-if="item.artifact_attachment_enabled" :submission-id="item.id" revision />
            <p v-if="item.revision.feedback" style="white-space: pre-wrap">{{ item.revision.feedback }}</p>
          </template>
          <div v-if="item.criteria.length">
            <h4>评价标准</h4>
            <ul>
              <li v-for="criterion in item.criteria.filter(c => item.revision || c.id !== 'revision')" :key="criterion.id">
                <strong>{{ criterion.label }}</strong>
                <p>{{ criterion.look_for }}</p>
              </li>
            </ul>
          </div>
          <el-form-item :label="item.revision ? '修改稿片段' : '原文片段'">
            <el-input v-model="essayDrafts[item.id].excerpt" maxlength="1000" />
          </el-form-item>
          <el-form-item label="修改意见">
            <el-input v-model="essayDrafts[item.id].comment" type="textarea" maxlength="2000" />
          </el-form-item>
          <el-button type="primary" :loading="savingEssayId === item.id"
            :disabled="!!savingEssayId || !essayDrafts[item.id].excerpt.trim() || !essayDrafts[item.id].comment.trim()"
            @click="submitEssayReview(item)">{{ item.revision ? '保存复评' : '保存反馈' }}</el-button>
          <el-divider />
        </el-form>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import OralRecording from '@/components/assignments/OralRecording.vue'
import SubmissionArtifact from '@/components/assignments/SubmissionArtifact.vue'
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { Plus, Camera, MoreFilled } from '@element-plus/icons-vue'
import { assignmentsApi, type Assignment, type AssignmentDetail, type AssignmentStatistics, type StudentSubmissionStatus } from '@/api/assignments'
import { listEssayReviews, saveEssayFeedback, type EssayReview } from '@/api/submissions'
import { homeworkApi } from '@/api/homework'
import { examsApi, type Exam } from '@/api/exams'
import { classesApi, type ClassInfo } from '@/api/classes'
import { useRouter } from 'vue-router'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import FilterBar from '@/components/common/FilterBar.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import { confirmAction } from '@/composables/useConfirmAction'

const router = useRouter()

const essayDialogVisible = ref(false)
const essayLoading = ref(false)
const essayReviews = ref<EssayReview[]>([])
const essayDrafts = reactive<Record<string, { excerpt: string; comment: string }>>({})
const savingEssayId = ref('')

async function openEssayReviews(assignmentId: string) {
  if (essayLoading.value || savingEssayId.value) return
  essayLoading.value = true
  essayReviews.value = []
  essayDialogVisible.value = true
  try {
    const rows = await listEssayReviews(assignmentId)
    for (const row of rows) essayDrafts[row.id] = { excerpt: '', comment: '' }
    essayReviews.value = rows
  } catch {
    ElMessage.error('加载表现任务失败')
  } finally {
    essayLoading.value = false
  }
}

async function submitEssayReview(item: EssayReview) {
  const { excerpt, comment } = essayDrafts[item.id]
  if (!(item.revision?.text ?? item.answer).includes(excerpt.trim())) {
    ElMessage.warning('请引用学生提交的原文')
    return
  }
  savingEssayId.value = item.id
  try {
    const result = await saveEssayFeedback(item.id, excerpt, comment, !!item.revision)
    if (item.revision) item.revision.feedback = result.teacher_comment
    else item.feedback = result.teacher_comment
    essayDrafts[item.id] = { excerpt: '', comment: '' }
    ElMessage.success('反馈已保存')
  } catch {
    ElMessage.error('保存反馈失败')
  } finally {
    savingEssayId.value = ''
  }
}


const loading = ref(false)
const loadError = ref('')
const assignments = ref<Assignment[]>([])
const exams = ref<Exam[]>([])
const classes = ref<ClassInfo[]>([])

const filters = reactive({
  status: '',
  class_id: '',
})

const pagination = reactive({
  page: 1,
  pageSize: 10,
  total: 0,
})

const hasActiveFilters = computed(() => Boolean(filters.status || filters.class_id))

const createDialogVisible = ref(false)
const viewDialogVisible = ref(false)
const statisticsDialogVisible = ref(false)
const submitting = ref(false)
const formRef = ref()

const viewingAssignment = ref<AssignmentDetail | null>(null)
const statistics = ref<AssignmentStatistics | null>(null)
const students = ref<StudentSubmissionStatus[]>([])

const allowLate = ref(false)

const defaultFormData = () => ({
  title: '',
  description: '',
  exam_id: '',
  class_id: '',
  due_time: null as Date | null,
  passing_score: 60,
  allow_late_submission: 0,
})

const formData = reactive(defaultFormData())

const rules = {
  title: [{ required: true, message: '请输入作业名称', trigger: 'blur' }],
  exam_id: [{ required: true, message: '请选择试卷', trigger: 'change' }],
  class_id: [{ required: true, message: '请选择班级', trigger: 'change' }],
}

const getStatusName = (status: string) => {
  const map: Record<string, string> = {
    draft: '草稿',
    published: '已发布',
    closed: '已结束',
  }
  return map[status] || status
}

// 去除选项中已有的A./B.前缀，避免与UI生成的前缀重复
const stripOptionPrefix = (option: string): string => {
  if (!option) return ''
  const match = option.match(/^[A-Za-z][.、.\s]\s*(.+)$/)
  return match ? match[1] : option
}

const getStatusTagType = (status: string): 'info' | 'success' | 'warning' | 'danger' => {
  const map: Record<string, 'info' | 'success' | 'warning' | 'danger'> = {
    draft: 'info',
    published: 'success',
    closed: 'warning',
  }
  return map[status] || 'info'
}

const getSubmissionStatusName = (status: string) => {
  const map: Record<string, string> = {
    not_submitted: '未提交',
    submitted: '已提交',
    graded: '已批改',
  }
  return map[status] || status
}

const getSubmissionStatusType = (status: string): 'info' | 'warning' | 'success' => {
  const map: Record<string, 'info' | 'warning' | 'success'> = {
    not_submitted: 'info',
    submitted: 'warning',
    graded: 'success',
  }
  return map[status] || 'info'
}

const formatDate = (dateStr: string) => {
  return new Date(dateStr).toLocaleString('zh-CN')
}

const loadAssignments = async () => {
  loading.value = true
  loadError.value = ''
  try {
    const res = await assignmentsApi.getList({
      page: pagination.page,
      page_size: pagination.pageSize,
      status: filters.status || undefined,
      class_id: filters.class_id || undefined,
    })
    assignments.value = res.items
    pagination.total = res.total
  } catch (error) {
    loadError.value = '暂时无法获取作业列表，请稍后重试。'
  } finally {
    loading.value = false
  }
}

const searchAssignments = () => {
  pagination.page = 1
  loadAssignments()
}

const resetFilters = () => {
  filters.status = ''
  filters.class_id = ''
  pagination.page = 1
  loadAssignments()
}

const loadExams = async () => {
  try {
    const res = await examsApi.getList({ page_size: 100 })
    exams.value = res.items
  } catch (error) {
    console.error('加载试卷失败', error)
  }
}

const loadClasses = async () => {
  try {
    const res = await classesApi.getList({ page_size: 100 })
    classes.value = res.items
  } catch (error) {
    console.error('加载班级失败', error)
  }
}

const showCreateDialog = () => {
  Object.assign(formData, defaultFormData())
  allowLate.value = false
  createDialogVisible.value = true
}

const submitCreate = async () => {
  await formRef.value.validate()
  submitting.value = true
  try {
    await assignmentsApi.create({
      title: formData.title,
      description: formData.description || undefined,
      exam_id: formData.exam_id,
      class_id: formData.class_id,
      due_time: formData.due_time?.toISOString() || undefined,
      passing_score: formData.passing_score,
      allow_late_submission: allowLate.value ? 1 : 0,
    })
    ElMessage.success('已创建作业')
    createDialogVisible.value = false
    loadAssignments()
  } catch (error) {
    ElMessage.error('创建失败')
  } finally {
    submitting.value = false
  }
}

const viewAssignment = async (assignment: Assignment) => {
  try {
    viewingAssignment.value = await assignmentsApi.getById(assignment.id)
    viewDialogVisible.value = true
  } catch (error) {
    ElMessage.error('加载作业详情失败')
  }
}

const viewStatistics = async (assignment: Assignment) => {
  try {
    statistics.value = await assignmentsApi.getStatistics(assignment.id)
    const res = await assignmentsApi.getStudents(assignment.id)
    students.value = res.items
    statisticsDialogVisible.value = true
  } catch (error) {
    ElMessage.error('加载统计数据失败')
  }
}

const publishAssignment = async (assignment: Assignment) => {
  try {
    await confirmAction({
      title: '发布作业',
      message: `发布“${assignment.title}”后，班级学生将立即看到并可以开始作答。`,
      confirmButtonText: '发布作业',
    })
    await assignmentsApi.publish(assignment.id)
    ElMessage.success('已发布作业')
    loadAssignments()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('发布失败')
    }
  }
}

const closeAssignment = async (assignment: Assignment) => {
  try {
    await confirmAction({
      title: '结束作业',
      message: `结束“${assignment.title}”后，学生将不能继续提交作答。`,
      confirmButtonText: '结束作业',
      danger: true,
    })
    await assignmentsApi.close(assignment.id)
    ElMessage.success('已结束')
    loadAssignments()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('操作失败')
    }
  }
}

const exportSheet = async (assignment: Assignment) => {
  try {
    const blob = await homeworkApi.downloadSheet(assignment.id)
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${assignment.title}_作业单.pdf`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
    ElMessage.success('作业单导出成功')
  } catch (error) {
    // 如果下载失败，尝试先生成再下载
    try {
      await homeworkApi.generateSheet(assignment.id)
      const blob = await homeworkApi.downloadSheet(assignment.id)
      const url = window.URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `${assignment.title}_作业单.pdf`
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      window.URL.revokeObjectURL(url)
      ElMessage.success('作业单导出成功')
    } catch (e2) {
      ElMessage.error('导出作业单失败')
    }
  }
}

const viewClassReport = (assignment: Assignment) => {
  router.push(`/teacher/assignment-report/${assignment.id}`)
}

const deleteAssignment = async (assignment: Assignment) => {
  try {
    await confirmAction({
      title: '删除作业',
      message: `删除“${assignment.title}”后将无法恢复。只能删除尚未发布的草稿。`,
      confirmButtonText: '删除作业',
      danger: true,
    })
    await assignmentsApi.delete(assignment.id)
    ElMessage.success('删除成功')
    loadAssignments()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

onMounted(() => {
  loadAssignments()
  loadExams()
  loadClasses()
})
</script>

<style scoped>
.assignment-list {
  max-width: 1280px;
  margin: 0 auto;
}

.search-form :deep(.el-form-item) {
  margin-bottom: 0;
}

.list-state-shell {
  min-height: 160px;
}

.pagination {
  margin: 0;
  padding: 14px 18px;
  justify-content: flex-end;
  border-top: 1px solid var(--border-light);
}

.assignment-preview {
  padding: 10px;
}

.assignment-info {
  display: flex;
  flex-wrap: wrap;
  gap: 20px;
  margin-bottom: 10px;
}

.assignment-info p {
  margin: 0;
}

.question-block {
  margin-bottom: 20px;
}

.question-title {
  font-size: 14px;
  margin: 0 0 8px 0;
}

.options p {
  margin: 4px 0 4px 20px;
  font-size: 13px;
}

.statistics {
  padding: 10px;
}
</style>
