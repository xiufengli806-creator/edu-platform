<template>
  <div class="student-assignments">
    <PageHeader title="我的作业" description="查看学习任务与批改结果" />

    <PanelCard>
      <div class="filter-section">
        <el-select v-model="filterStatus" placeholder="状态筛选" clearable style="width: 150px">
          <el-option label="全部" value="" />
          <el-option label="未开始" value="not_started" />
          <el-option label="进行中" value="in_progress" />
          <el-option label="已提交" value="submitted" />
          <el-option label="已批改" value="graded" />
        </el-select>
      </div>
    </PanelCard>

    <PanelCard flush class="assignment-results">
      <!-- 作业列表（桌面端表格） -->
      <el-table :data="filteredAssignments" style="width: 100%" class="hide-on-mobile">
        <el-table-column prop="assignment_title" label="作业名称" min-width="200" />
        <el-table-column label="状态" width="120">
          <template #default="{ row }">
            <span class="table-status" :class="`table-status--${row.status}`">
              <span class="table-status-dot" :class="`dot--${row.status}`"></span>
              {{ getStatusText(row.status) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="得分" width="120">
          <template #default="{ row }">
            <span v-if="row.status === 'graded'">
              {{ row.score }} / {{ row.max_score }}
            </span>
            <span v-else>-</span>
          </template>
        </el-table-column>
        <el-table-column label="截止时间" width="180">
          <template #default="{ row }">
            <span v-if="row.due_time">{{ formatTime(row.due_time) }}</span>
            <span v-else>未设置</span>
          </template>
        </el-table-column>
        <el-table-column label="提交时间" width="180">
          <template #default="{ row }">
            <span v-if="row.submitted_at">{{ formatTime(row.submitted_at) }}</span>
            <span v-else>-</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="row.status === 'not_started'"
              type="primary"
              size="small"
              @click="startAssignment(row)"
            >
              开始答题
            </el-button>
            <el-button
              v-else-if="row.status === 'in_progress'"
              type="warning"
              size="small"
              @click="continueAssignment(row)"
            >
              继续答题
            </el-button>
            <el-button
              v-else-if="row.status === 'graded'"
              type="success"
              size="small"
              @click="viewResult(row)"
            >
              查看结果
            </el-button>
            <el-button
              v-else
              type="info"
              size="small"
              disabled
            >
              待批改
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 作业列表（移动端卡片） -->
      <div class="mobile-assignment-list show-on-mobile">
        <button
          v-for="row in filteredAssignments"
          :key="row.assignment_id"
          class="mobile-assignment-card"
          type="button"
          :disabled="row.status === 'submitted'"
          @click="handleCardClick(row)"
        >
          <div class="card-icon" :class="`status--${row.status}`">
            <el-icon :size="22"><component :is="getAssignmentIcon(row.status)" /></el-icon>
          </div>
          <div class="card-body">
            <div class="card-title-row">
              <span class="assignment-title">{{ row.assignment_title }}</span>
              <span class="assignment-status" :class="`status--${row.status}`">{{ getStatusText(row.status) }}</span>
            </div>
            <div class="card-meta">
              <span v-if="row.status === 'graded'" class="score-text">
                得分：{{ row.score }} / {{ row.max_score }}
              </span>
              <span v-if="row.due_time" class="meta-text">截止：{{ formatTime(row.due_time) }}</span>
              <span v-if="row.submitted_at" class="meta-text">提交：{{ formatTime(row.submitted_at) }}</span>
            </div>
            <span class="card-action">{{ row.status === 'not_started' ? '开始答题 →' : row.status === 'in_progress' ? '继续答题 →' : row.status === 'graded' ? '查看结果 →' : '提交完成，等待批改' }}</span>
          </div>
        </button>
      </div>

      <EmptyState v-if="!loading && filteredAssignments.length === 0" :variant="filterStatus ? 'search' : 'empty'" :title="filterStatus ? '没有该状态的作业' : '暂无作业'" description="老师布置的学习任务会显示在这里" />
    </PanelCard>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getMyAssignments, startSubmission, type StudentAssignmentSummary } from '@/api/submissions'
import { Edit, Clock, Finished } from '@element-plus/icons-vue'
import EmptyState from '@/components/common/EmptyState.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'

const router = useRouter()
const assignments = ref<StudentAssignmentSummary[]>([])
const filterStatus = ref('')
const loading = ref(false)

const filteredAssignments = computed(() => {
  if (!filterStatus.value) return assignments.value
  return assignments.value.filter(a => a.status === filterStatus.value)
})

function getStatusText(status: string) {
  const map: Record<string, string> = {
    not_started: '未开始',
    in_progress: '进行中',
    submitted: '待批改',
    graded: '已批改',
  }
  return map[status] || status
}

function getAssignmentIcon(status: string) {
  const map: Record<string, any> = {
    not_started: Edit,
    in_progress: Clock,
    submitted: Clock,
    graded: Finished,
  }
  return map[status] || Edit
}

function formatTime(time: string) {
  if (!time) return ''
  return new Date(time).toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

async function loadAssignments() {
  loading.value = true
  try {
    assignments.value = await getMyAssignments()
  } catch (error) {
    console.error('Failed to load assignments:', error)
    ElMessage.error('加载作业列表失败')
  } finally {
    loading.value = false
  }
}

async function startAssignment(assignment: StudentAssignmentSummary) {
  try {
    const submission = await startSubmission(assignment.assignment_id)
    router.push(`/student/assignment/${submission.id}`)
  } catch (error) {
    console.error('Failed to start assignment:', error)
    ElMessage.error('开始作业失败')
  }
}

function continueAssignment(assignment: StudentAssignmentSummary) {
  if (assignment.submission_id) {
    router.push(`/student/assignment/${assignment.submission_id}`)
  }
}

function viewResult(assignment: StudentAssignmentSummary) {
  if (assignment.submission_id) {
    router.push(`/student/result/${assignment.submission_id}`)
  }
}

// 移动端卡片整卡点击：按状态跳转
function handleCardClick(assignment: StudentAssignmentSummary) {
  if (assignment.status === 'not_started') {
    startAssignment(assignment)
  } else if (assignment.status === 'in_progress') {
    continueAssignment(assignment)
  } else if (assignment.status === 'graded') {
    viewResult(assignment)
  }
}

onMounted(() => {
  loadAssignments()
})
</script>

<style scoped>
.student-assignments {
  padding: var(--spacing-5, 20px);
}

.filter-section {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-3, 12px);
}

.table-status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 500;
}

.table-status-dot {
  width: 8px;
  height: 8px;
  border-radius: var(--radius-full);
  background: var(--text-tertiary);
}

.table-status-dot.dot--not_started {
  background: var(--text-tertiary);
}

.table-status-dot.dot--in_progress {
  background: var(--color-warning);
}

.table-status-dot.dot--submitted {
  background: var(--color-primary);
}

.table-status-dot.dot--graded {
  background: var(--color-success);
}

.empty-state {
  padding: var(--spacing-8, 40px) 0;
}

.mobile-assignment-list {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-3, 12px);
  padding: var(--spacing-3, 12px);
}

.mobile-assignment-card {
  display: flex;
  align-items: center;
  gap: 14px;
  background: var(--bg-primary);
  border-radius: var(--radius-lg, 14px);
  padding: 16px;
  cursor: pointer;
  box-shadow: 0 1px 3px 0 rgb(21 32 43 / 0.04);
  transition: box-shadow var(--transition-fast), transform var(--transition-fast);
}

.mobile-assignment-card:active {
  transform: scale(0.98);
}

.card-icon {
  width: 48px;
  height: 48px;
  border-radius: var(--radius-full);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  background: color-mix(in srgb, var(--color-info) 10%, transparent);
  color: var(--color-info);
}

.card-icon.status--not_started {
  background: color-mix(in srgb, var(--text-tertiary) 10%, transparent);
  color: var(--text-tertiary);
}

.card-icon.status--in_progress {
  background: color-mix(in srgb, var(--color-warning) 10%, transparent);
  color: var(--color-warning);
}

.card-icon.status--submitted {
  background: color-mix(in srgb, var(--color-primary) 10%, transparent);
  color: var(--color-primary);
}

.card-icon.status--graded {
  background: color-mix(in srgb, var(--color-success) 10%, transparent);
  color: var(--color-success);
}

.card-body {
  flex: 1;
  min-width: 0;
}

.card-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
}

.assignment-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  line-height: 1.4;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.status-dot {
  width: 28px;
  height: 28px;
  border-radius: var(--radius-full);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  border: 2px solid var(--border-base);
  background: var(--bg-primary);
}

.status-dot.dot--graded {
  background: var(--color-success);
  border-color: var(--color-success);
  color: #fff;
}

.card-meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.meta-text {
  font-size: var(--font-size-xs, 12px);
  color: var(--text-tertiary);
}

.status-label {
  font-size: 13px;
  color: var(--text-tertiary);
}

.score-text {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-success);
}

@media (max-width: 768px) {
  .student-assignments {
    padding: 0;
  }

  .assignment-results { background: transparent; border: 0; box-shadow: none; }
  .mobile-assignment-list { padding: 0; }
  .mobile-assignment-card {
    width: 100%;
    align-items: flex-start;
    gap: 12px;
    border: 1px solid var(--border-light);
    border-radius: var(--mobile-card-radius);
    font: inherit;
    text-align: left;
    color: inherit;
  }
  .mobile-assignment-card:disabled { cursor: default; opacity: 1; }
  .card-icon { width: 40px; height: 40px; border-radius: 12px; }
  .assignment-title { white-space: normal; overflow-wrap: anywhere; }
  .card-title-row { align-items: flex-start; }
  .assignment-status { flex-shrink: 0; padding: 3px 7px; border-radius: 6px; font-size: 11px; color: var(--text-secondary); background: var(--bg-muted); }
  .assignment-status.status--in_progress { color: var(--color-warning); }
  .assignment-status.status--graded { color: var(--color-success); }
  .card-action { display: block; margin-top: 10px; font-size: 12px; font-weight: 600; color: var(--color-primary); }
  .filter-section :deep(.el-select) { width: 100% !important; }
}
</style>
