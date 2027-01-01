<template>
  <div class="distill-review">
    <PageHeader :title="`蒸馏结果审核 — ${task?.title || ''}`" description="审核 AI 蒸馏后的结构化内容">
      <template #actions>
        <el-button @click="router.push('/admin/distill/tasks')">返回任务列表</el-button>
        <el-button type="success" @click="batchApprove" :disabled="pendingCount === 0">
          全部通过 ({{ pendingCount }})
        </el-button>
      </template>
    </PageHeader>

    <PanelCard>
      <!-- 统计信息 -->
      <div class="review-stats">
        <el-tag type="success">已通过: {{ approvedCount }}</el-tag>
        <el-tag type="warning">待审核: {{ pendingCount }}</el-tag>
        <el-tag type="danger">已拒绝: {{ rejectedCount }}</el-tag>
      </div>

      <!-- 结果列表 -->
      <div class="results-container" v-loading="loading">
        <div v-for="(result, idx) in results" :key="result.id" class="result-card" :class="{ active: currentIdx === idx }">
          <div class="result-header" @click="selectResult(idx)">
            <div class="result-title">
              <el-tag :type="getReviewStatusType(result.review_status)" size="small">{{ getReviewStatusLabel(result.review_status) }}</el-tag>
              <span class="video-title">{{ result.video_title || '未命名视频' }}</span>
            </div>
            <div class="result-meta" v-if="result.target_code">
              <span>目标: {{ result.target_code }}</span>
            </div>
          </div>

          <!-- 展开的内容预览 -->
          <div v-if="currentIdx === idx" class="result-content">
            <div class="content-panels">
              <!-- 左侧：原始文稿 -->
              <div class="panel transcript-panel">
                <div class="panel-header">原始文稿</div>
                <div class="panel-body">
                  <pre class="transcript-text">{{ result.raw_transcript || '暂无转写内容' }}</pre>
                </div>
              </div>

              <!-- 右侧：结构化内容 -->
              <div class="panel structured-panel">
                <div class="panel-header">
                  结构化内容
                  <span class="content-type">{{ getModuleLabel(task?.target_module) }}</span>
                </div>
                <div class="panel-body">
                  <div v-if="result.structured_content && result.structured_content.length > 0" class="structured-content">
                    <div v-for="(item, i) in result.structured_content" :key="i" class="content-item" :class="item.type">
                      <div class="item-type">
                        <el-tag :type="getItemType(item.type)" size="small">{{ getItemLabel(item.type) }}</el-tag>
                      </div>
                      <div class="item-title">{{ item.title }}</div>
                      <div class="item-content">{{ item.content }}</div>
                    </div>
                  </div>
                  <div v-else class="no-content">
                    暂无结构化内容
                  </div>
                </div>
              </div>
            </div>

            <!-- 操作按钮 -->
            <div class="result-actions" v-if="result.review_status === 'pending'">
              <el-button type="success" @click="approveResult(result)">
                <el-icon><Check /></el-icon>
                通过
              </el-button>
              <el-button type="danger" @click="rejectResult(result)">
                <el-icon><Close /></el-icon>
                拒绝
              </el-button>
            </div>
            <div class="result-status-text" v-else>
              <span v-if="result.review_status === 'approved'">✅ 已通过</span>
              <span v-else-if="result.review_status === 'rejected'">❌ 已拒绝</span>
              <span v-else-if="result.review_status === 'edited'">✏️ 已编辑并通过</span>
            </div>
          </div>
        </div>

        <el-empty v-if="results.length === 0 && !loading" description="暂无蒸馏结果" />
      </div>
    </PanelCard>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Check, Close } from '@element-plus/icons-vue'
import { distillApi, type DistillTask, type DistillResult } from '@/api/distill'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'

const route = useRoute()
const router = useRouter()

const taskId = route.params.taskId as string

const loading = ref(false)
const task = ref<DistillTask | null>(null)
const results = ref<DistillResult[]>([])
const currentIdx = ref<number>(-1)

const approvedCount = computed(() => results.value.filter(r => r.review_status === 'approved' || r.review_status === 'edited').length)
const pendingCount = computed(() => results.value.filter(r => r.review_status === 'pending').length)
const rejectedCount = computed(() => results.value.filter(r => r.review_status === 'rejected').length)

const loadTask = async () => {
  try {
    const res = await distillApi.getTask(taskId)
    task.value = res.data
  } catch (error) {
    ElMessage.error('加载任务详情失败')
  }
}

const loadResults = async () => {
  loading.value = true
  try {
    const res = await distillApi.getResults(taskId)
    results.value = res.data
    if (results.value.length > 0) {
      currentIdx.value = 0
    }
  } catch (error) {
    ElMessage.error('加载结果列表失败')
  } finally {
    loading.value = false
  }
}

const selectResult = (idx: number) => {
  currentIdx.value = currentIdx.value === idx ? -1 : idx
}

const approveResult = async (result: DistillResult) => {
  try {
    await distillApi.reviewResult(result.id, { action: 'approve' })
    result.review_status = 'approved'
    ElMessage.success('已通过')
  } catch (error) {
    ElMessage.error('操作失败')
  }
}

const rejectResult = async (result: DistillResult) => {
  try {
    const { value: note } = await ElMessageBox.prompt('请输入拒绝原因（可选）', '拒绝', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputPlaceholder: '拒绝原因',
      type: 'warning',
    })
    await distillApi.reviewResult(result.id, { action: 'reject', note })
    result.review_status = 'rejected'
    ElMessage.success('已拒绝')
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('操作失败')
    }
  }
}

const batchApprove = async () => {
  try {
    await ElMessageBox.confirm(`确定要通过所有 ${pendingCount.value} 条待审核结果吗？`, '批量通过', {
      type: 'warning',
    })
    await distillApi.batchApprove(taskId)
    ElMessage.success('批量通过成功')
    loadResults()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('操作失败')
    }
  }
}

const getModuleLabel = (module?: string) => {
  const labels: Record<string, string> = {
    grammar: '语法知识点',
    explanation: '知识讲解',
    reading: '阅读材料',
    vocab: '词汇内容',
  }
  return labels[module || ''] || module || ''
}

const getReviewStatusLabel = (status: string) => {
  const labels: Record<string, string> = {
    pending: '待审核',
    approved: '已通过',
    rejected: '已拒绝',
    edited: '已编辑',
  }
  return labels[status] || status
}

const getReviewStatusType = (status: string): 'primary' | 'success' | 'warning' | 'danger' | 'info' => {
  const types: Record<string, 'primary' | 'success' | 'warning' | 'danger' | 'info'> = {
    pending: 'warning',
    approved: 'success',
    rejected: 'danger',
    edited: 'success',
  }
  return types[status] || 'info'
}

const getItemType = (type: string): 'primary' | 'success' | 'warning' | 'danger' | 'info' => {
  const types: Record<string, 'primary' | 'success' | 'warning' | 'danger' | 'info'> = {
    rule: 'primary',
    example: 'success',
    tip: 'warning',
    mistake: 'danger',
  }
  return types[type] || 'info'
}

const getItemLabel = (type: string) => {
  const labels: Record<string, string> = {
    rule: '规则',
    example: '例句',
    tip: '口诀',
    mistake: '易错',
  }
  return labels[type] || type
}

onMounted(() => {
  loadTask()
  loadResults()
})
</script>

<style scoped>
.review-stats {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
}

.results-container {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.result-card {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  overflow: hidden;
  transition: all 0.2s;
}

.result-card.active {
  border-color: #409eff;
  box-shadow: 0 2px 12px rgba(64, 158, 255, 0.1);
}

.result-header {
  padding: 16px;
  cursor: pointer;
  background: #fafafa;
  transition: background 0.2s;
}

.result-header:hover {
  background: #f5f7fa;
}

.result-title {
  display: flex;
  align-items: center;
  gap: 12px;
}

.video-title {
  font-weight: 500;
  font-size: 15px;
}

.result-meta {
  margin-top: 8px;
  font-size: 12px;
  color: #909399;
}

.result-content {
  padding: 16px;
  border-top: 1px solid #e4e7ed;
}

.content-panels {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  margin-bottom: 16px;
}

.panel {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  overflow: hidden;
}

.panel-header {
  padding: 10px 16px;
  background: #f5f7fa;
  font-weight: 500;
  font-size: 13px;
  border-bottom: 1px solid #e4e7ed;
  display: flex;
  align-items: center;
  gap: 8px;
}

.content-type {
  font-size: 12px;
  color: #909399;
  font-weight: normal;
}

.panel-body {
  padding: 16px;
  max-height: 400px;
  overflow-y: auto;
}

.transcript-text {
  white-space: pre-wrap;
  word-break: break-word;
  font-size: 13px;
  line-height: 1.8;
  margin: 0;
  color: #606266;
}

.structured-content {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.content-item {
  padding: 12px;
  border-radius: 8px;
  background: #fafafa;
}

.content-item.rule {
  background: #ecf5ff;
}

.content-item.example {
  background: #f0f9eb;
}

.content-item.tip {
  background: #fdf6ec;
}

.content-item.mistake {
  background: #fef0f0;
}

.item-type {
  margin-bottom: 6px;
}

.item-title {
  font-weight: 500;
  margin-bottom: 6px;
  color: #303133;
}

.item-content {
  font-size: 13px;
  line-height: 1.6;
  color: #606266;
  white-space: pre-wrap;
}

.no-content {
  text-align: center;
  color: #909399;
  padding: 40px 0;
}

.result-actions {
  display: flex;
  gap: 12px;
  padding-top: 16px;
  border-top: 1px solid #e4e7ed;
}

.result-status-text {
  padding-top: 12px;
  font-size: 14px;
  color: #606266;
}
</style>
