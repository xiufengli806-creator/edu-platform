<template>
  <div class="scraper-result-review">
    <PageHeader title="爬取结果审核" description="审核 AI 解析后的爬取结果">
      <template #actions>
        <el-button @click="goBack">返回任务列表</el-button>
      </template>
    </PageHeader>

    <PanelCard>
      <el-form :inline="true" class="filter-form">
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="待审核" value="pending" />
            <el-option label="已审核" value="reviewed" />
            <el-option label="已通过" value="approved" />
            <el-option label="已拒绝" value="rejected" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadResults">查询</el-button>
        </el-form-item>
      </el-form>
    </PanelCard>

    <PanelCard flush>
      <el-table :data="results" v-loading="loading" stripe>
        <el-table-column prop="target_type" label="类型" width="100">
          <template #default="{ row }">
            <el-tag :type="row.target_type === 'question' ? 'primary' : 'success'" size="small">
              {{ row.target_type === 'question' ? '试题' : '知识点' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="source_url" label="来源URL" min-width="250" show-overflow-tooltip />
        <el-table-column prop="ai_confidence" label="AI置信度" width="100">
          <template #default="{ row }">
            <el-progress
              :percentage="(row.ai_confidence || 0) * 100"
              :format="() => ((row.ai_confidence || 0) * 100).toFixed(0) + '%'"
              :stroke-width="10"
            />
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="getStatusType(row.status)" size="small">
              {{ getStatusText(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" size="small" @click="viewDetail(row)">
              查看详情
            </el-button>
            <el-button
              type="success"
              size="small"
              :disabled="row.status !== 'pending'"
              @click="approveResult(row.id)"
            >
              通过
            </el-button>
            <el-button
              type="danger"
              size="small"
              :disabled="row.status !== 'pending'"
              @click="showRejectDialog(row.id)"
            >
              拒绝
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.pageSize"
        :total="pagination.total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @size-change="loadResults"
        @current-change="loadResults"
        class="pagination"
      />
    </PanelCard>

    <el-dialog v-model="showDetailDialog" title="爬取结果详情" width="800px">
      <el-descriptions :column="2" border v-if="currentResult">
        <el-descriptions-item label="来源URL" :span="2">
          {{ currentResult.source_url }}
        </el-descriptions-item>
        <el-descriptions-item label="类型">
          {{ currentResult.target_type === 'question' ? '试题' : '知识点' }}
        </el-descriptions-item>
        <el-descriptions-item label="AI置信度">
          {{ ((currentResult.ai_confidence || 0) * 100).toFixed(1) }}%
        </el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="getStatusType(currentResult.status)">
            {{ getStatusText(currentResult.status) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="创建时间">
          {{ formatDate(currentResult.created_at) }}
        </el-descriptions-item>
      </el-descriptions>

      <el-divider>解析数据</el-divider>

      <el-tabs v-model="activeTab">
        <el-tab-pane label="解析结果" name="parsed">
          <pre class="json-content">{{ formatJson(currentResult?.parsed_data) }}</pre>
        </el-tab-pane>
        <el-tab-pane label="原始内容" name="raw">
          <pre class="raw-content">{{ currentResult?.raw_content?.substring(0, 2000) }}</pre>
        </el-tab-pane>
      </el-tabs>
    </el-dialog>

    <el-dialog v-model="showRejectDialogFlag" title="拒绝原因" width="400px">
      <el-input
        v-model="rejectReason"
        type="textarea"
        :rows="3"
        placeholder="请输入拒绝原因"
      />
      <template #footer>
        <el-button @click="showRejectDialogFlag = false">取消</el-button>
        <el-button type="danger" @click="rejectResult">确认拒绝</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import scraperApi, { type ScrapeResult } from '@/api/scraper'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'

const router = useRouter()
const route = useRoute()

const results = ref<ScrapeResult[]>([])
const loading = ref(false)
const showDetailDialog = ref(false)
const showRejectDialogFlag = ref(false)
const currentResult = ref<ScrapeResult | null>(null)
const rejectingId = ref('')
const rejectReason = ref('')
const activeTab = ref('parsed')

const filters = reactive({
  status: '',
  task_id: route.query.task_id as string || '',
})

const pagination = reactive({
  page: 1,
  pageSize: 10,
  total: 0,
})

const loadResults = async () => {
  loading.value = true
  try {
    const res = await scraperApi.getResults({
      page: pagination.page,
      page_size: pagination.pageSize,
      task_id: filters.task_id || undefined,
      status: filters.status || undefined,
    })
    results.value = res.data.items
    pagination.total = res.data.total
  } catch (error) {
    console.error('Failed to load results:', error)
    ElMessage.error('加载结果列表失败')
  } finally {
    loading.value = false
  }
}

const goBack = () => {
  router.push('/admin/scraper/tasks')
}

const viewDetail = (result: ScrapeResult) => {
  currentResult.value = result
  showDetailDialog.value = true
}

const approveResult = async (resultId: string) => {
  try {
    await scraperApi.approveResult(resultId)
    ElMessage.success('已通过审核')
    loadResults()
  } catch (error) {
    console.error('Failed to approve result:', error)
    ElMessage.error('操作失败')
  }
}

const showRejectDialog = (resultId: string) => {
  rejectingId.value = resultId
  rejectReason.value = ''
  showRejectDialogFlag.value = true
}

const rejectResult = async () => {
  try {
    await scraperApi.rejectResult(rejectingId.value, {
      approved: false,
      review_note: rejectReason.value,
    })
    ElMessage.success('已拒绝')
    showRejectDialogFlag.value = false
    loadResults()
  } catch (error) {
    console.error('Failed to reject result:', error)
    ElMessage.error('操作失败')
  }
}

const getStatusType = (status: string) => {
  const types: Record<string, 'success' | 'warning' | 'info' | 'danger'> = {
    pending: 'warning',
    reviewed: 'info',
    approved: 'success',
    rejected: 'danger',
  }
  return types[status] || 'info'
}

const getStatusText = (status: string) => {
  const texts: Record<string, string> = {
    pending: '待审核',
    reviewed: '已审核',
    approved: '已通过',
    rejected: '已拒绝',
  }
  return texts[status] || status
}

const formatDate = (dateStr: string) => {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleString('zh-CN')
}

const formatJson = (data?: Record<string, unknown> | null) => {
  if (!data) return '无数据'
  return JSON.stringify(data, null, 2)
}

onMounted(() => {
  loadResults()
})
</script>

<style scoped>
.scraper-result-review {
  max-width: 1280px;
  margin: 0 auto;
}

.filter-form :deep(.el-form-item) {
  margin-bottom: 0;
}

.pagination {
  margin: 0;
  padding: 14px 18px;
  justify-content: flex-end;
  border-top: 1px solid var(--border-light);
}

.json-content, .raw-content {
  background: var(--bg-secondary);
  padding: 15px;
  border-radius: var(--radius-md);
  max-height: 400px;
  overflow: auto;
  font-size: 12px;
  white-space: pre-wrap;
  word-break: break-all;
  border: 1px solid var(--border-light);
}
</style>
