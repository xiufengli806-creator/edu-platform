<template>
  <div class="distill-task-list">
    <PageHeader title="知识蒸馏" description="将B站教育视频蒸馏为结构化知识内容">
      <template #actions>
        <el-button type="primary" @click="router.push('/admin/distill/new')">
          <el-icon><Plus /></el-icon>
          新建蒸馏任务
        </el-button>
      </template>
    </PageHeader>

    <PanelCard>
      <!-- 筛选区域 -->
      <div class="filter-section">
        <el-select v-model="filters.status" placeholder="全部状态" clearable style="width: 140px" @change="loadTasks">
          <el-option label="待执行" value="pending" />
          <el-option label="获取信息中" value="fetching" />
          <el-option label="转写中" value="transcribing" />
          <el-option label="蒸馏中" value="distilling" />
          <el-option label="待审核" value="review" />
          <el-option label="已完成" value="completed" />
          <el-option label="失败" value="failed" />
        </el-select>

        <el-select v-model="filters.target_module" placeholder="目标模块" clearable style="width: 140px" @change="loadTasks">
          <el-option label="语法知识点" value="grammar" />
          <el-option label="知识讲解" value="explanation" />
          <el-option label="阅读材料" value="reading" />
          <el-option label="词汇内容" value="vocab" />
        </el-select>

        <el-button @click="loadTasks">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
      </div>

      <!-- 任务列表 -->
      <el-table :data="tasks" v-loading="loading" stripe>
        <el-table-column label="任务名称" min-width="200">
          <template #default="{ row }">
            <div class="task-title">
              <span class="source-icon">{{ getSourceIcon(row.source_type) }}</span>
              <span>{{ row.title }}</span>
            </div>
            <div class="task-meta">
              <el-tag size="small" :type="getModuleType(row.target_module)">{{ getModuleLabel(row.target_module) }}</el-tag>
              <span class="video-count">{{ row.total_videos }} 个视频</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column label="进度" width="180">
          <template #default="{ row }">
            <el-progress :percentage="row.progress" :status="getProgressStatus(row)" />
            <div class="progress-text" v-if="row.total_videos > 0">
              {{ row.completed_videos }} / {{ row.total_videos }}
            </div>
          </template>
        </el-table-column>

        <el-table-column label="状态" width="120">
          <template #default="{ row }">
            <el-tag :type="getStatusType(row.status)">{{ getStatusLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>

        <el-table-column label="创建时间" width="160">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>

        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="viewResults(row)" v-if="row.status === 'review' || row.status === 'completed'">
              审核结果
            </el-button>
            <el-button link type="primary" @click="viewDetail(row)">
              详情
            </el-button>
            <el-button link type="danger" @click="deleteTask(row)">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </PanelCard>

    <!-- 任务详情弹窗 -->
    <el-dialog v-model="detailVisible" title="任务详情" width="600px">
      <div v-if="currentTask" class="task-detail">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="任务名称" :span="2">{{ currentTask.title }}</el-descriptions-item>
          <el-descriptions-item label="来源类型">{{ getSourceLabel(currentTask.source_type) }}</el-descriptions-item>
          <el-descriptions-item label="目标模块">{{ getModuleLabel(currentTask.target_module) }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="getStatusType(currentTask.status)">{{ getStatusLabel(currentTask.status) }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="进度">{{ currentTask.progress }}%</el-descriptions-item>
          <el-descriptions-item label="视频数量">{{ currentTask.total_videos }}</el-descriptions-item>
          <el-descriptions-item label="已完成">{{ currentTask.completed_videos }}</el-descriptions-item>
          <el-descriptions-item label="创建时间" :span="2">{{ formatDate(currentTask.created_at) }}</el-descriptions-item>
          <el-descriptions-item label="视频链接" :span="2">
            <div class="url-list">
              <div v-for="(url, idx) in currentTask.source_urls" :key="idx">
                <el-link type="primary" :href="url" target="_blank">{{ url }}</el-link>
              </div>
            </div>
          </el-descriptions-item>
          <el-descriptions-item label="错误信息" :span="2" v-if="currentTask.error_message">
            <span class="error-msg">{{ currentTask.error_message }}</span>
          </el-descriptions-item>
        </el-descriptions>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Refresh } from '@element-plus/icons-vue'
import { distillApi, type DistillTask } from '@/api/distill'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'

const router = useRouter()

const loading = ref(false)
const tasks = ref<DistillTask[]>([])
const detailVisible = ref(false)
const currentTask = ref<DistillTask | null>(null)

const filters = reactive({
  status: '',
  target_module: '',
})

const loadTasks = async () => {
  loading.value = true
  try {
    const params: any = {}
    if (filters.status) params.status = filters.status
    if (filters.target_module) params.target_module = filters.target_module
    const res = await distillApi.getTasks(params)
    tasks.value = res.data
  } catch (error) {
    ElMessage.error('加载任务列表失败')
  } finally {
    loading.value = false
  }
}

const viewDetail = (task: DistillTask) => {
  currentTask.value = task
  detailVisible.value = true
}

const viewResults = (task: DistillTask) => {
  router.push(`/admin/distill/tasks/${task.id}/review`)
}

const deleteTask = async (task: DistillTask) => {
  try {
    await ElMessageBox.confirm('确定要删除此任务及其结果吗？', '确认删除', {
      type: 'warning',
    })
    await distillApi.deleteTask(task.id)
    ElMessage.success('删除成功')
    loadTasks()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

const getSourceIcon = (type: string) => {
  const icons: Record<string, string> = {
    single: '📺',
    batch: '📑',
    collection: '📚',
  }
  return icons[type] || '📄'
}

const getSourceLabel = (type: string) => {
  const labels: Record<string, string> = {
    single: '单个视频',
    batch: '多个视频',
    collection: 'B站合集',
  }
  return labels[type] || type
}

const getModuleLabel = (module: string) => {
  const labels: Record<string, string> = {
    grammar: '语法知识点',
    explanation: '知识讲解',
    reading: '阅读材料',
    vocab: '词汇内容',
  }
  return labels[module] || module
}

const getModuleType = (module: string): 'primary' | 'success' | 'warning' | 'info' => {
  const types: Record<string, 'primary' | 'success' | 'warning' | 'info'> = {
    grammar: 'primary',
    explanation: 'success',
    reading: 'warning',
    vocab: 'info',
  }
  return types[module] || 'info'
}

const getStatusLabel = (status: string) => {
  const labels: Record<string, string> = {
    pending: '待执行',
    fetching: '获取信息中',
    transcribing: '转写中',
    distilling: '蒸馏中',
    review: '待审核',
    completed: '已完成',
    failed: '失败',
  }
  return labels[status] || status
}

const getStatusType = (status: string): 'primary' | 'success' | 'warning' | 'danger' | 'info' => {
  const types: Record<string, 'primary' | 'success' | 'warning' | 'danger' | 'info'> = {
    pending: 'info',
    fetching: 'primary',
    transcribing: 'primary',
    distilling: 'primary',
    review: 'warning',
    completed: 'success',
    failed: 'danger',
  }
  return types[status] || 'info'
}

const getProgressStatus = (row: DistillTask) => {
  if (row.status === 'completed') return 'success'
  if (row.status === 'failed') return 'exception'
  return undefined
}

const formatDate = (dateStr: string) => {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}

onMounted(() => {
  loadTasks()
})
</script>

<style scoped>
.filter-section {
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
}

.task-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 500;
}

.source-icon {
  font-size: 18px;
}

.task-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 4px;
  font-size: 12px;
  color: #909399;
}

.video-count {
  color: #909399;
}

.progress-text {
  font-size: 12px;
  color: #909399;
  margin-top: 2px;
}

.url-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.error-msg {
  color: #f56c6c;
}
</style>
