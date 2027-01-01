<template>
  <div class="explanation-list">
    <PageHeader title="知识讲解管理" description="维护知识点讲解内容">
      <template #actions>
        <el-button type="primary" @click="handleCreate">
          <el-icon><Plus /></el-icon>
          新建讲解
        </el-button>
      </template>
    </PageHeader>

    <PanelCard>
      <!-- 筛选区域 -->
      <div class="filter-section">
        <el-select
          v-model="filters.subject"
          placeholder="学科"
          clearable
          style="width: 100px"
          @change="handleFilterChange"
        >
          <el-option label="英语" value="EN" />
          <el-option label="语文" value="ZH" />
          <el-option label="数学" value="MA" />
        </el-select>

        <el-select
          v-model="filters.dimension"
          placeholder="维度"
          clearable
          style="width: 120px"
          @change="handleFilterChange"
        >
          <el-option label="语法" value="grammar" />
          <el-option label="词汇" value="vocabulary" />
          <el-option label="话题" value="topic" />
          <el-option label="自然拼读" value="phonics" />
          <el-option label="文学" value="literature" />
          <el-option label="跨学科" value="cross_curricular" />
          <el-option label="句型" value="pattern" />
        </el-select>

        <el-select
          v-model="filters.curriculum"
          placeholder="教材体系"
          clearable
          style="width: 120px"
          @change="handleFilterChange"
        >
          <el-option label="Power Up" value="Power Up" />
        </el-select>

        <el-select
          v-model="filters.level"
          placeholder="级别"
          clearable
          style="width: 100px"
          @change="handleFilterChange"
        >
          <el-option label="PU0" value="PU0" />
          <el-option label="PU1" value="PU1" />
          <el-option label="PU2" value="PU2" />
          <el-option label="PU3" value="PU3" />
        </el-select>

        <el-select
          v-model="filters.has_content"
          placeholder="内容状态"
          clearable
          style="width: 120px"
          @change="handleFilterChange"
        >
          <el-option label="有内容" :value="true" />
          <el-option label="无内容" :value="false" />
        </el-select>

        <el-input
          v-model="filters.keyword"
          placeholder="搜索知识点/标题"
          clearable
          style="width: 200px"
          @input="handleKeywordSearch"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-button @click="handleFilterChange">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
      </div>
    </PanelCard>

    <PanelCard flush>
      <!-- 表格 -->
      <el-table
        :data="tableData"
        v-loading="loading"
        border
        style="width: 100%"
      >
        <el-table-column prop="knowledge_point" label="知识点" min-width="180">
          <template #default="{ row }">
            <div class="kp-cell">
              <span class="kp-name">{{ row.knowledge_point?.name || '-' }}</span>
              <el-tag v-if="row.knowledge_point?.dimension" size="small" type="info" class="dimension-tag">
                {{ getDimensionLabel(row.knowledge_point.dimension) }}
              </el-tag>
            </div>
          </template>
        </el-table-column>

        <el-table-column prop="title" label="标题" min-width="150">
          <template #default="{ row }">
            {{ row.title || row.knowledge_point?.name || '-' }}
          </template>
        </el-table-column>

        <el-table-column prop="summary" label="概要" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.summary || '-' }}
          </template>
        </el-table-column>

        <el-table-column prop="estimated_time" label="预计时长" width="100" align="center">
          <template #default="{ row }">
            <el-tag size="small">{{ row.estimated_time }}分钟</el-tag>
          </template>
        </el-table-column>

        <el-table-column prop="view_count" label="浏览次数" width="100" align="center">
          <template #default="{ row }">
            {{ row.view_count }}
          </template>
        </el-table-column>

        <el-table-column prop="ai_generated" label="来源" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="row.ai_generated ? 'success' : 'info'" size="small">
              {{ row.ai_generated ? 'AI生成' : '人工' }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column prop="created_at" label="创建时间" width="160">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>

        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" size="small" text @click="handleEdit(row)">
              编辑
            </el-button>
            <el-button type="success" size="small" text @click="handlePreview(row)">
              预览
            </el-button>
            <el-button type="danger" size="small" text @click="handleDelete(row)">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <el-pagination
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.page_size"
        :page-sizes="[10, 20, 50, 100]"
        :total="pagination.total"
        layout="total, sizes, prev, pager, next, jumper"
        @size-change="handleFilterChange"
        @current-change="handleFilterChange"
        class="pagination"
      />

      <!-- 统计信息 -->
      <div class="stats-section">
        <el-tag>总计: {{ pagination.total }} 条讲解</el-tag>
        <el-tag type="success">已完成: {{ stats.completed }}</el-tag>
        <el-tag type="warning">待完善: {{ stats.pending }}</el-tag>
      </div>
    </PanelCard>

    <!-- 选择知识点对话框 -->
    <el-dialog
      v-model="selectKpDialogVisible"
      title="选择知识点"
      width="600px"
    >
      <div class="kp-select-container">
        <el-input
          v-model="kpSearchKeyword"
          placeholder="搜索知识点"
          clearable
          style="margin-bottom: 16px"
          @input="handleKpSearch"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-table
          :data="knowledgePoints"
          v-loading="kpLoading"
          border
          highlight-current-row
          @current-change="handleKpSelect"
          style="max-height: 400px; overflow-y: auto"
        >
          <el-table-column prop="name" label="知识点名称" min-width="150" />
          <el-table-column prop="code" label="编码" width="150" />
          <el-table-column prop="dimension" label="维度" width="100">
            <template #default="{ row }">
              {{ getDimensionLabel(row.dimension) }}
            </template>
          </el-table-column>
          <el-table-column prop="level" label="级别" width="80" />
        </el-table>
      </div>

      <template #footer>
        <el-button @click="selectKpDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmCreateExplanation" :disabled="!selectedKp">
          确定
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Search, Refresh } from '@element-plus/icons-vue'
import {
  explanationsApi,
  type Explanation,
  type ExplanationFilterParams,
} from '@/api/explanations'
import { knowledgePointsApi, type KnowledgePoint } from '@/api/questions'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'

const router = useRouter()

// 状态
const loading = ref(false)
const tableData = ref<Explanation[]>([])
const pagination = reactive({
  page: 1,
  page_size: 10,
  total: 0,
})
const stats = reactive({
  completed: 0,
  pending: 0,
})

// 筛选条件
const filters = reactive<ExplanationFilterParams>({
  subject: 'EN',
  dimension: undefined,
  curriculum: undefined,
  level: undefined,
  keyword: undefined,
  has_content: undefined,
})

// 知识点选择
const selectKpDialogVisible = ref(false)
const kpLoading = ref(false)
const knowledgePoints = ref<KnowledgePoint[]>([])
const kpSearchKeyword = ref('')
const selectedKp = ref<KnowledgePoint | null>(null)

// 维度标签映射
const dimensionLabels: Record<string, string> = {
  grammar: '语法',
  vocabulary: '词汇',
  topic: '话题',
  phonics: '自然拼读',
  pattern: '句型',
  skill: '技能',
  literature: '文学',
  cross_curricular: '跨学科',
}

function getDimensionLabel(dimension?: string): string {
  if (!dimension) return '-'
  return dimensionLabels[dimension] || dimension
}

// 格式化日期
function formatDate(dateStr: string): string {
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

// 加载数据
async function loadData() {
  loading.value = true
  try {
    const params: ExplanationFilterParams = {
      ...filters,
      page: pagination.page,
      page_size: pagination.page_size,
    }
    const response = await explanationsApi.getList(params)
    tableData.value = response.items
    pagination.total = response.total

    // 计算统计
    stats.completed = response.items.filter(e => e.content).length
    stats.pending = response.items.filter(e => !e.content).length
  } catch (error) {
    console.error('加载讲解列表失败:', error)
    ElMessage.error('加载讲解列表失败')
  } finally {
    loading.value = false
  }
}

// 处理筛选变化
function handleFilterChange() {
  pagination.page = 1
  loadData()
}

// 关键词搜索（防抖）
let searchTimer: ReturnType<typeof setTimeout> | null = null
function handleKeywordSearch() {
  if (searchTimer) {
    clearTimeout(searchTimer)
  }
  searchTimer = setTimeout(() => {
    handleFilterChange()
  }, 300)
}

// 新建讲解 - 打开知识点选择
async function handleCreate() {
  selectedKp.value = null
  kpSearchKeyword.value = ''
  selectKpDialogVisible.value = true
  await loadKnowledgePoints()
}

// 加载知识点列表
async function loadKnowledgePoints() {
  kpLoading.value = true
  try {
    const list = await knowledgePointsApi.getList({
      subject: filters.subject,
      keyword: kpSearchKeyword.value,
    })
    knowledgePoints.value = list
  } catch (error) {
    console.error('加载知识点失败:', error)
  } finally {
    kpLoading.value = false
  }
}

// 知识点搜索
let kpSearchTimer: ReturnType<typeof setTimeout> | null = null
function handleKpSearch() {
  if (kpSearchTimer) {
    clearTimeout(kpSearchTimer)
  }
  kpSearchTimer = setTimeout(() => {
    loadKnowledgePoints()
  }, 300)
}

// 选择知识点
function handleKpSelect(row: KnowledgePoint | null) {
  selectedKp.value = row
}

// 确认创建讲解
async function confirmCreateExplanation() {
  if (!selectedKp.value) {
    ElMessage.warning('请选择一个知识点')
    return
  }

  try {
    // 先创建一个空的讲解
    const explanation = await explanationsApi.create({
      knowledge_point_id: selectedKp.value.id,
      title: selectedKp.value.name,
      summary: selectedKp.value.description || '',
    })
    ElMessage.success('创建成功，请编辑内容')
    selectKpDialogVisible.value = false
    // 跳转到编辑页面
    router.push(`/admin/explanations/${explanation.id}/edit`)
  } catch (error) {
    ElMessage.error('创建讲解失败')
  }
}

// 编辑讲解
function handleEdit(row: Explanation) {
  router.push(`/admin/explanations/${row.id}/edit`)
}

// 预览讲解
function handlePreview(row: Explanation) {
  router.push(`/explanations/${row.id}`)
}

// 删除讲解
async function handleDelete(row: Explanation) {
  try {
    await ElMessageBox.confirm(
      `确定要删除知识点 "${row.knowledge_point?.name}" 的讲解吗？`,
      '删除确认',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
      }
    )

    await explanationsApi.delete(row.id)
    ElMessage.success('删除成功')
    loadData()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

// 初始化
onMounted(() => {
  loadData()
})
</script>

<style scoped>
.explanation-list {
  max-width: 1280px;
  margin: 0 auto;
}

.filter-section {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.pagination {
  margin: 0;
  padding: 14px 18px;
  justify-content: flex-end;
  border-top: 1px solid var(--border-light);
}

.stats-section {
  padding: 12px 18px 16px;
  display: flex;
  gap: 8px;
  border-top: 1px solid var(--border-light);
}

.kp-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.kp-name {
  font-weight: 500;
}

.dimension-tag {
  font-size: 11px;
}

.kp-select-container {
  max-height: 500px;
}
</style>
