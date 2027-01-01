<template>
  <div class="textbook-list">
    <PageHeader title="教材管理" description="导入与维护教材结构">
      <template #actions>
        <el-button type="danger" plain @click="confirmClearAll">
          <el-icon><Delete /></el-icon>
          清空数据
        </el-button>
        <el-button type="primary" @click="goToImport">
          <el-icon><Plus /></el-icon>
          导入新教材
        </el-button>
      </template>
    </PageHeader>

    <PanelCard>
      <div class="filter-section">
        <el-select v-model="filterSubject" placeholder="学科" clearable style="width: 120px" @change="loadTextbooks">
          <el-option label="数学" value="MA" />
          <el-option label="英语" value="EN" />
          <el-option label="语文" value="ZH" />
        </el-select>
        <el-select v-model="filterGrade" placeholder="年级" clearable style="width: 100px" @change="loadTextbooks">
          <el-option v-for="g in 12" :key="g" :label="`${g}年级`" :value="g" />
        </el-select>
        <el-input
          v-model="searchKeyword"
          placeholder="搜索教材名称/出版社"
          clearable
          style="width: 200px"
          @keyup.enter="loadTextbooks"
        >
          <template #append>
            <el-button :icon="Search" @click="loadTextbooks" />
          </template>
        </el-input>
      </div>
    </PanelCard>

    <PanelCard flush>
      <el-table :data="textbooks" v-loading="loading" style="width: 100%">
        <el-table-column prop="name" label="教材名称" min-width="200">
          <template #default="{ row }">
            <span class="textbook-name" @click="viewTextbook(row)">{{ row.name }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="publisher" label="出版社" width="120" />
        <el-table-column prop="subject" label="学科" width="80">
          <template #default="{ row }">
            <el-tag :type="getSubjectType(row.subject)" size="small">
              {{ getSubjectName(row.subject) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="grade" label="年级" width="80">
          <template #default="{ row }">
            {{ row.grade ? `${row.grade}年级` : '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="semester" label="学期" width="80">
          <template #default="{ row }">
            {{ row.semester || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="chapter_count" label="章节数" width="80" align="center" />
        <el-table-column prop="knowledge_point_count" label="知识点数" width="100" align="center" />
        <el-table-column prop="created_at" label="导入时间" width="160">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link @click="viewTextbook(row)">查看</el-button>
            <el-button type="danger" link @click="confirmDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-section">
        <el-pagination
          v-model:current-page="currentPage"
          :page-size="pageSize"
          :total="total"
          layout="total, prev, pager, next"
          @current-change="loadTextbooks"
        />
      </div>
    </PanelCard>

    <!-- 教材详情抽屉 -->
    <el-drawer
      v-model="drawerVisible"
      :title="currentTextbook?.name || '教材详情'"
      size="50%"
      direction="rtl"
    >
      <div v-if="currentTextbook" class="textbook-detail">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="教材名称">{{ currentTextbook.name }}</el-descriptions-item>
          <el-descriptions-item label="出版社">{{ currentTextbook.publisher || '-' }}</el-descriptions-item>
          <el-descriptions-item label="学科">{{ getSubjectName(currentTextbook.subject) }}</el-descriptions-item>
          <el-descriptions-item label="年级">{{ currentTextbook.grade ? `${currentTextbook.grade}年级` : '-' }}</el-descriptions-item>
          <el-descriptions-item label="学期">{{ currentTextbook.semester || '-' }}</el-descriptions-item>
          <el-descriptions-item label="章节总数">{{ currentTextbook.chapter_count }}</el-descriptions-item>
          <el-descriptions-item label="知识点总数">{{ currentTextbook.knowledge_point_count }}</el-descriptions-item>
        </el-descriptions>

        <h4 style="margin-top: 20px">📖 章节结构</h4>
        <div class="chapter-tree" v-loading="treeLoading">
          <el-tree
            v-if="chapterTree.length > 0"
            :data="chapterTree"
            :props="{ label: 'title', children: 'children' }"
            default-expand-all
            node-key="id"
          >
            <template #default="{ data }">
              <!-- 章节节点 -->
              <div v-if="data.type === 'chapter'" class="chapter-node" :style="{ paddingLeft: (data.level - 1) * 12 + 'px' }">
                <span class="chapter-code">{{ data.chapter_code }}</span>
                <span class="chapter-title">{{ data.title }}</span>
                <el-tag size="small" type="info" style="margin-left: 8px">
                  {{ data.knowledge_point_count || 0 }} 知识点
                </el-tag>
              </div>
              <!-- 知识点分组节点 -->
              <div v-else-if="data.type === 'knowledge_point_group'" class="kp-group-node">
                <el-icon><Folder /></el-icon>
                <span>{{ data.title }}</span>
              </div>
              <!-- 知识点节点 -->
              <div v-else-if="data.type === 'knowledge_point'" class="kp-node kp-clickable" @click="showKnowledgePointDetail(data)">
                <el-icon v-if="data.is_core" color="#E6A23C"><Star /></el-icon>
                <span class="kp-name">{{ data.name }}</span>
                <span class="kp-code">{{ data.code }}</span>
                <el-tag v-if="data.is_core" size="small" type="warning">核心</el-tag>
                <el-tag v-if="data.exam_point_count" size="small" type="success" style="margin-left: 4px">
                  {{ data.exam_point_count }} 考点
                </el-tag>
                <el-icon class="kp-detail-icon"><View /></el-icon>
              </div>
            </template>
          </el-tree>
          <el-empty v-else description="暂无章节数据" />
        </div>
      </div>
    </el-drawer>

    <!-- 知识点详情抽屉 -->
    <KnowledgePointDetailDrawer
      v-model="kpDetailVisible"
      :knowledge-point="selectedKnowledgePoint"
      @updated="handleKpUpdated"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Search, Star, Folder, Delete, View } from '@element-plus/icons-vue'
import { textbooksApi, type Textbook, type Chapter } from '@/api/textbooks'
import KnowledgePointDetailDrawer from '@/components/knowledge/KnowledgePointDetailDrawer.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import type { KnowledgePointBrief } from '@/api/explanations'

// 扩展章节类型，包含知识点
interface ChapterWithKnowledgePoints extends Chapter {
  knowledge_points?: Array<{
    id: string
    code?: string
    name: string
    is_core?: boolean
    exam_points?: any[]
    description?: string
    content_items?: any[]
    subject?: string
    curriculum?: string
    level?: string
    dimension?: string
    category?: string
  }>
}

const router = useRouter()
const route = useRoute()

// 数据
const textbooks = ref<Textbook[]>([])
const loading = ref(false)
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)

// 筛选
const filterSubject = ref('')
const filterGrade = ref<number | undefined>()
const searchKeyword = ref('')

// 抽屉
const drawerVisible = ref(false)
const currentTextbook = ref<Textbook | null>(null)
const chapterTree = ref<TreeNode[]>([])
const treeLoading = ref(false)

// 知识点详情抽屉
const kpDetailVisible = ref(false)
const selectedKnowledgePoint = ref<KnowledgePointBrief | null>(null)

// 显示知识点详情
const showKnowledgePointDetail = (data: any) => {
  // 使用原始知识点ID（kp_id），如果没有则从 id 中提取（去掉 kp- 前缀）
  const originalId = data.kp_id || (data.id?.startsWith('kp-') ? data.id.substring(3) : data.id)
  
  selectedKnowledgePoint.value = {
    id: originalId,  // 使用原始ID用于API调用
    name: data.name,
    code: data.code || '',
    subject: data.subject || '',
    dimension: data.dimension,
    curriculum: data.curriculum,
    level: data.kp_level,  // 使用 kp_level，因为 level 与章节级别冲突
    description: data.description,
    content_items: data.content_items,
  }
  kpDetailVisible.value = true
}

// 知识点更新后刷新
const handleKpUpdated = () => {
  // 可以在这里刷新章节数据
}

// 加载教材列表
const loadTextbooks = async () => {
  loading.value = true
  try {
    const response = await textbooksApi.getList({
      skip: (currentPage.value - 1) * pageSize.value,
      limit: pageSize.value,
      subject: filterSubject.value || undefined,
      grade: filterGrade.value,
      search: searchKeyword.value || undefined,
    })
    textbooks.value = response.items
    total.value = response.total
  } catch (error: any) {
    ElMessage.error(error.message || '加载教材列表失败')
  } finally {
    loading.value = false
  }
}

// 查看教材详情
const viewTextbook = async (textbook: Textbook) => {
  currentTextbook.value = textbook
  drawerVisible.value = true
  treeLoading.value = true

  try {
    const response = await textbooksApi.getById(textbook.id)
    // 构建树形结构
    chapterTree.value = buildTree(response.chapters)
  } catch (error: any) {
    ElMessage.error(error.message || '加载章节结构失败')
  } finally {
    treeLoading.value = false
  }
}

// 构建章节树（包含知识点）
interface TreeNode {
  id: string
  kp_id?: string  // 原始知识点ID（用于API调用）
  title: string
  chapter_code?: string
  level?: number
  knowledge_point_count?: number
  type: 'chapter' | 'knowledge_point_group' | 'knowledge_point'
  children?: TreeNode[]
  // 知识点字段
  code?: string
  name?: string
  is_core?: boolean
  exam_point_count?: number
  // 知识点详情展示所需字段
  description?: string
  content_items?: any[]
  subject?: string
  curriculum?: string
  kp_level?: string  // 知识点的级别（字符串）
  dimension?: string
}

const buildTree = (chapters: ChapterWithKnowledgePoints[]): TreeNode[] => {
  const map = new Map<string, TreeNode>()
  const roots: TreeNode[] = []

  // 第一遍：创建所有章节节点
  chapters.forEach(c => {
    // 创建知识点分组节点
    const kpGroupNode: TreeNode = {
      id: `kp-group-${c.id}`,
      title: `知识点 (${c.knowledge_points?.length || 0})`,
      type: 'knowledge_point_group',
      children: (c.knowledge_points || []).map(kp => ({
        id: `kp-${kp.id}`,
        kp_id: kp.id,  // 保存原始知识点ID，用于调用API
        title: kp.name,
        type: 'knowledge_point' as const,
        code: kp.code,
        name: kp.name,
        is_core: kp.is_core,
        exam_point_count: kp.exam_points?.length || 0,
        // 传递详情展示所需的字段
        description: kp.description,
        content_items: kp.content_items,
        subject: kp.subject,
        curriculum: kp.curriculum,
        kp_level: kp.level,
        dimension: kp.dimension || kp.category,
      }))
    }

    // 创建章节节点（先放知识点分组，再放子章节）
    map.set(c.chapter_code, {
      id: c.id,
      title: c.title,
      chapter_code: c.chapter_code,
      level: c.level,
      knowledge_point_count: c.knowledge_points?.length || 0,
      type: 'chapter',
      children: (c.knowledge_points && c.knowledge_points.length > 0) ? [kpGroupNode] : []
    })
  })

  // 第二遍：建立章节父子关系
  chapters.forEach(c => {
    const node = map.get(c.chapter_code)!
    if (c.parent_code && map.has(c.parent_code)) {
      const parent = map.get(c.parent_code)!
      if (!parent.children) parent.children = []
      // 子章节添加到父章节的children末尾
      parent.children.push(node)
    } else {
      // 没有父章节，作为根节点
      roots.push(node)
    }
  })

  // 按章节编码排序
  const sortByCode = (nodes: TreeNode[]) => {
    nodes.sort((a, b) => {
      const codeA = a.chapter_code || ''
      const codeB = b.chapter_code || ''
      return codeA.localeCompare(codeB, undefined, { numeric: true })
    })
    nodes.forEach(n => {
      if (n.children && n.children.length > 0) {
        sortByCode(n.children)
      }
    })
  }
  sortByCode(roots)

  return roots
}

// 确认删除
const confirmDelete = async (textbook: Textbook) => {
  try {
    await ElMessageBox.confirm(
      `确定要删除教材「${textbook.name}」吗？此操作将同时删除关联的章节和知识点数据，不可恢复。`,
      '删除确认',
      {
        confirmButtonText: '确定删除',
        cancelButtonText: '取消',
        type: 'warning',
      }
    )

    await textbooksApi.delete(textbook.id)
    ElMessage.success('删除成功')
    loadTextbooks()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '删除失败')
    }
  }
}

// 确认清空所有数据
const confirmClearAll = async () => {
  try {
    await ElMessageBox.confirm(
      '确定要清空所有教材和知识点数据吗？此操作将删除所有教材、章节、知识点及相关数据，不可恢复！',
      '清空确认',
      {
        confirmButtonText: '确定清空',
        cancelButtonText: '取消',
        type: 'warning',
        confirmButtonClass: 'el-button--danger',
      }
    )

    await textbooksApi.clearAll()
    ElMessage.success('已清空所有数据')
    loadTextbooks()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '清空失败')
    }
  }
}

// 跳转到导入页面
const goToImport = () => {
  router.push('/admin/knowledge-import')
}

// 辅助方法
const getSubjectName = (subject: string) => {
  const map: Record<string, string> = {
    MA: '数学',
    EN: '英语',
    ZH: '语文',
  }
  return map[subject] || subject
}

const getSubjectType = (subject: string): 'success' | 'primary' | 'warning' | 'info' => {
  const map: Record<string, 'success' | 'primary' | 'warning' | 'info'> = {
    MA: 'success',
    EN: 'primary',
    ZH: 'warning',
  }
  return map[subject] || 'info'
}

const formatDate = (dateStr?: string) => {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

onMounted(async () => {
  await loadTextbooks()
  // 检查是否有教材ID参数，自动打开详情
  const textbookId = route.query.textbook_id as string
  if (textbookId) {
    // 查找对应的教材
    const textbook = textbooks.value.find(t => t.id === textbookId)
    if (textbook) {
      viewTextbook(textbook)
    }
  }
})
</script>

<style scoped>
.textbook-list {
  max-width: 1280px;
  margin: 0 auto;
}

.filter-section {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.pagination-section {
  display: flex;
  justify-content: flex-end;
  padding: 14px 18px;
  border-top: 1px solid var(--border-light);
}

.textbook-name {
  color: var(--el-color-primary);
  cursor: pointer;
}

.textbook-name:hover {
  text-decoration: underline;
}

.textbook-detail {
  padding: 0 20px;
}

.chapter-tree {
  margin-top: 16px;
  max-height: 60vh;
  overflow-y: auto;
}

.chapter-node {
  display: flex;
  align-items: center;
  padding: 4px 0;
}

.chapter-code {
  color: #909399;
  font-size: 12px;
  margin-right: 8px;
  background: #f0f2f5;
  padding: 2px 6px;
  border-radius: 4px;
}

.chapter-title {
  font-weight: 600;
  color: #303133;
}

.kp-group-node {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 0;
  color: #606266;
  font-size: 13px;
}

.kp-group-node .el-icon {
  color: #909399;
}

.kp-node {
  display: flex;
  align-items: center;
  padding: 6px 10px;
  background: #f5f7fa;
  border-radius: 6px;
  margin: 2px 0;
  border-left: 3px solid var(--color-primary);
}

.kp-node:hover {
  background: #ecf5ff;
}

.kp-node .kp-name {
  font-weight: 500;
  color: #606266;
}

.kp-node .kp-code {
  margin-left: 8px;
  color: #909399;
  font-size: 11px;
  background: #ebeef5;
  padding: 1px 4px;
  border-radius: 3px;
}

.kp-node.kp-clickable {
  cursor: pointer;
  transition: all 0.2s;
}

.kp-node.kp-clickable:hover {
  background: #ecf5ff;
  transform: translateX(2px);
}

.kp-detail-icon {
  margin-left: auto;
  color: var(--color-primary);
  opacity: 0;
  transition: opacity 0.2s;
}

.kp-node.kp-clickable:hover .kp-detail-icon {
  opacity: 1;
}
</style>
