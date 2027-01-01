<template>
  <div class="scraper-task-list">
    <PageHeader title="爬虫任务管理" description="创建与执行试题/知识点爬取任务">
      <template #actions>
        <el-button type="primary" @click="showCreateDialog = true">
          <el-icon><Plus /></el-icon>
          新建任务
        </el-button>
      </template>
    </PageHeader>

    <PanelCard>
      <el-form :inline="true" class="filter-form">
        <el-form-item label="任务类型">
          <el-select v-model="filters.task_type" placeholder="全部" clearable style="width: 120px">
            <el-option label="试题" value="question" />
            <el-option label="知识点" value="knowledge" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="待执行" value="pending" />
            <el-option label="执行中" value="running" />
            <el-option label="已完成" value="completed" />
            <el-option label="失败" value="failed" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadTasks">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>
    </PanelCard>

    <PanelCard flush>
      <el-table :data="tasks" v-loading="loading" stripe>
        <el-table-column prop="task_type" label="类型" width="100">
          <template #default="{ row }">
            <el-tag :type="row.task_type === 'question' ? 'primary' : 'success'" size="small">
              {{ row.task_type === 'question' ? '试题' : '知识点' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="target_url" label="目标URL" min-width="300" show-overflow-tooltip />
        <el-table-column prop="scraper_type" label="爬虫类型" width="100">
          <template #default="{ row }">
            <el-tag size="small">{{ row.scraper_type === 'http' ? 'HTTP' : 'MCP' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="getStatusType(row.status)" size="small">
              {{ getStatusText(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="result_count" label="结果数" width="80" />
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
              :disabled="row.status === 'running'"
              @click="runTask(row.id)"
            >
              执行
            </el-button>
            <el-button
              type="info"
              size="small"
              @click="viewResults(row.id)"
              :disabled="row.result_count === 0"
            >
              查看结果
            </el-button>
            <el-button
              type="danger"
              size="small"
              @click="deleteTask(row.id)"
            >
              删除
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
        @size-change="loadTasks"
        @current-change="loadTasks"
        class="pagination"
      />
    </PanelCard>

    <el-dialog v-model="showCreateDialog" title="新建爬虫任务" width="600px">
      <el-form :model="newTask" label-width="100px" :rules="rules" ref="formRef">
        <el-form-item label="任务类型" prop="task_type">
          <el-radio-group v-model="newTask.task_type">
            <el-radio value="question">试题爬取</el-radio>
            <el-radio value="knowledge">知识点爬取</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="目标URL" prop="target_url">
          <el-input
            v-model="newTask.target_url"
            placeholder="请输入要爬取的URL"
            type="textarea"
            :rows="2"
          />
        </el-form-item>
        <el-form-item label="爬虫类型" prop="scraper_type">
          <el-radio-group v-model="newTask.scraper_type">
            <el-radio value="http">HTTP爬虫</el-radio>
            <el-radio value="mcp">MCP浏览器</el-radio>
          </el-radio-group>
          <div class="form-tip">
            HTTP爬虫适用于静态页面，MCP浏览器适用于需要JS渲染或登录的页面
          </div>
        </el-form-item>
        <el-form-item label="来源站点">
          <el-input v-model="newTask.source_site" placeholder="可选，用于标识来源" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" @click="createTask" :loading="creating">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import scraperApi, { type ScrapeTask, type TaskType, type ScraperType } from '@/api/scraper'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'

const router = useRouter()

const tasks = ref<ScrapeTask[]>([])
const loading = ref(false)
const showCreateDialog = ref(false)
const creating = ref(false)
const formRef = ref()

const filters = reactive({
  task_type: '',
  status: '',
})

const pagination = reactive({
  page: 1,
  pageSize: 10,
  total: 0,
})

const newTask = reactive({
  task_type: 'question' as TaskType,
  target_url: '',
  scraper_type: 'http' as ScraperType,
  source_site: '',
})

const rules = {
  task_type: [{ required: true, message: '请选择任务类型', trigger: 'change' }],
  target_url: [{ required: true, message: '请输入目标URL', trigger: 'blur' }],
  scraper_type: [{ required: true, message: '请选择爬虫类型', trigger: 'change' }],
}

const loadTasks = async () => {
  loading.value = true
  try {
    const res = await scraperApi.getTasks({
      page: pagination.page,
      page_size: pagination.pageSize,
      task_type: filters.task_type || undefined,
      status: filters.status || undefined,
    })
    tasks.value = res.data.items
    pagination.total = res.data.total
  } catch (error) {
    console.error('Failed to load tasks:', error)
    ElMessage.error('加载任务列表失败')
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  filters.task_type = ''
  filters.status = ''
  pagination.page = 1
  loadTasks()
}

const createTask = async () => {
  const valid = await formRef.value?.validate()
  if (!valid) return

  creating.value = true
  try {
    await scraperApi.createTask({
      task_type: newTask.task_type,
      target_url: newTask.target_url,
      scraper_type: newTask.scraper_type,
      source_site: newTask.source_site || undefined,
    })
    ElMessage.success('任务创建成功')
    showCreateDialog.value = false
    resetNewTask()
    loadTasks()
  } catch (error) {
    console.error('Failed to create task:', error)
    ElMessage.error('创建任务失败')
  } finally {
    creating.value = false
  }
}

const resetNewTask = () => {
  newTask.task_type = 'question'
  newTask.target_url = ''
  newTask.scraper_type = 'http'
  newTask.source_site = ''
}

const runTask = async (taskId: string) => {
  try {
    await scraperApi.runTask(taskId)
    ElMessage.success('任务已开始执行')
    loadTasks()
  } catch (error) {
    console.error('Failed to run task:', error)
    ElMessage.error('执行任务失败')
  }
}

const viewResults = (taskId: string) => {
  router.push({ path: '/admin/scraper/results', query: { task_id: taskId } })
}

const deleteTask = async (taskId: string) => {
  try {
    await ElMessageBox.confirm('确定要删除此任务吗？', '确认删除', {
      type: 'warning',
    })
    await scraperApi.deleteTask(taskId)
    ElMessage.success('删除成功')
    loadTasks()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('Failed to delete task:', error)
      ElMessage.error('删除失败')
    }
  }
}

const getStatusType = (status: string) => {
  const types: Record<string, 'success' | 'warning' | 'info' | 'danger'> = {
    pending: 'info',
    running: 'warning',
    completed: 'success',
    failed: 'danger',
  }
  return types[status] || 'info'
}

const getStatusText = (status: string) => {
  const texts: Record<string, string> = {
    pending: '待执行',
    running: '执行中',
    completed: '已完成',
    failed: '失败',
  }
  return texts[status] || status
}

const formatDate = (dateStr: string) => {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleString('zh-CN')
}

onMounted(() => {
  loadTasks()
})
</script>

<style scoped>
.scraper-task-list {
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

.form-tip {
  font-size: 12px;
  color: var(--text-tertiary);
  margin-top: 5px;
}
</style>
