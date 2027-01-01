<template>
  <div class="knowledge-point-selector">
    <!-- 筛选区域 -->
    <div class="filter-section">
      <el-select
        v-model="filters.subject"
        placeholder="科目"
        size="small"
        class="filter-item"
        @change="handleSubjectChange"
      >
        <el-option
          v-for="s in filterOptions.subjects"
          :key="s.value"
          :label="s.label"
          :value="s.value"
        />
      </el-select>

      <el-select
        v-model="filters.curriculum"
        placeholder="教材体系"
        clearable
        size="small"
        class="filter-item"
        @change="handleCurriculumChange"
      >
        <el-option
          v-for="c in filterOptions.curriculums"
          :key="c.value"
          :label="c.label"
          :value="c.value"
        />
      </el-select>

      <el-select
        v-model="filters.level"
        placeholder="级别"
        clearable
        size="small"
        class="filter-item"
        @change="handleFilterChange"
      >
        <el-option
          v-for="l in filterOptions.levels"
          :key="l.value"
          :label="l.label"
          :value="l.value"
        />
      </el-select>

      <el-select
        v-model="filters.dimension"
        placeholder="知识点类别"
        clearable
        size="small"
        class="filter-item"
        @change="handleFilterChange"
      >
        <el-option
          v-for="d in filterOptions.dimensions"
          :key="d.value"
          :label="d.label"
          :value="d.value"
        />
      </el-select>

      <el-input
        v-model="filters.keyword"
        placeholder="搜索知识点"
        clearable
        size="small"
        class="filter-item keyword-input"
        @input="handleKeywordSearch"
      >
        <template #prefix>
          <el-icon><Search /></el-icon>
        </template>
      </el-input>
    </div>

    <!-- 知识点列表 -->
    <div class="knowledge-list" v-loading="loading">
      <el-tree
        ref="treeRef"
        :data="treeData"
        :props="treeProps"
        :node-key="'id'"
        :default-expand-all="false"
        :expand-on-click-node="false"
        :highlight-current="true"
        @node-click="handleNodeClick"
      >
        <template #default="{ data }">
          <div class="tree-node">
            <span class="node-label">{{ data.name }}</span>
            <span v-if="data.code" class="node-code">{{ data.code }}</span>
            <span v-if="data.dimension" class="node-tag">{{ getDimensionLabel(data.dimension) }}</span>
          </div>
        </template>
      </el-tree>

      <!-- 无数据提示 -->
      <el-empty v-if="!loading && treeData.length === 0" description="暂无知识点数据" />
    </div>

    <!-- 已选知识点 -->
    <div class="selected-section" v-if="selectedPoints.length > 0">
      <div class="selected-header">
        <span>已选知识点 ({{ selectedPoints.length }})</span>
        <el-button type="text" size="small" @click="clearSelection">清空</el-button>
      </div>
      <div class="selected-list">
        <el-tag
          v-for="point in selectedPoints"
          :key="point.id"
          closable
          :type="point.is_primary ? 'primary' : 'info'"
          @close="removeSelected(point)"
        >
          {{ point.name }}
          <span v-if="point.is_primary" class="primary-badge">主</span>
        </el-tag>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import { knowledgePointsApi, type KnowledgePoint, type KnowledgePointTree, type KnowledgePointFilterParams } from '@/api/questions'

// Props
interface Props {
  modelValue?: string[]  // 已选知识点ID列表
  subject?: string       // 学科
  multiple?: boolean     // 是否多选
}

const props = withDefaults(defineProps<Props>(), {
  modelValue: () => [],
  subject: 'EN',
  multiple: true,
})

// Emits
const emit = defineEmits<{
  (e: 'update:modelValue', value: string[]): void
  (e: 'change', points: KnowledgePoint[]): void
}>()

// 状态
const loading = ref(false)
const treeRef = ref()
const treeData = ref<KnowledgePointTree[]>([])
const allPoints = ref<KnowledgePoint[]>([])
const selectedPoints = ref<Array<KnowledgePoint & { is_primary?: boolean }>>([])

// 筛选条件
const filters = reactive<KnowledgePointFilterParams>({
  subject: props.subject,
  dimension: undefined,
  curriculum: undefined,
  level: undefined,
  keyword: undefined,
})

// 树形配置
const treeProps = {
  children: 'children',
  label: 'name',
}

// 筛选选项（从后端动态加载）
interface FilterOption {
  value: string
  label: string
}
const filterOptions = reactive({
  subjects: [{ value: 'EN', label: '英语' }] as FilterOption[],
  dimensions: [] as FilterOption[],
  curriculums: [] as FilterOption[],
  levels: [] as FilterOption[],
})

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

// 加载筛选选项
async function loadFilterOptions() {
  try {
    const [dimensions, curriculums, levels] = await Promise.all([
      knowledgePointsApi.getDimensions(filters.subject),
      knowledgePointsApi.getCurriculums(filters.subject),
      knowledgePointsApi.getLevels(filters.curriculum || undefined),
    ])
    filterOptions.dimensions = dimensions.map(d => ({ value: d, label: dimensionLabels[d] || d }))
    filterOptions.curriculums = curriculums.map(c => ({ value: c, label: c }))
    filterOptions.levels = levels.map(l => ({ value: l, label: l }))
    // 学科列表固定
    filterOptions.subjects = [
      { value: 'EN', label: '英语' },
      { value: 'ZH', label: '语文' },
      { value: 'MA', label: '数学' },
    ]
  } catch (error) {
    console.error('加载筛选选项失败:', error)
  }
}

// 加载知识点数据
async function loadKnowledgePoints() {
  loading.value = true
  try {
    // 获取树形数据
    const tree = await knowledgePointsApi.getTree({
      subject: filters.subject,
      dimension: filters.dimension,
      curriculum: filters.curriculum,
      level: filters.level,
    })
    treeData.value = tree

    // 同时获取扁平列表用于搜索
    const list = await knowledgePointsApi.getList(filters)
    allPoints.value = list
  } catch (error) {
    console.error('加载知识点失败:', error)
    ElMessage.error('加载知识点失败')
  } finally {
    loading.value = false
  }
}

// 处理筛选变化
function handleFilterChange() {
  loadKnowledgePoints()
}

// 处理学科变化
function handleSubjectChange() {
  filters.curriculum = undefined
  filters.level = undefined
  filters.dimension = undefined
  loadFilterOptions()
  loadKnowledgePoints()
}

// 处理教材变化
function handleCurriculumChange() {
  // 教材变化时重置级别，并重新加载级别选项
  filters.level = undefined
  loadFilterOptions()
  handleFilterChange()
}

// 关键词搜索（防抖）
let searchTimer: ReturnType<typeof setTimeout> | null = null
function handleKeywordSearch() {
  if (searchTimer) {
    clearTimeout(searchTimer)
  }
  searchTimer = setTimeout(() => {
    loadKnowledgePoints()
  }, 300)
}

// 处理节点点击
function handleNodeClick(data: KnowledgePointTree) {
  if (props.multiple) {
    // 多选模式
    const index = selectedPoints.value.findIndex(p => p.id === data.id)
    if (index > -1) {
      // 已选中，取消选择
      selectedPoints.value.splice(index, 1)
    } else {
      // 未选中，添加选择
      selectedPoints.value.push({
        ...data,
        is_primary: selectedPoints.value.length === 0, // 第一个默认为主知识点
      } as KnowledgePoint & { is_primary: boolean })
    }
  } else {
    // 单选模式
    selectedPoints.value = [{
      ...data,
      is_primary: true,
    } as KnowledgePoint & { is_primary: boolean }]
  }
  emitChange()
}

// 移除已选
function removeSelected(point: KnowledgePoint) {
  const index = selectedPoints.value.findIndex(p => p.id === point.id)
  if (index > -1) {
    selectedPoints.value.splice(index, 1)
    emitChange()
  }
}

// 清空选择
function clearSelection() {
  selectedPoints.value = []
  emitChange()
}

// 发射变化事件
function emitChange() {
  const ids = selectedPoints.value.map(p => p.id)
  emit('update:modelValue', ids)
  emit('change', selectedPoints.value as KnowledgePoint[])
}

// 监听外部值变化
watch(() => props.modelValue, async (newVal) => {
  if (newVal && newVal.length > 0) {
    // 根据ID加载知识点详情
    const points: KnowledgePoint[] = []
    for (const id of newVal) {
      try {
        const point = await knowledgePointsApi.getById(id)
        points.push(point)
      } catch (error) {
        console.error(`加载知识点 ${id} 失败:`, error)
      }
    }
    selectedPoints.value = points.map((p, index) => ({
      ...p,
      is_primary: index === 0,
    })) as KnowledgePoint[]
  } else {
    selectedPoints.value = []
  }
}, { immediate: true })

// 监听学科变化
watch(() => props.subject, (newVal) => {
  filters.subject = newVal
  loadKnowledgePoints()
})

// 初始化
onMounted(() => {
  loadFilterOptions()
  loadKnowledgePoints()
})

// 暴露方法
defineExpose({
  refresh: loadKnowledgePoints,
  getSelectedPoints: () => selectedPoints.value,
})
</script>

<style scoped>
.knowledge-point-selector {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.filter-section {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.filter-item {
  width: 120px;
}

.keyword-input {
  width: 180px;
}

.knowledge-list {
  flex: 1;
  overflow-y: auto;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 4px;
  padding: 8px;
  min-height: 200px;
  max-height: 400px;
}

.tree-node {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
}

.node-label {
  font-size: 14px;
}

.node-code {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  font-family: monospace;
}

.node-tag {
  font-size: 11px;
  padding: 1px 4px;
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  border-radius: 2px;
}

.selected-section {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--el-border-color-lighter);
}

.selected-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
  font-size: 13px;
  color: var(--el-text-color-regular);
}

.selected-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.primary-badge {
  margin-left: 4px;
  font-size: 10px;
  padding: 1px 3px;
  background: var(--el-color-primary);
  color: #fff;
  border-radius: 2px;
}
</style>
