<template>
  <div class="answer-list">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>答题卡历史记录</span>
          <el-button type="primary" @click="goToUpload">
            <el-icon><Plus /></el-icon>
            新建识别
          </el-button>
        </div>
      </template>

      <!-- Filters -->
      <el-form :inline="true" class="filter-form">
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="待处理" value="pending" />
            <el-option label="处理中" value="processing" />
            <el-option label="已完成" value="completed" />
            <el-option label="失败" value="failed" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button @click="loadAnswerSheets">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>

      <!-- Table -->
      <el-table :data="answerSheets" v-loading="loading" stripe>
        <el-table-column prop="exam_id" label="试卷" min-width="150">
          <template #default="{ row }">
            {{ getExamTitle(row.exam_id) }}
          </template>
        </el-table-column>
        <el-table-column prop="ocr_provider" label="OCR服务" width="100">
          <template #default="{ row }">
            <el-tag size="small">{{ getProviderName(row.ocr_provider) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="getStatusType(row.status)" size="small">
              {{ getStatusText(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="total_score" label="得分" width="120">
          <template #default="{ row }">
            <span v-if="row.status === 'completed'">
              {{ row.total_score }} 分
              <el-tag size="small" :type="getAccuracyTagType(row)">
                {{ row.correct_count }}/{{ row.total_questions }}
              </el-tag>
            </span>
            <span v-else>-</span>
          </template>
        </el-table-column>
        <el-table-column prop="ocr_confidence" label="置信度" width="100">
          <template #default="{ row }">
            <el-progress
              v-if="row.ocr_confidence"
              :percentage="row.ocr_confidence * 100"
              :stroke-width="10"
              :format="(p: number) => p.toFixed(0) + '%'"
            />
            <span v-else>-</span>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button
              type="primary"
              size="small"
              :disabled="row.status !== 'completed'"
              @click="viewResult(row.id)"
            >
              查看详情
            </el-button>
            <el-button
              type="danger"
              size="small"
              @click="deleteAnswerSheet(row.id)"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- Pagination -->
      <el-pagination
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.pageSize"
        :total="pagination.total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @size-change="loadAnswerSheets"
        @current-change="loadAnswerSheets"
        class="pagination"
      />
    </el-card>

    <!-- Result Dialog -->
    <el-dialog v-model="showResultDialog" title="识别结果详情" width="800px">
      <div v-if="currentResult">
        <el-descriptions :column="4" border>
          <el-descriptions-item label="总题数">{{ currentResult.total_questions }}</el-descriptions-item>
          <el-descriptions-item label="正确数">
            <el-tag type="success">{{ currentResult.correct_count }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="错误数">
            <el-tag type="danger">{{ currentResult.wrong_count }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="正确率">
            <el-tag :type="getAccuracyTagTypeForResult(currentResult.accuracy)">
              {{ currentResult.accuracy }}%
            </el-tag>
          </el-descriptions-item>
        </el-descriptions>

        <el-divider>答题详情</el-divider>

        <el-table :data="currentResult.items" stripe max-height="400">
          <el-table-column prop="question_number" label="题号" width="80" />
          <el-table-column prop="student_answer" label="学生答案" width="120">
            <template #default="{ row }">
              <el-tag :type="row.is_correct ? 'success' : 'danger'">
                {{ row.student_answer || '未识别' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="correct_answer" label="正确答案" width="120">
            <template #default="{ row }">
              <el-tag type="info">{{ row.correct_answer }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="is_correct" label="结果" width="80">
            <template #default="{ row }">
              <el-icon v-if="row.is_correct" color="#67c23a" :size="20"><CircleCheckFilled /></el-icon>
              <el-icon v-else color="#f56c6c" :size="20"><CircleCloseFilled /></el-icon>
            </template>
          </el-table-column>
          <el-table-column prop="score" label="得分">
            <template #default="{ row }">
              {{ row.score }} / {{ row.max_score }}
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, CircleCheckFilled, CircleCloseFilled } from '@element-plus/icons-vue'
import demoAnswerApi, { type AnswerSheet, type ScoringResult, type ExamInfo } from '@/api/demoAnswer'

const router = useRouter()

// Data
const loading = ref(false)
const answerSheets = ref<AnswerSheet[]>([])
const exams = ref<ExamInfo[]>([])
const showResultDialog = ref(false)
const currentResult = ref<ScoringResult | null>(null)

// Filters
const filters = reactive({
  status: '',
})

// Pagination
const pagination = reactive({
  page: 1,
  pageSize: 10,
  total: 0,
})

// Provider name map
const providerNames: Record<string, string> = {
  aliyun: '阿里云',
  baidu: '百度',
  tencent: '腾讯',
  hehe: '合合信息',
  mock: '模拟',
}

// Methods
const loadAnswerSheets = async () => {
  loading.value = true
  try {
    const res = await demoAnswerApi.getAnswerSheets({
      page: pagination.page,
      page_size: pagination.pageSize,
      status: filters.status || undefined,
    })
    answerSheets.value = res.items
    pagination.total = res.total
  } catch (error) {
    console.error('Failed to load answer sheets:', error)
    ElMessage.error('加载列表失败')
  } finally {
    loading.value = false
  }
}

const loadExams = async () => {
  try {
    const res = await demoAnswerApi.getExams()
    exams.value = res.items
  } catch (error) {
    console.error('Failed to load exams:', error)
  }
}

const resetFilters = () => {
  filters.status = ''
  pagination.page = 1
  loadAnswerSheets()
}

const getExamTitle = (examId: string): string => {
  const exam = exams.value.find(e => e.id === examId)
  return exam?.title || examId
}

const getProviderName = (provider: string): string => {
  return providerNames[provider] || provider
}

const getStatusType = (status: string): 'info' | 'warning' | 'success' | 'danger' => {
  const types: Record<string, 'info' | 'warning' | 'success' | 'danger'> = {
    pending: 'info',
    processing: 'warning',
    completed: 'success',
    failed: 'danger',
  }
  return types[status] || 'info'
}

const getStatusText = (status: string): string => {
  const texts: Record<string, string> = {
    pending: '待处理',
    processing: '处理中',
    completed: '已完成',
    failed: '失败',
  }
  return texts[status] || status
}

const getAccuracyTagType = (row: AnswerSheet): 'success' | 'warning' | 'danger' | 'info' => {
  if (row.total_questions === 0) return 'info'
  const accuracy = (row.correct_count / row.total_questions) * 100
  return getAccuracyTagTypeForResult(accuracy)
}

const getAccuracyTagTypeForResult = (accuracy: number): 'success' | 'warning' | 'danger' => {
  if (accuracy >= 80) return 'success'
  if (accuracy >= 60) return 'warning'
  return 'danger'
}

const formatDate = (dateStr: string): string => {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleString('zh-CN')
}

const viewResult = async (answerSheetId: string) => {
  try {
    currentResult.value = await demoAnswerApi.getScoringResult(answerSheetId)
    showResultDialog.value = true
  } catch (error) {
    console.error('Failed to load result:', error)
    ElMessage.error('加载结果失败')
  }
}

const deleteAnswerSheet = async (answerSheetId: string) => {
  try {
    await ElMessageBox.confirm('确定要删除此记录吗？', '确认删除', {
      type: 'warning',
    })
    await demoAnswerApi.deleteAnswerSheet(answerSheetId)
    ElMessage.success('删除成功')
    loadAnswerSheets()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('Failed to delete:', error)
      ElMessage.error('删除失败')
    }
  }
}

const goToUpload = () => {
  router.push('/demo/answer-upload')
}

// Lifecycle
onMounted(() => {
  loadExams()
  loadAnswerSheets()
})
</script>

<style scoped>
.answer-list {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.filter-form {
  margin-bottom: 20px;
}

.pagination {
  margin-top: 20px;
  justify-content: flex-end;
}
</style>
