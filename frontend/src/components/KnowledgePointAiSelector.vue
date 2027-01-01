<template>
  <div class="knowledge-point-selector">
    <!-- 模式切换 -->
    <div class="mode-switch">
      <el-radio-group v-model="mode" size="small">
        <el-radio-button value="manual">📝 手动选择</el-radio-button>
        <el-radio-button value="ai">🤖 AI智能关联</el-radio-button>
      </el-radio-group>
    </div>

    <!-- 手动选择模式 -->
    <div v-if="mode === 'manual'" class="manual-mode">
      <!-- 筛选区域 -->
      <div class="filter-bar">
        <el-select
          v-model="selectedTextbookId"
          placeholder="选择教材"
          clearable
          style="width: 200px"
          @change="loadKnowledgePoints"
        >
          <el-option
            v-for="tb in textbooks"
            :key="tb.id"
            :label="tb.name"
            :value="tb.id"
          />
        </el-select>
        <el-input
          v-model="searchKeyword"
          placeholder="搜索知识点名称/编码"
          clearable
          style="width: 180px; margin-left: 10px"
          @keyup.enter="loadKnowledgePoints"
        >
          <template #append>
            <el-button :icon="Search" @click="loadKnowledgePoints" />
          </template>
        </el-input>
      </div>

      <!-- 知识点列表 -->
      <div class="knowledge-list" v-loading="loading">
        <template v-if="knowledgePointTree.length > 0">
          <el-collapse v-model="activeChapters">
            <el-collapse-item
              v-for="chapter in knowledgePointTree"
              :key="chapter.chapter_id"
              :name="chapter.chapter_id"
            >
              <template #title>
                <span class="chapter-header">
                  <span class="chapter-code">{{ chapter.chapter_code }}</span>
                  {{ chapter.chapter_title }}
                  <el-tag size="small" type="info" style="margin-left: 8px">
                    {{ chapter.knowledge_points.length }} 知识点
                  </el-tag>
                </span>
              </template>
              <div class="knowledge-items">
                <div
                  v-for="kp in chapter.knowledge_points"
                  :key="kp.id"
                  class="knowledge-item"
                  :class="{ selected: isSelected(kp.id) }"
                  @click="toggleSelect(kp)"
                >
                  <el-icon v-if="isSelected(kp.id)" color="#409EFC"><Select /></el-icon>
                  <el-icon v-else><CircleCheck /></el-icon>
                  <span class="kp-name">{{ kp.name }}</span>
                  <el-tag v-if="kp.is_core" size="small" type="warning">核心</el-tag>
                  <span v-if="kp.code" class="kp-code">{{ kp.code }}</span>
                </div>
              </div>
            </el-collapse-item>
          </el-collapse>
        </template>
        <template v-else-if="knowledgePointList.length > 0">
          <div class="knowledge-items flat">
            <div
              v-for="kp in knowledgePointList"
              :key="kp.id"
              class="knowledge-item"
              :class="{ selected: isSelected(kp.id) }"
              @click="toggleSelect(kp)"
            >
              <el-icon v-if="isSelected(kp.id)" color="#409EFC"><Select /></el-icon>
              <el-icon v-else><CircleCheck /></el-icon>
              <span class="kp-name">{{ kp.name }}</span>
              <span v-if="kp.code" class="kp-code">{{ kp.code }}</span>
            </div>
          </div>
        </template>
        <el-empty v-else description="暂无知识点数据" />
      </div>
    </div>

    <!-- AI智能关联模式 -->
    <div v-else class="ai-mode">
      <div class="ai-input">
        <el-input
          v-model="aiQuestionContent"
          type="textarea"
          :rows="6"
          placeholder="请输入题目内容，AI将自动分析并推荐相关知识点..."
        />
        <div class="ai-options">
          <el-select v-model="aiSubject" placeholder="学科" style="width: 100px">
            <el-option label="数学" value="MA" />
            <el-option label="英语" value="EN" />
            <el-option label="语文" value="ZH" />
          </el-select>
          <el-select v-model="aiQuestionType" placeholder="题型" style="width: 120px; margin-left: 10px">
            <el-option label="选择题" value="choice" />
            <el-option label="填空题" value="fill_blank" />
            <el-option label="简答题" value="short_answer" />
            <el-option label="应用题" value="essay" />
          </el-select>
        </div>
        <el-button type="primary" :loading="aiLoading" @click="runAIMatch" style="margin-top: 12px">
          🤖 AI分析
        </el-button>
      </div>

      <!-- AI匹配结果 -->
      <div v-if="aiMatchResults.length > 0" class="ai-results">
        <h4>🎯 AI推荐知识点</h4>
        <div
          v-for="item in aiMatchResults"
          :key="item.knowledge_point_id"
          class="ai-result-item"
          :class="{ selected: isSelected(item.knowledge_point_id) }"
        >
          <div class="result-header">
            <el-checkbox
              :model-value="isSelected(item.knowledge_point_id)"
              @change="toggleAISelect(item)"
            />
            <span class="kp-name">{{ item.name }}</span>
            <el-tag v-if="item.is_primary" size="small" type="success">主知识点</el-tag>
            <el-rate v-model="item.weight" :max="10" size="small" style="margin-left: auto" />
          </div>
          <div class="result-meta">
            <span class="confidence">置信度: {{ item.confidence }}%</span>
            <span class="reason">{{ item.reason }}</span>
          </div>
        </div>
        <el-button type="success" @click="confirmAISelection" style="margin-top: 12px">
          确认选择
        </el-button>
      </div>
    </div>

    <!-- 已选择的知识点 -->
    <div v-if="selectedKnowledgePoints.length > 0" class="selected-section">
      <h4>✅ 已选择 ({{ selectedKnowledgePoints.length }})</h4>
      <div class="selected-items">
        <el-tag
          v-for="kp in selectedKnowledgePoints"
          :key="kp.id"
          closable
          :type="kp.is_primary ? 'success' : 'info'"
          @close="removeSelected(kp.id)"
        >
          {{ kp.name }}
          <span v-if="kp.is_primary" style="margin-left: 4px">⭐</span>
        </el-tag>
      </div>
      <div class="selected-actions">
        <el-button size="small" @click="clearSelection">清空</el-button>
        <el-button type="primary" size="small" @click="emitSelection">确认</el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Search, Select, CircleCheck } from '@element-plus/icons-vue'
import {
  textbooksApi,
  knowledgePointSelectorApi,
  type Textbook,
  type KnowledgePointTreeItem,
  type ChapterKnowledgePoint,
  type AIKnowledgeMatchItem,
} from '@/api/textbooks'

// Props
const props = defineProps<{
  modelValue?: string[] // 已选知识点ID列表
  subject?: string // 默认学科
}>()

// Emits
const emit = defineEmits<{
  (e: 'update:modelValue', value: string[]): void
  (e: 'confirm', value: { id: string; is_primary: boolean; weight: number }[]): void
}>()

// 模式
const mode = ref<'manual' | 'ai'>('manual')

// 教材列表
const textbooks = ref<Textbook[]>([])

// 手动选择
const selectedTextbookId = ref('')
const searchKeyword = ref('')
const loading = ref(false)
const knowledgePointTree = ref<KnowledgePointTreeItem[]>([])
const knowledgePointList = ref<ChapterKnowledgePoint[]>([])
const activeChapters = ref<string[]>([])

// AI模式
const aiQuestionContent = ref('')
const aiSubject = ref(props.subject || '')
const aiQuestionType = ref('')
const aiLoading = ref(false)
const aiMatchResults = ref<AIKnowledgeMatchItem[]>([])

// 已选择
interface SelectedItem {
  id: string
  code?: string
  name: string
  is_primary: boolean
  weight: number
}
const selectedKnowledgePoints = ref<SelectedItem[]>([])

// 初始化已选值
watch(
  () => props.modelValue,
  (val) => {
    if (val && val.length > 0) {
      // 根据ID加载知识点信息
      loadSelectedInfo(val)
    }
  },
  { immediate: true }
)

const loadSelectedInfo = async (ids: string[]) => {
  // 简单处理：如果已选数据存在，跳过
  if (selectedKnowledgePoints.value.length === ids.length) return
}

// 加载教材列表
const loadTextbooks = async () => {
  try {
    const response = await textbooksApi.getList({ limit: 100 })
    textbooks.value = response.items
  } catch (error: any) {
    console.error('加载教材列表失败', error)
  }
}

// 加载知识点
const loadKnowledgePoints = async () => {
  loading.value = true
  try {
    const response = await knowledgePointSelectorApi.select({
      textbook_id: selectedTextbookId.value || undefined,
      search: searchKeyword.value || undefined,
      subject: props.subject,
      limit: 200,
    })

    if (response.mode === 'tree') {
      knowledgePointTree.value = response.data as KnowledgePointTreeItem[]
      knowledgePointList.value = []
      // 默认展开第一个章节
      if (knowledgePointTree.value.length > 0) {
        activeChapters.value = [knowledgePointTree.value[0].chapter_id]
      }
    } else {
      knowledgePointList.value = response.data as ChapterKnowledgePoint[]
      knowledgePointTree.value = []
    }
  } catch (error: any) {
    ElMessage.error(error.message || '加载知识点失败')
  } finally {
    loading.value = false
  }
}

// 判断是否选中
const isSelected = (id: string) => {
  return selectedKnowledgePoints.value.some(kp => kp.id === id)
}

// 切换选择
const toggleSelect = (kp: ChapterKnowledgePoint) => {
  const index = selectedKnowledgePoints.value.findIndex(item => item.id === kp.id)
  if (index > -1) {
    selectedKnowledgePoints.value.splice(index, 1)
  } else {
    // 第一个默认设为主知识点
    const isPrimary = selectedKnowledgePoints.value.length === 0
    selectedKnowledgePoints.value.push({
      id: kp.id,
      code: kp.code,
      name: kp.name,
      is_primary: isPrimary,
      weight: isPrimary ? 8 : 5,
    })
  }
}

// 移除已选
const removeSelected = (id: string) => {
  const index = selectedKnowledgePoints.value.findIndex(kp => kp.id === id)
  if (index > -1) {
    selectedKnowledgePoints.value.splice(index, 1)
  }
}

// 清空选择
const clearSelection = () => {
  selectedKnowledgePoints.value = []
}

// 发送选择结果
const emitSelection = () => {
  const value = selectedKnowledgePoints.value.map(kp => kp.id)
  emit('update:modelValue', value)
  emit('confirm', selectedKnowledgePoints.value.map(kp => ({
    id: kp.id,
    is_primary: kp.is_primary,
    weight: kp.weight,
  })))
}

// AI智能匹配
const runAIMatch = async () => {
  if (!aiQuestionContent.value.trim()) {
    ElMessage.warning('请输入题目内容')
    return
  }

  aiLoading.value = true
  try {
    const response = await knowledgePointSelectorApi.aiMatch({
      question_content: aiQuestionContent.value,
      question_type: aiQuestionType.value || undefined,
      subject: aiSubject.value || undefined,
    })

    if (response.success) {
      aiMatchResults.value = response.matched
      ElMessage.success(response.message)
    } else {
      ElMessage.warning(response.message)
    }
  } catch (error: any) {
    ElMessage.error(error.message || 'AI分析失败')
  } finally {
    aiLoading.value = false
  }
}

// AI结果选择
const toggleAISelect = (item: AIKnowledgeMatchItem) => {
  const index = selectedKnowledgePoints.value.findIndex(kp => kp.id === item.knowledge_point_id)
  if (index > -1) {
    selectedKnowledgePoints.value.splice(index, 1)
  } else {
    selectedKnowledgePoints.value.push({
      id: item.knowledge_point_id,
      code: item.code,
      name: item.name,
      is_primary: item.is_primary,
      weight: item.weight,
    })
  }
}

// 确认AI选择
const confirmAISelection = () => {
  // 将AI结果直接添加到已选列表
  aiMatchResults.value.forEach(item => {
    if (!isSelected(item.knowledge_point_id)) {
      selectedKnowledgePoints.value.push({
        id: item.knowledge_point_id,
        code: item.code,
        name: item.name,
        is_primary: item.is_primary,
        weight: item.weight,
      })
    }
  })
  emitSelection()
}

onMounted(() => {
  loadTextbooks()
  loadKnowledgePoints()
})
</script>

<style scoped>
.knowledge-point-selector {
  border: 1px solid #e4e7ed;
  border-radius: 4px;
  padding: 16px;
  background: #fafafa;
}

.mode-switch {
  margin-bottom: 16px;
}

.filter-bar {
  display: flex;
  align-items: center;
  margin-bottom: 12px;
}

.knowledge-list {
  max-height: 400px;
  overflow-y: auto;
}

.chapter-header {
  display: flex;
  align-items: center;
}

.chapter-code {
  color: #909399;
  font-size: 12px;
  margin-right: 8px;
}

.knowledge-items {
  padding: 8px 0;
}

.knowledge-items.flat {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.knowledge-item {
  display: flex;
  align-items: center;
  padding: 8px 12px;
  margin: 4px 0;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.2s;
}

.knowledge-item:hover {
  background: #ecf5ff;
}

.knowledge-item.selected {
  background: #ecf5ff;
  border: 1px solid var(--color-primary);
}

.kp-name {
  margin-left: 8px;
  font-weight: 500;
}

.kp-code {
  margin-left: 8px;
  color: #909399;
  font-size: 12px;
}

/* AI模式 */
.ai-input {
  margin-bottom: 16px;
}

.ai-options {
  margin-top: 12px;
  display: flex;
  align-items: center;
}

.ai-results {
  margin-top: 16px;
  padding: 16px;
  background: #fff;
  border-radius: 4px;
}

.ai-result-item {
  padding: 12px;
  margin: 8px 0;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
  transition: all 0.2s;
}

.ai-result-item.selected {
  background: #f0f9eb;
  border-color: #67c23a;
}

.result-header {
  display: flex;
  align-items: center;
}

.result-meta {
  margin-top: 8px;
  font-size: 12px;
  color: #909399;
}

.confidence {
  color: var(--color-primary);
  margin-right: 16px;
}

/* 已选择区域 */
.selected-section {
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid #e4e7ed;
}

.selected-items {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 8px 0;
}

.selected-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
</style>
