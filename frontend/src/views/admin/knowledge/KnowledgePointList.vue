<template>
  <div class="knowledge-point-list">
    <!-- 左侧树形导航 -->
    <div class="left-tree">
      <CategoryTree
        title="知识点分类"
        :data="treeData"
        :show-refresh="true"
        @node-click="handleTreeNodeClick"
        @refresh="loadTreeData"
      />
    </div>

    <!-- 右侧内容区域 -->
    <div class="right-content">
      <PageHeader title="知识点管理" description="维护知识点树、讲解生成与教材关联">
        <template #actions>
          <el-button type="success" @click="handleBatchGenerate" :loading="batchGenerating">
            <el-icon><MagicStick /></el-icon>
            AI批量生成讲解
          </el-button>
          <el-button type="primary" @click="handleCreate">
            <el-icon><Plus /></el-icon>
            新建知识点
          </el-button>
        </template>
      </PageHeader>

      <!-- 筛选区域 -->
      <PanelCard>
        <div class="filter-section">
          <el-select
            v-model="filters.textbook_id"
            placeholder="教材"
            clearable
            style="width: 160px"
            @change="handleTextbookChange"
          >
            <el-option
              v-for="tb in textbookOptions"
              :key="tb.id"
              :label="tb.name"
              :value="tb.id"
            />
          </el-select>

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
            <!-- 英语维度 -->
            <el-option-group label="英语">
              <el-option label="语法" value="grammar" />
              <el-option label="词汇" value="vocabulary" />
              <el-option label="话题" value="topic" />
              <el-option label="自然拼读" value="phonics" />
              <el-option label="文学" value="literature" />
              <el-option label="跨学科" value="cross_curricular" />
              <el-option label="句型" value="pattern" />
              <el-option label="技能" value="skill" />
            </el-option-group>
            <!-- 语文维度 -->
            <el-option-group label="语文">
              <el-option label="汉字" value="汉字" />
              <el-option label="阅读" value="阅读" />
              <el-option label="拼音" value="拼音" />
              <el-option label="写作" value="写作" />
              <el-option label="古文" value="古文" />
              <el-option label="词汇" value="词汇" />
              <el-option label="技能" value="技能" />
            </el-option-group>
            <!-- 数学维度 -->
            <el-option-group label="数学">
              <el-option label="概念" value="概念" />
              <el-option label="运算" value="运算" />
              <el-option label="应用" value="应用" />
            </el-option-group>
          </el-select>

          <el-select
            v-model="filters.curriculum"
            placeholder="教材体系"
            clearable
            style="width: 120px"
            @change="handleCurriculumChange"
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

          <el-input
            v-model="filters.keyword"
            placeholder="搜索知识点"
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

      <!-- 树形展示 -->
      <PanelCard flush>
        <div class="tree-container" v-loading="loading">
          <el-table
            :data="tableData"
            row-key="id"
            border
            default-expand-all
            :tree-props="{ children: 'children', hasChildren: 'hasChildren' }"
            :row-class-name="getRowClassName"
          >
            <el-table-column prop="name" label="名称" min-width="200">
              <template #default="{ row }">
                <div class="name-cell" :class="{ 'chapter-cell': row.is_chapter }">
                  <el-icon v-if="row.is_chapter"><Folder /></el-icon>
                  <span class="name">{{ row.name }}</span>
                  <el-tag v-if="row.dimension" size="small" type="info" class="dimension-tag">
                    {{ getDimensionLabel(row.dimension) }}
                  </el-tag>
                  <el-tag v-if="row.is_chapter" size="small" type="warning" class="chapter-tag">
                    章节
                  </el-tag>
                </div>
              </template>
            </el-table-column>

            <el-table-column prop="code" label="编码" width="180">
              <template #default="{ row }">
                <span class="code">{{ row.code || '-' }}</span>
              </template>
            </el-table-column>

            <el-table-column prop="curriculum" label="教材" width="100">
              <template #default="{ row }">
                {{ row.curriculum || '-' }}
              </template>
            </el-table-column>

            <el-table-column prop="level" label="级别" width="80">
              <template #default="{ row }">
                {{ row.level || '-' }}
              </template>
            </el-table-column>

            <el-table-column prop="unit" label="单元" width="80">
              <template #default="{ row }">
                {{ row.unit || '-' }}
              </template>
            </el-table-column>

            <el-table-column label="来源章节" min-width="180">
              <template #default="{ row }">
                <template v-if="!row.is_chapter && row.chapter_sources?.length">
                  <div class="chapter-sources">
                    <div v-for="(source, idx) in row.chapter_sources" :key="idx" class="source-item">
                      <el-link type="primary" @click="goToTextbook(source.textbook_id)">
                        {{ source.textbook_name }}
                      </el-link>
                      <span class="source-sep">/</span>
                      <el-tooltip :content="source.chapter_title" placement="top">
                        <span class="source-chapter">{{ source.chapter_code }}</span>
                      </el-tooltip>
                    </div>
                  </div>
                </template>
                <span v-else-if="!row.is_chapter" class="no-source">未关联</span>
                <span v-else>-</span>
              </template>
            </el-table-column>

            <el-table-column prop="stage" label="阶段" width="80">
              <template #default="{ row }">
                <el-tag v-if="row.stage" :type="getStageType(row.stage)" size="small">
                  {{ getStageLabel(row.stage) }}
                </el-tag>
                <span v-else>-</span>
              </template>
            </el-table-column>

            <el-table-column label="讲解" width="100">
              <template #default="{ row }">
                <template v-if="!row.is_chapter">
                  <el-tag v-if="explanationStatus[row.id]" type="success" size="small">
                    已生成
                  </el-tag>
                  <el-tag v-else type="info" size="small">
                    未生成
                  </el-tag>
                </template>
              </template>
            </el-table-column>

            <el-table-column label="关联题目" width="100">
              <template #default="{ row }">
                <template v-if="!row.is_chapter">
                  <el-tag :type="kpQuestionStats[row.id] ? 'primary' : 'info'" size="small">
                    {{ kpQuestionStats[row.id] || 0 }} 题
                  </el-tag>
                </template>
              </template>
            </el-table-column>

            <el-table-column label="操作" width="150" fixed="right">
              <template #default="{ row }">
                <!-- 章节节点不显示操作按钮；P1-3：主操作（编辑）+ 更多菜单，删除置底 danger 语义 -->
                <template v-if="!row.is_chapter">
                  <el-button type="primary" size="small" text @click="handleEdit(row)">
                    编辑
                  </el-button>
                  <el-dropdown trigger="click" class="row-more">
                    <el-button link size="small"><el-icon><MoreFilled /></el-icon></el-button>
                    <template #dropdown>
                      <el-dropdown-menu>
                        <el-dropdown-item @click="handleViewDetail(row)">讲解</el-dropdown-item>
                        <el-dropdown-item @click="handleShowLearningPath(row)">学习路径</el-dropdown-item>
                        <el-dropdown-item divided class="danger-item" @click="handleDelete(row)">删除</el-dropdown-item>
                      </el-dropdown-menu>
                    </template>
                  </el-dropdown>
                </template>
                <span v-else class="chapter-hint">章节结构</span>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <!-- 统计信息 -->
        <div class="stats-section">
          <el-tag>总计: {{ totalCount }} 个知识点</el-tag>
          <el-tag v-if="filters.dimension" type="info">
            {{ getDimensionLabel(filters.dimension) }}: {{ filteredCount }}
          </el-tag>
        </div>
      </PanelCard>
    </div>

    <!-- 编辑对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="500px"
      @close="resetForm"
    >
      <el-form
        ref="formRef"
        :model="formData"
        :rules="formRules"
        label-width="100px"
      >
        <el-form-item label="学科" prop="subject">
          <el-select v-model="formData.subject" placeholder="选择学科">
            <el-option label="英语" value="EN" />
            <el-option label="语文" value="ZH" />
            <el-option label="数学" value="MA" />
          </el-select>
        </el-form-item>

        <el-form-item label="知识点名称" prop="name">
          <el-input v-model="formData.name" placeholder="请输入知识点名称" />
        </el-form-item>

        <el-form-item label="知识点编码" prop="code">
          <el-input v-model="formData.code" placeholder="如: EN-PU0-G-BE-IS">
            <template #append>
              <el-tooltip content="编码格式: {学科}-{教材}-{维度}-{子维度}-{具体知识点}">
                <el-icon><QuestionFilled /></el-icon>
              </el-tooltip>
            </template>
          </el-input>
        </el-form-item>

        <el-form-item label="维度" prop="dimension">
          <el-select v-model="formData.dimension" placeholder="选择维度">
            <el-option label="语法" value="grammar" />
            <el-option label="词汇" value="vocabulary" />
            <el-option label="话题" value="topic" />
            <el-option label="自然拼读" value="phonics" />
            <el-option label="文学" value="literature" />
            <el-option label="跨学科" value="cross_curricular" />
            <el-option label="句型" value="pattern" />
            <el-option label="技能" value="skill" />
          </el-select>
        </el-form-item>

        <el-form-item label="教材体系" prop="curriculum">
          <el-input v-model="formData.curriculum" placeholder="如: Power Up" />
        </el-form-item>

        <el-form-item label="级别" prop="level">
          <el-input v-model="formData.level" placeholder="如: PU0, PU1" />
        </el-form-item>

        <el-form-item label="单元" prop="unit">
          <el-input v-model="formData.unit" placeholder="如: U1, U2" />
        </el-form-item>

        <el-form-item label="学习阶段" prop="stage">
          <el-select v-model="formData.stage" placeholder="选择学习阶段">
            <el-option label="初学" :value="1" />
            <el-option label="巩固" :value="2" />
            <el-option label="拓展" :value="3" />
          </el-select>
        </el-form-item>

        <el-form-item label="描述" prop="description">
          <el-input
            v-model="formData.description"
            type="textarea"
            :rows="3"
            placeholder="知识点描述说明"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="submitting">
          确定
        </el-button>
      </template>
    </el-dialog>

    <!-- 知识点详情抽屉 -->
    <KnowledgePointDetailDrawer
      v-model="detailDrawerVisible"
      :knowledge-point="selectedKnowledgePoint"
      @updated="handleExplanationUpdated"
      @edit="handleEditExplanation"
    />

    <!-- AI批量生成对话框 -->
    <el-dialog
      v-model="batchGenerateVisible"
      title="AI批量生成讲解"
      width="500px"
    >
      <el-form label-width="100px">
        <el-form-item label="生成模式">
          <el-radio-group v-model="batchGenerateMode">
            <el-radio value="basic">基础讲解</el-radio>
            <el-radio value="complete">完整讲解</el-radio>
            <el-radio value="exam">考试导向</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="生成风格">
          <el-radio-group v-model="batchGenerateStyle">
            <el-radio value="standard">标准风格</el-radio>
            <el-radio value="fun">趣味风格</el-radio>
            <el-radio value="exam">考试导向</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="筛选条件">
          <el-text type="info">
            将为当前筛选条件下未生成讲解的知识点生成内容
          </el-text>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="batchGenerateVisible = false">取消</el-button>
        <el-button type="primary" @click="executeBatchGenerate" :loading="batchGenerating">
          开始生成
        </el-button>
      </template>
    </el-dialog>

    <!-- 学习路径对话框 -->
    <LearningPathDialog
      v-model="learningPathVisible"
      :knowledge-point-id="selectedKpId"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus, Search, Refresh, QuestionFilled, Folder, MagicStick, MoreFilled } from '@element-plus/icons-vue'
import {
  knowledgePointsApi,
  type KnowledgePoint,
  type KnowledgePointTree,
  type KnowledgePointCreate,
  type KnowledgePointFilterParams,
  type ChapterSource,
} from '@/api/questions'
import { textbooksApi, knowledgePointSelectorApi } from '@/api/textbooks'
import { explanationsApi, type KnowledgePointBrief } from '@/api/explanations'
import CategoryTree, { type TreeNode } from '@/components/common/CategoryTree.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import KnowledgePointDetailDrawer from '@/components/knowledge/KnowledgePointDetailDrawer.vue'
import LearningPathDialog from '@/components/knowledge/LearningPathDialog.vue'

// 通用表格行类型（支持知识点树和教材章节树）
interface TableRowData {
  id: string
  name: string
  code?: string
  subject?: string
  dimension?: string
  curriculum?: string
  level?: string
  unit?: string
  stage?: number
  children?: TableRowData[]
  // 章节来源
  chapter_sources?: ChapterSource[]
  // 章节标记
  is_chapter?: boolean
  chapter_code?: string
}

// 状态
const router = useRouter()
const loading = ref(false)
const submitting = ref(false)
const dialogVisible = ref(false)
const isEdit = ref(false)
const formRef = ref<FormInstance>()
const tableData = ref<TableRowData[]>([])
const totalCount = ref(0)
const filteredCount = ref(0)

// 讲解状态
const explanationStatus = ref<Record<string, boolean>>({})

// 知识点关联题目数量
const kpQuestionStats = ref<Record<string, number>>({})

// 详情抽屉
const detailDrawerVisible = ref(false)
const selectedKnowledgePoint = ref<KnowledgePointBrief | null>(null)

// 学习路径对话框
const learningPathVisible = ref(false)
const selectedKpId = ref<string | null>(null)

// 批量生成
const batchGenerateVisible = ref(false)
const batchGenerating = ref(false)
const batchGenerateMode = ref<'basic' | 'complete' | 'exam'>('complete')
const batchGenerateStyle = ref<'standard' | 'fun' | 'exam'>('standard')

// 树形导航数据
const treeData = ref<TreeNode[]>([])
const currentTreeNode = ref<TreeNode | null>(null)

// 教材选项
const textbookOptions = ref<{ id: string; name: string }[]>([])

// 筛选条件
const filters = reactive<KnowledgePointFilterParams & { textbook_id?: string }>({
  subject: undefined,
  dimension: undefined,
  curriculum: undefined,
  level: undefined,
  keyword: undefined,
  textbook_id: undefined,
})

// 表单数据
const formData = reactive<KnowledgePointCreate & { id?: string; parent_id?: string }>({
  subject: 'EN',
  name: '',
  code: '',
  dimension: undefined,
  curriculum: undefined,
  level: undefined,
  stage: 1,
  unit: undefined,
  description: '',
  parent_id: undefined,
})

// 表单验证规则
const formRules: FormRules = {
  subject: [{ required: true, message: '请选择学科', trigger: 'change' }],
  name: [{ required: true, message: '请输入知识点名称', trigger: 'blur' }],
}

// 计算属性
const dialogTitle = computed(() => isEdit.value ? '编辑知识点' : '新建知识点')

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

function getDimensionLabel(dimension: string): string {
  return dimensionLabels[dimension] || dimension
}

// 阶段映射
function getStageLabel(stage: number): string {
  const labels: Record<number, string> = {
    1: '初学',
    2: '巩固',
    3: '拓展',
  }
  return labels[stage] || String(stage)
}

function getStageType(stage: number): 'success' | 'warning' | 'info' | 'primary' | 'danger' {
  const types: Record<number, 'success' | 'warning' | 'info'> = {
    1: 'success',
    2: 'warning',
    3: 'info',
  }
  return types[stage] || 'info'
}

// 加载树形导航数据
async function loadTreeData() {
  try {
    // 如果选择了教材，按教材层级显示
    if (filters.textbook_id) {
      await loadTextbookTree()
      return
    }
    
    // 获取所有知识点用于构建树
    const allPoints = await knowledgePointsApi.getList({ subject: filters.subject })
    
    // 构建树形数据
    const nodes: TreeNode[] = [
      {
        id: 'all',
        label: '全部知识点',
        stats: allPoints.length,
      },
    ]
    
    // 按学科分组
    const subjectMap = new Map<string, KnowledgePoint[]>()
    for (const point of allPoints) {
      const subject = point.subject || '其他'
      if (!subjectMap.has(subject)) {
        subjectMap.set(subject, [])
      }
      subjectMap.get(subject)!.push(point)
    }
    
    // 学科节点
    const subjectLabels: Record<string, string> = {
      EN: '英语',
      ZH: '语文',
      MA: '数学',
    }
    
    for (const [subject, points] of subjectMap) {
      // 按教材体系分组
      const curriculumMap = new Map<string, KnowledgePoint[]>()
      for (const point of points) {
        const curriculum = point.curriculum || '未分类'
        if (!curriculumMap.has(curriculum)) {
          curriculumMap.set(curriculum, [])
        }
        curriculumMap.get(curriculum)!.push(point)
      }
      
      const curriculumNodes: TreeNode[] = []
      for (const [curriculum, currPoints] of curriculumMap) {
        // 按级别分组
        const levelMap = new Map<string, KnowledgePoint[]>()
        for (const point of currPoints) {
          const level = point.level || '未分级'
          if (!levelMap.has(level)) {
            levelMap.set(level, [])
          }
          levelMap.get(level)!.push(point)
        }
        
        const levelNodes: TreeNode[] = []
        for (const [level, levelPoints] of levelMap) {
          levelNodes.push({
            id: `${subject}-${curriculum}-${level}`,
            label: level,
            stats: levelPoints.length,
            subject,
            curriculum,
            level,
          })
        }
        
        // 按级别排序（支持多种格式）
        levelNodes.sort((a, b) => {
          const getLevelOrder = (lvl: string): number => {
            if (lvl === '未分级') return 9999
            
            // 中文数字映射
            const chineseNumMap: Record<string, number> = {
              '一': 1, '二': 2, '三': 3, '四': 4, '五': 5,
              '六': 6, '七': 7, '八': 8, '九': 9, '十': 10,
              '十一': 11, '十二': 12
            }
            
            // PU0, PU1, PU2... 格式
            const puMatch = lvl.match(/PU(\d+)/i)
            if (puMatch) return parseInt(puMatch[1])
            
            // 中文年级学期格式：三年上、三年下、一年级上、一年级下
            const chineseMatch = lvl.match(/^(一|二|三|四|五|六|七|八|九|十|十一|十二)年级?(上|下)?$/)
            if (chineseMatch) {
              const gradeNum = chineseNumMap[chineseMatch[1]] || 1
              const semester = chineseMatch[2] === '上' ? 0 : (chineseMatch[2] === '下' ? 0.5 : 0)
              return gradeNum + semester
            }
            
            // 纯数字格式
            const numMatch = lvl.match(/^(\d+)$/)
            if (numMatch) return parseInt(numMatch[1])
            
            // 其他格式
            return 9998
          }
          return getLevelOrder(a.label) - getLevelOrder(b.label)
        })
        
        curriculumNodes.push({
          id: `${subject}-${curriculum}`,
          label: curriculum,
          stats: currPoints.length,
          subject,
          curriculum,
          children: levelNodes,
        })
      }
      
      // 按教材体系名称排序
      curriculumNodes.sort((a, b) => a.label.localeCompare(b.label, 'zh-CN'))
      
      nodes.push({
        id: `subject-${subject}`,
        label: subjectLabels[subject] || subject,
        stats: points.length,
        subject,
        children: curriculumNodes,
      })
    }
    
    treeData.value = nodes
  } catch (error) {
    console.error('加载树形数据失败:', error)
  }
}

// 加载教材层级树
async function loadTextbookTree() {
  if (!filters.textbook_id) return
  
  try {
    const response = await textbooksApi.getById(filters.textbook_id)
    const chapters = response.chapters || []
    
    // 统计知识点总数
    let totalKp = 0
    
    // 构建章节树（包含知识点）
    const chapterNodes: TreeNode[] = chapters.map((ch: any) => {
      const kpCount = ch.knowledge_points?.length || 0
      totalKp += kpCount
      
      // 知识点节点
      const kpNodes: TreeNode[] = (ch.knowledge_points || []).map((kp: any) => ({
        id: `kp-${kp.id}`,
        label: kp.name,
        stats: 1,
        knowledge_point_id: kp.id,
      }))
      
      return {
        id: `chapter-${ch.id}`,
        label: `${ch.chapter_code} ${ch.title}`,
        stats: kpCount,
        chapter_id: ch.id,
        children: kpNodes,
      }
    })
    
    treeData.value = [
      {
        id: 'all',
        label: response.textbook?.name || '全部知识点',
        stats: totalKp,
      },
      ...chapterNodes,
    ]
  } catch (error) {
    console.error('加载教材树形数据失败:', error)
  }
}

// 处理树节点点击
function handleTreeNodeClick(node: TreeNode) {
  currentTreeNode.value = node
  
  if (node.id === 'all') {
    // 全部知识点
    filters.subject = undefined
    filters.curriculum = undefined
    filters.level = undefined
  } else if (node.id.toString().startsWith('subject-')) {
    // 学科节点
    filters.subject = node.subject as any
    filters.curriculum = undefined
    filters.level = undefined
  } else if (node.level && node.curriculum) {
    // 级别节点
    filters.subject = node.subject as any
    filters.curriculum = node.curriculum as any
    filters.level = node.level as any
  } else if (node.curriculum) {
    // 教材体系节点
    filters.subject = node.subject as any
    filters.curriculum = node.curriculum as any
    filters.level = undefined
  }
  
  loadData()
}

// 加载数据
async function loadData() {
  loading.value = true
  try {
    // 如果选择了教材，按教材章节层级展示
    if (filters.textbook_id) {
      const response = await textbooksApi.getById(filters.textbook_id)
      const chapters = response.chapters || []
      
      // 构建章节树形数据
      tableData.value = buildTextbookTree(chapters)
      totalCount.value = countNodes(tableData.value)
      filteredCount.value = totalCount.value
    } else {
      // 否则使用知识点的树形结构
      const tree = await knowledgePointsApi.getTree(filters)
      // 转换为通用格式
      tableData.value = convertKnowledgeTreeToTableData(tree)
      totalCount.value = countNodes(tableData.value)

      // 获取筛选后的数量
      const list = await knowledgePointsApi.getList(filters)
      filteredCount.value = list.length
    }
    
    // 加载讲解状态
    await loadExplanationStatus()
    
    // 加载知识点关联题目数量
    await loadKpQuestionStats()
  } catch (error) {
    console.error('加载知识点失败:', error)
    ElMessage.error('加载知识点失败')
  } finally {
    loading.value = false
  }
}

// 将 KnowledgePointTree 转换为 TableRowData
function convertKnowledgeTreeToTableData(tree: KnowledgePointTree[]): TableRowData[] {
  return tree.map(node => ({
    id: node.id,
    name: node.name,
    code: node.code,
    subject: node.subject,
    dimension: node.dimension,
    curriculum: node.curriculum,
    level: node.level,
    unit: node.unit,
    stage: node.stage,
    chapter_sources: node.chapter_sources,
    children: node.children ? convertKnowledgeTreeToTableData(node.children) : undefined,
  }))
}

// 构建教材章节树（知识点管理页面使用）
function buildTextbookTree(chapters: any[]): TableRowData[] {
  const map = new Map<string, TableRowData>()
  const roots: TableRowData[] = []

  // 第一遍：创建所有章节节点
  chapters.forEach((c: any) => {
    // 创建知识点节点
    const kpNodes: TableRowData[] = (c.knowledge_points || []).map((kp: any) => ({
      id: kp.id,
      name: kp.name,
      code: kp.code,
      dimension: kp.dimension,
      curriculum: kp.curriculum,
      level: kp.level,
      unit: kp.unit,
      stage: kp.stage,
    }))

    // 创建章节节点
    map.set(c.chapter_code, {
      id: `chapter-${c.id}`,
      name: `${c.chapter_code} ${c.title}`,
      chapter_code: c.chapter_code,
      is_chapter: true,
      children: kpNodes.length > 0 ? kpNodes : undefined,
    })
  })

  // 第二遍：建立章节父子关系
  chapters.forEach((c: any) => {
    const node = map.get(c.chapter_code)!
    if (c.parent_code && map.has(c.parent_code)) {
      const parent = map.get(c.parent_code)!
      if (!parent.children) parent.children = []
      parent.children.push(node)
    } else {
      roots.push(node)
    }
  })

  // 按章节编码排序
  const sortByCode = (nodes: TableRowData[]) => {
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

// 统计节点数量
function countNodes(nodes: TableRowData[]): number {
  let count = 0
  for (const node of nodes) {
    count += 1
    if (node.children && node.children.length > 0) {
      count += countNodes(node.children)
    }
  }
  return count
}

// 获取行样式类名
function getRowClassName({ row }: { row: TableRowData }): string {
  return row.is_chapter ? 'chapter-row' : ''
}

// 处理筛选变化
function handleFilterChange() {
  loadData()
}

// 处理教材变化
function handleCurriculumChange() {
  filters.level = undefined
  handleFilterChange()
}

// 处理教材筛选变化
function handleTextbookChange() {
  // 当选择教材时，清空其他筛选条件
  if (filters.textbook_id) {
    filters.curriculum = undefined
    filters.level = undefined
  }
  handleFilterChange()
  loadTreeData()
}

// 加载教材选项
async function loadTextbookOptions() {
  try {
    const response = await textbooksApi.getList({ limit: 100 })
    textbookOptions.value = response.items.map((tb: any) => ({
      id: tb.id,
      name: tb.name
    }))
  } catch (error) {
    console.error('加载教材选项失败', error)
  }
}

// 关键词搜索（防抖）
let searchTimer: ReturnType<typeof setTimeout> | null = null
function handleKeywordSearch() {
  if (searchTimer) {
    clearTimeout(searchTimer)
  }
  searchTimer = setTimeout(() => {
    loadData()
  }, 300)
}

// 新建知识点
function handleCreate() {
  isEdit.value = false
  resetFormData()
  dialogVisible.value = true
}

// 编辑知识点
async function handleEdit(row: KnowledgePoint) {
  isEdit.value = true
  try {
    const detail = await knowledgePointsApi.getById(row.id)
    Object.assign(formData, {
      id: detail.id,
      subject: detail.subject,
      name: detail.name,
      code: detail.code,
      dimension: detail.dimension,
      curriculum: detail.curriculum,
      level: detail.level,
      stage: detail.stage || 1,
      unit: detail.unit,
      description: detail.description,
      parent_id: detail.parent_id,
    })
    dialogVisible.value = true
  } catch (error) {
    ElMessage.error('获取知识点详情失败')
  }
}

// 删除知识点
async function handleDelete(row: KnowledgePoint) {
  try {
    await ElMessageBox.confirm(
      `确定要删除知识点 "${row.name}" 吗？删除后不可恢复。`,
      '删除确认',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
      }
    )

    await knowledgePointsApi.delete(row.id)
    ElMessage.success('删除成功')
    loadData()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

// 提交表单
async function handleSubmit() {
  if (!formRef.value) return

  await formRef.value.validate(async (valid) => {
    if (!valid) return

    submitting.value = true
    try {
      if (isEdit.value && formData.id) {
        await knowledgePointsApi.update(formData.id, formData)
        ElMessage.success('更新成功')
      } else {
        await knowledgePointsApi.create(formData)
        ElMessage.success('创建成功')
      }
      dialogVisible.value = false
      loadData()
    } catch (error) {
      ElMessage.error(isEdit.value ? '更新失败' : '创建失败')
    } finally {
      submitting.value = false
    }
  })
}

// 重置表单数据
function resetFormData() {
  Object.assign(formData, {
    id: undefined,
    subject: 'EN',
    name: '',
    code: '',
    dimension: undefined,
    curriculum: undefined,
    level: undefined,
    stage: 1,
    unit: undefined,
    description: '',
    parent_id: undefined,
  })
}

// 重置表单
function resetForm() {
  formRef.value?.resetFields()
  resetFormData()
}

// 查看知识点详情
function handleViewDetail(row: TableRowData) {
  selectedKnowledgePoint.value = {
    id: row.id,
    name: row.name,
    code: row.code,
    subject: row.subject || '',
    dimension: row.dimension,
    curriculum: row.curriculum,
    level: row.level,
  }
  detailDrawerVisible.value = true
}

// 讲解更新后刷新状态
function handleExplanationUpdated() {
  loadExplanationStatus()
}

// 编辑讲解
function handleEditExplanation(_kp: KnowledgePointBrief) {
  // 跳转到讲解编辑页面
  detailDrawerVisible.value = false
  ElMessage.info('请在讲解管理页面编辑详细内容')
}

// 显示学习路径
function handleShowLearningPath(row: TableRowData) {
  selectedKpId.value = row.id
  learningPathVisible.value = true
}

// 跳转到教材详情页
function goToTextbook(textbookId: string) {
  // 使用路由跳转到教材管理页面并打开详情
  router.push({ path: '/admin/textbooks', query: { highlight: textbookId } })
}

// 加载讲解状态
async function loadExplanationStatus() {
  // 获取所有知识点ID
  const kpIds = getAllKnowledgePointIds(tableData.value)
  if (kpIds.length === 0) return
  
  try {
    const status = await explanationsApi.checkExplanationStatus(kpIds)
    explanationStatus.value = status
  } catch (error) {
    console.error('加载讲解状态失败:', error)
  }
}

// 加载知识点关联题目数量
async function loadKpQuestionStats() {
  try {
    const stats = await knowledgePointSelectorApi.getStats()
    kpQuestionStats.value = stats
  } catch (error) {
    console.error('加载知识点统计失败:', error)
  }
}

// 获取所有知识点ID（递归）
function getAllKnowledgePointIds(nodes: TableRowData[]): string[] {
  const ids: string[] = []
  for (const node of nodes) {
    if (!node.is_chapter && node.id) {
      ids.push(node.id)
    }
    if (node.children?.length) {
      ids.push(...getAllKnowledgePointIds(node.children))
    }
  }
  return ids
}

// 打开批量生成对话框
function handleBatchGenerate() {
  batchGenerateMode.value = 'complete'
  batchGenerateStyle.value = 'standard'
  batchGenerateVisible.value = true
}

// 执行批量生成
async function executeBatchGenerate() {
  // 获取未生成讲解的知识点ID
  const kpIds = getAllKnowledgePointIds(tableData.value)
  const ungeneratedIds = kpIds.filter(id => !explanationStatus.value[id])
  
  if (ungeneratedIds.length === 0) {
    ElMessage.warning('所有知识点已有讲解，无需生成')
    batchGenerateVisible.value = false
    return
  }
  
  batchGenerating.value = true
  try {
    const results = await explanationsApi.aiGenerate({
      knowledge_point_ids: ungeneratedIds,
      mode: batchGenerateMode.value,
      style: batchGenerateStyle.value,
    })
    
    const successCount = results.filter(r => r.success).length
    ElMessage.success(`成功生成 ${successCount} 个讲解`)
    batchGenerateVisible.value = false
    
    // 刷新状态
    await loadExplanationStatus()
  } catch (error) {
    console.error('批量生成失败:', error)
    ElMessage.error('批量生成失败')
  } finally {
    batchGenerating.value = false
  }
}

// 初始化
onMounted(() => {
  loadTextbookOptions()
  loadTreeData()
  loadData()
})
</script>

<style scoped>
.knowledge-point-list {
  display: flex;
  height: calc(100vh - 120px);
  padding: 20px;
  gap: 16px;
}

/* 章节行样式 */
:deep(.chapter-row) {
  background-color: #fafafa !important;
}

:deep(.chapter-row:hover > td) {
  background-color: #f5f7fa !important;
}

.left-tree {
  width: 240px;
  flex-shrink: 0;
  min-height: 100%;
}

.right-content {
  flex: 1;
  min-width: 0;
  overflow: auto;
}

.filter-section {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.tree-container {
  min-height: 400px;
}

.name-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.name-cell.chapter-cell {
  font-weight: 600;
  color: #303133;
}

.name-cell.chapter-cell .el-icon {
  color: #E6A23C;
}

.chapter-tag {
  margin-left: 4px;
}

.name {
  font-weight: 500;
}

.chapter-hint {
  color: #909399;
  font-size: 12px;
}

.dimension-tag {
  font-size: 11px;
}

.code {
  font-family: monospace;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.stats-section {
  margin: 0;
  padding: 14px 18px;
  display: flex;
  gap: 8px;
  border-top: 1px solid var(--border-light);
}

@media (max-width: 768px) {
  .knowledge-point-list {
    flex-direction: column;
    height: auto;
  }

  .left-tree {
    width: 100%;
    max-height: 250px;
    overflow-y: auto;
  }

  .right-content {
    padding: 0;
  }
}

/* 章节来源样式 */
.chapter-sources {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.source-item {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
}

.source-sep {
  color: #c0c4cc;
}

.source-chapter {
  color: #606266;
  cursor: pointer;
}

.source-chapter:hover {
  color: var(--color-primary);
}

.no-source {
  color: #c0c4cc;
  font-size: 12px;
}
</style>
