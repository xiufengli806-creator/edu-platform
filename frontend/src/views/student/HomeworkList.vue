<template>
  <div class="homework-list">
    <PageHeader title="拍照批改作业">
      <template #actions>
        <el-button type="warning" @click="router.push('/student/paper-upload')">
          <el-icon><Upload /></el-icon>
          上传试卷
        </el-button>
        <el-button type="primary" @click="showScanDialog = true">
          <el-icon><Camera /></el-icon>
          扫码提交
        </el-button>
      </template>
    </PageHeader>

    <PanelCard flat>
      <div class="filter-section">
        <el-radio-group v-model="filterStatus" @change="loadHomework">
          <el-radio-button label="">全部</el-radio-button>
          <el-radio-button label="pending">待上传</el-radio-button>
          <el-radio-button label="uploaded">待确认</el-radio-button>
          <el-radio-button label="graded">已批改</el-radio-button>
        </el-radio-group>
      </div>
    </PanelCard>

    <PanelCard flat>
      <div v-loading="loading" class="homework-cards">
        <EmptyState
          v-if="!loading && loadError"
          variant="error"
          :description="loadError"
          action-label="重新加载"
          @action="loadHomework"
        />
        <template v-if="!loadError">
        <div
          v-for="item in filteredHomework"
          :key="item.submission_id || item.assignment_id"
          class="homework-card"
        >
          <div class="card-top">
            <span class="title">{{ item.assignment_title }}</span>
            <el-tag :type="getStatusType(item.status)" size="small">
              {{ getStatusText(item.status) }}
            </el-tag>
          </div>
          <div class="card-meta">
            <span v-if="item.due_time" class="meta-text">截止：{{ formatTime(item.due_time) }}</span>
            <span v-if="item.score !== null" class="score-text">得分：{{ item.score }} / {{ item.max_score }}</span>
          </div>
          <div class="card-actions">
            <el-button
              v-if="item.status === 'pending'"
              type="primary"
              size="small"
              @click="goToUpload(item)"
            >
              拍照上传
            </el-button>
            <el-button
              v-else-if="item.status === 'uploaded'"
              type="warning"
              size="small"
              @click="goToConfirm(item)"
            >
              确认答案
            </el-button>
            <el-button
              v-else-if="item.status === 'graded'"
              type="success"
              size="small"
              @click="goToReport(item)"
            >
              查看报告
            </el-button>
            <el-button
              v-if="item.status === 'pending' || item.status === 'uploaded'"
              type="info"
              size="small"
              @click="downloadSheet(item)"
            >
              导出作业单
            </el-button>
          </div>
        </div>
        </template>

        <EmptyState
          v-if="!loading && !loadError && filteredHomework.length === 0"
          :variant="filterStatus ? 'search' : 'empty'"
          :title="filterStatus ? '当前状态下没有作业' : '暂无待完成作业'"
          :description="filterStatus ? '切换其他状态查看，或返回全部作业。' : '老师布置作业后会在这里显示。'"
          :action-label="filterStatus ? '查看全部作业' : undefined"
          @action="filterStatus = ''"
        />
      </div>
    </PanelCard>

    <!-- 扫码对话框 -->
    <el-dialog v-model="showScanDialog" title="扫码绑定作业" width="400px">
      <div class="scan-area">
        <p>请输入作业二维码中的编号，或手动输入作业ID：</p>
        <el-input v-model="qrInput" placeholder="作业ID 或 二维码内容" />
      </div>
      <template #footer>
        <el-button @click="showScanDialog = false">取消</el-button>
        <el-button type="primary" :loading="binding" @click="bindQrCode">绑定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Camera, Upload } from '@element-plus/icons-vue'
import { getMyAssignments, type StudentAssignmentSummary } from '@/api/submissions'
import { homeworkApi } from '@/api/homework'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import EmptyState from '@/components/common/EmptyState.vue'

const router = useRouter()
const loading = ref(false)
const loadError = ref('')
const binding = ref(false)
const assignments = ref<StudentAssignmentSummary[]>([])
const filterStatus = ref('')
const showScanDialog = ref(false)
const qrInput = ref('')

// Map backend status to display categories
function mapStatus(status: string): string {
  if (status === 'not_started' || status === 'in_progress') return 'pending'
  if (status === 'submitted') return 'uploaded'
  if (status === 'graded') return 'graded'
  return status
}

const filteredHomework = computed(() => {
  const mapped = assignments.value.map(a => ({
    ...a,
    status: mapStatus(a.status),
  }))
  if (!filterStatus.value) return mapped
  return mapped.filter(a => a.status === filterStatus.value)
})

function getStatusType(status: string): 'info' | 'warning' | 'success' | 'danger' | 'primary' {
  const map: Record<string, 'info' | 'warning' | 'success' | 'danger' | 'primary'> = {
    pending: 'info',
    uploaded: 'warning',
    graded: 'success',
  }
  return map[status] || 'info'
}

function getStatusText(status: string): string {
  const map: Record<string, string> = {
    pending: '待上传',
    uploaded: '待确认',
    graded: '已批改',
  }
  return map[status] || status
}

function formatTime(time: string) {
  if (!time) return ''
  return new Date(time).toLocaleString('zh-CN', {
    month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
  })
}

async function loadHomework() {
  loading.value = true
  loadError.value = ''
  try {
    assignments.value = await getMyAssignments()
  } catch (e) {
    loadError.value = '暂时无法获取作业列表，请检查网络后重试。'
  } finally {
    loading.value = false
  }
}

function goToUpload(item: any) {
  if (item.submission_id) {
    router.push(`/student/homework/upload/${item.submission_id}`)
  } else {
    // Need to start submission first
    ElMessage.info('请先扫码绑定作业')
  }
}

function goToConfirm(item: any) {
  if (item.submission_id) {
    router.push(`/student/homework/confirm/${item.submission_id}`)
  }
}

function goToReport(item: any) {
  if (item.submission_id) {
    router.push(`/student/homework/report/${item.submission_id}`)
  }
}

async function downloadSheet(item: any) {
  try {
    const blob = await homeworkApi.downloadSheet(item.assignment_id)
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${item.assignment_title}_作业单.pdf`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
  } catch (e) {
    ElMessage.error('导出失败')
  }
}

async function bindQrCode() {
  if (!qrInput.value.trim()) {
    ElMessage.warning('请输入作业ID或二维码内容')
    return
  }
  binding.value = true
  try {
    const result = await homeworkApi.bindByQrCode(qrInput.value.trim())
    ElMessage.success('绑定成功')
    showScanDialog.value = false
    qrInput.value = ''
    // Refresh list
    await loadHomework()
    // Navigate to upload
    router.push(`/student/homework/upload/${result.submission_id}`)
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '绑定失败')
  } finally {
    binding.value = false
  }
}

onMounted(() => {
  loadHomework()
})
</script>

<style scoped>
.homework-list {
  padding: var(--spacing-4, 16px);
}

.filter-section {
  margin-bottom: 0;
}

.homework-cards {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.homework-card {
  background: var(--bg-secondary, var(--bg-page));
  border-radius: var(--radius-lg, 12px);
  padding: 14px;
  border: 1px solid var(--border-light);
}

.card-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 8px;
}

.title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  flex: 1;
}

.card-meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin-bottom: 10px;
}

.meta-text {
  font-size: 12px;
  color: var(--text-tertiary);
}

.score-text {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-success);
}

.card-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.scan-area p {
  margin-bottom: 12px;
  color: var(--text-secondary);
}

@media (max-width: 768px) {
  .homework-list {
    padding: 0;
  }
}
</style>
