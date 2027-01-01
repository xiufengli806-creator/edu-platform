<template>
  <div class="class-knowledge-graph">
    <PageHeader
      title="班级知识图谱"
      description="查看班级整体知识点掌握情况，红色节点为共性薄弱点；可用 AI 生成知识点前置关系"
    >
      <template #actions>
        <el-button type="primary" plain @click="openAiDialog">
          AI 生成前置关系
        </el-button>
      </template>
    </PageHeader>

    <PanelCard>
      <div class="filters">
        <el-select v-model="selectedClassId" placeholder="选择班级" style="width: 200px" @change="loadGraph">
          <el-option v-for="cls in classes" :key="cls.id" :label="cls.name" :value="cls.id" />
        </el-select>
        <el-select v-model="subject" style="width: 140px" @change="onSubjectChange">
          <el-option label="数学" value="MA" />
          <el-option label="英语" value="EN" />
          <el-option label="语文" value="ZH" />
        </el-select>
        <el-select
          v-if="levels.length > 0"
          v-model="level"
          placeholder="选择年级学期"
          style="width: 180px"
          @change="loadGraph"
        >
          <el-option
            v-for="lv in levels"
            :key="lv.level"
            :label="`${lv.level}（${lv.count}个知识点）`"
            :value="lv.level"
          />
        </el-select>
        <span v-if="classInfo" class="class-info-tip">
          {{ classInfo.className }} · {{ classInfo.studentCount }} 名学生
        </span>
      </div>
    </PanelCard>

    <!-- 图谱 -->
    <KnowledgeGraph
      :nodes="nodes"
      :edges="edges"
      :categories="categories"
      mode="teacher"
      :loading="loading"
      @node-click="onNodeClick"
    />

    <!-- 节点详情弹窗（班级薄弱明细） -->
    <el-dialog v-model="nodeDetailVisible" :title="selectedNode?.name || '知识点'" width="480px">
      <div v-if="selectedNode" class="node-detail">
        <div class="detail-row">
          <span class="label">知识点：</span>{{ selectedNode.name }}
        </div>
        <div class="detail-row" v-if="selectedNode.level">
          <span class="label">级别：</span>{{ selectedNode.level }}
          <span v-if="selectedNode.unit">（{{ selectedNode.unit }}）</span>
        </div>
        <div class="detail-row">
          <span class="label">班级情况：</span>
          <el-tag :type="weakTagType(selectedNode.weak_level || 'none')" effect="dark">
            {{ weakLabel(selectedNode.weak_level || 'none') }}
          </el-tag>
        </div>
        <el-alert
          v-if="selectedNode.weak_level === 'severe'"
          type="error"
          :closable="false"
          show-icon
          title="超过一半学生在该知识点上处于假会/模糊/空白状态，建议课堂重点讲解"
          style="margin-top: 12px"
        />
        <el-alert
          v-else-if="selectedNode.weak_level === 'mild'"
          type="warning"
          :closable="false"
          show-icon
          title="部分学生该知识点掌握不牢，建议布置针对性练习"
          style="margin-top: 12px"
        />
      </div>
    </el-dialog>

    <!-- AI 生成前置关系对话框 -->
    <el-dialog v-model="aiDialogVisible" title="AI 生成知识点前置关系" width="720px" :close-on-click-modal="false">
      <div class="ai-dialog-body">
        <div class="ai-filters">
          <el-select v-model="aiSubject" style="width: 140px" @change="onAiSubjectChange">
            <el-option label="数学" value="MA" />
            <el-option label="英语" value="EN" />
            <el-option label="语文" value="ZH" />
          </el-select>
          <el-select
            v-if="aiLevels.length > 0"
            v-model="aiLevel"
            placeholder="选择年级学期"
            style="width: 180px"
          >
            <el-option
              v-for="lv in aiLevels"
              :key="lv.level"
              :label="`${lv.level}（${lv.count}个知识点）`"
              :value="lv.level"
            />
          </el-select>
          <el-button type="primary" :loading="aiGenerating" @click="generateSuggestions">
            {{ aiGenerating ? 'AI 分析中...' : '开始生成' }}
          </el-button>
        </div>

        <div v-if="suggestions.length > 0" class="suggestions-area">
          <div class="suggestions-header">
            <span>AI 建议 {{ suggestions.length }} 条（可勾选后保存），已匹配 {{ matchedCount }} 条</span>
            <el-button size="small" @click="toggleSelectAll">
              {{ allSelected ? '取消全选' : '全选可用项' }}
            </el-button>
          </div>
          <el-table :data="suggestions" size="small" max-height="360" @selection-change="onSelectionChange" ref="suggestTableRef">
            <el-table-column type="selection" width="44" :selectable="(row: any) => row.matched" />
            <el-table-column label="需先学（前置）" prop="prerequisite_name" min-width="160" />
            <el-table-column label="→" width="40" align="center">
              <template #default>→</template>
            </el-table-column>
            <el-table-column label="再学（目标）" prop="kp_name" min-width="160" />
            <el-table-column label="状态" width="90">
              <template #default="{ row }">
                <el-tag v-if="row.matched" size="small" type="success">可保存</el-tag>
                <el-tag v-else size="small" type="info">名称未匹配</el-tag>
              </template>
            </el-table-column>
          </el-table>
        </div>
        <el-empty v-else-if="aiGenerated && !aiGenerating" description="AI 未返回有效建议，可重试" :image-size="60" />
      </div>
      <template #footer>
        <el-button @click="aiDialogVisible = false">关闭</el-button>
        <el-button
          type="primary"
          :disabled="selectedSuggestions.length === 0"
          :loading="confirming"
          @click="confirmSelected"
        >
          保存选中的 {{ selectedSuggestions.length }} 条关系
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import { classesApi, type ClassInfo } from '@/api/classes'
import {
  getClassGraph,
  getGraphStructure,
  aiSuggestPrerequisites,
  bulkConfirmPrerequisites,
  type GraphNode,
  type GraphEdge,
  type LevelInfo,
  type PrerequisiteSuggestion,
} from '@/api/knowledgeGraph'
import KnowledgeGraph from '@/components/knowledge/KnowledgeGraph.vue'

// ============ 班级图谱状态 ============
const classes = ref<ClassInfo[]>([])
const selectedClassId = ref('')
const subject = ref('MA')
const level = ref('')
const levels = ref<LevelInfo[]>([])
const nodes = ref<GraphNode[]>([])
const edges = ref<GraphEdge[]>([])
const categories = ref<string[]>([])
const loading = ref(false)
const classInfo = ref<{ className: string; studentCount: number } | null>(null)

// 节点详情
const nodeDetailVisible = ref(false)
const selectedNode = ref<GraphNode | null>(null)

// ============ AI 生成状态 ============
const aiDialogVisible = ref(false)
const aiSubject = ref('MA')
const aiLevel = ref('')
const aiLevels = ref<LevelInfo[]>([])
const aiGenerating = ref(false)
const aiGenerated = ref(false)
const suggestions = ref<PrerequisiteSuggestion[]>([])
const selectedSuggestions = ref<PrerequisiteSuggestion[]>([])
const confirming = ref(false)
const suggestTableRef = ref()

const matchedCount = computed(() => suggestions.value.filter(s => s.matched).length)
const allSelected = computed(
  () => matchedCount.value > 0 && selectedSuggestions.value.length === matchedCount.value
)

function weakLabel(w: string): string {
  const map: Record<string, string> = { severe: '严重薄弱', mild: '轻度薄弱', none: '正常' }
  return map[w] || w
}

function weakTagType(w: string): 'danger' | 'warning' | 'success' {
  const map: Record<string, 'danger' | 'warning' | 'success'> = {
    severe: 'danger', mild: 'warning', none: 'success',
  }
  return map[w] || 'success'
}

// ============ 班级图谱逻辑 ============

async function loadClasses() {
  try {
    try {
      classes.value = await classesApi.getMyClasses()
    } catch {
      classes.value = []
    }
    // 无授课班级（如管理员）时回退到全部班级列表
    if (classes.value.length === 0) {
      const listResp = await classesApi.getList({ page: 1, page_size: 100 })
      classes.value = listResp.items || []
    }
    if (classes.value.length > 0 && !selectedClassId.value) {
      selectedClassId.value = classes.value[0].id
      await loadGraph()
    }
  } catch (error) {
    console.error('Failed to load classes:', error)
    ElMessage.error('加载班级列表失败')
  }
}

async function loadGraph() {
  if (!selectedClassId.value) return
  loading.value = true
  classInfo.value = null
  try {
    const result = await getClassGraph(selectedClassId.value, subject.value, level.value || undefined)
    if (result.needs_level_selection) {
      levels.value = result.levels || []
      nodes.value = []
      edges.value = []
      categories.value = []
      if (levels.value.length > 0 && !level.value) {
        level.value = levels.value[0].level
        await loadGraph()
        return
      }
    } else {
      nodes.value = (result.nodes || []) as GraphNode[]
      edges.value = (result.edges || []) as GraphEdge[]
      categories.value = result.categories || []
      classInfo.value = {
        className: result.class_name || '',
        studentCount: result.student_count || 0,
      }
    }
  } catch (error) {
    console.error('Failed to load class graph:', error)
    ElMessage.error('加载班级图谱失败')
  } finally {
    loading.value = false
  }
}

async function onSubjectChange() {
  level.value = ''
  levels.value = []
  await loadGraph()
}

function onNodeClick(node: GraphNode) {
  selectedNode.value = node
  nodeDetailVisible.value = true
}

// ============ AI 生成逻辑 ============

function openAiDialog() {
  aiDialogVisible.value = true
  aiSubject.value = subject.value
  aiLevel.value = level.value
  suggestions.value = []
  selectedSuggestions.value = []
  aiGenerated.value = false
  loadAiLevels()
}

async function loadAiLevels() {
  try {
    const result = await getGraphStructure(aiSubject.value)
    if (result.needs_level_selection) {
      aiLevels.value = result.levels || []
      if (aiLevels.value.length > 0 && !aiLevel.value) {
        aiLevel.value = aiLevels.value[0].level
      }
    } else {
      aiLevels.value = []
      aiLevel.value = ''
    }
  } catch (error) {
    console.error('Failed to load levels:', error)
  }
}

async function onAiSubjectChange() {
  aiLevel.value = ''
  suggestions.value = []
  selectedSuggestions.value = []
  aiGenerated.value = false
  await loadAiLevels()
}

async function generateSuggestions() {
  aiGenerating.value = true
  suggestions.value = []
  selectedSuggestions.value = []
  try {
    const result = await aiSuggestPrerequisites(aiSubject.value, aiLevel.value || undefined)
    suggestions.value = result.suggestions
    aiGenerated.value = true
    if (result.matched > 0) {
      ElMessage.success(`AI 生成 ${result.total} 条建议，其中 ${result.matched} 条可直接保存`)
    } else {
      ElMessage.warning('AI 生成的建议未能匹配到知识点，请重试')
    }
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || 'AI 生成失败')
  } finally {
    aiGenerating.value = false
  }
}

function onSelectionChange(rows: PrerequisiteSuggestion[]) {
  selectedSuggestions.value = rows
}

function toggleSelectAll() {
  const table = suggestTableRef.value
  if (!table) return
  if (allSelected.value) {
    table.clearSelection()
  } else {
    suggestions.value.forEach(row => {
      if (row.matched) table.toggleRowSelection(row, true)
    })
  }
}

async function confirmSelected() {
  const pairs = selectedSuggestions.value
    .filter(s => s.kp_id && s.prerequisite_id)
    .map(s => ({ kp_id: s.kp_id as string, prerequisite_kp_id: s.prerequisite_id as string }))
  if (pairs.length === 0) return

  confirming.value = true
  try {
    const result = await bulkConfirmPrerequisites(pairs)
    ElMessage.success(`保存成功 ${result.created} 条${result.skipped > 0 ? `，跳过已存在 ${result.skipped} 条` : ''}`)
    aiDialogVisible.value = false
    // 刷新图谱以显示新的前置边
    await loadGraph()
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '保存失败')
  } finally {
    confirming.value = false
  }
}

onMounted(() => {
  loadClasses()
})
</script>

<style scoped>
.class-knowledge-graph {
  max-width: 1200px;
  margin: 0 auto;
}

.filters {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.class-info-tip {
  font-size: 13px;
  color: var(--text-secondary);
}

.node-detail .detail-row {
  margin-bottom: 10px;
  font-size: 14px;
}

.node-detail .label {
  color: var(--el-text-color-secondary);
}

.ai-dialog-body {
  min-height: 120px;
}

.ai-filters {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
  flex-wrap: wrap;
}

.suggestions-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
  font-size: 13px;
  color: var(--el-text-color-secondary);
}
</style>
