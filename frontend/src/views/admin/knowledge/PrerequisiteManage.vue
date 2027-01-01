<template>
  <div class="prerequisite-manage-page">
    <PageHeader
      title="前置关系管理"
      description="AI 辅助生成知识点前置关系，教师校对后批量入库"
    />

    <!-- 筛选区 -->
    <PanelCard>
      <el-form :inline="true" :model="filterForm" class="filter-form">
        <el-form-item label="学科">
          <el-select v-model="filterForm.subject" placeholder="选择学科" @change="onSubjectChange">
            <el-option label="数学" value="MA" />
            <el-option label="英语" value="EN" />
            <el-option label="语文" value="ZH" />
          </el-select>
        </el-form-item>
        <el-form-item label="档位" v-if="levelOptions.length > 0">
          <el-select v-model="filterForm.level" placeholder="选择档位" clearable>
            <el-option
              v-for="lv in levelOptions"
              :key="lv.level"
              :label="`${lv.level} (${lv.count}个)`"
              :value="lv.level"
            />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="fetchAISuggestions" :loading="aiLoading">
            <el-icon><MagicStick /></el-icon>
            AI 生成建议
          </el-button>
        </el-form-item>
      </el-form>
    </PanelCard>

    <!-- AI 建议结果 -->
    <PanelCard
      v-if="suggestions.length > 0 || aiLoading"
      title="AI 前置关系建议"
      flush
    >
      <template #extra>
        <el-tag type="success">已匹配 {{ matchedCount }}</el-tag>
        <el-tag type="warning">待匹配 {{ unmatchedCount }}</el-tag>
        <el-button
          type="primary"
          @click="bulkConfirm"
          :loading="confirmLoading"
          :disabled="selectedSuggestions.length === 0"
        >
          确认选中 ({{ selectedSuggestions.length }})
        </el-button>
        <el-button @click="selectAll">全选已匹配</el-button>
      </template>

      <el-table
        :data="suggestions"
        v-loading="aiLoading"
        @selection-change="onSelectionChange"
        stripe
      >
        <el-table-column type="selection" width="50" />
        <el-table-column label="知识点" prop="kp_name" min-width="180">
          <template #default="{ row }">
            <span :class="{ 'unmatched-text': !row.matched }">
              {{ row.kp_name }}
            </span>
            <el-tag v-if="!row.matched" size="small" type="warning">未匹配</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="前置知识" prop="prerequisite_name" min-width="180">
          <template #default="{ row }">
            <span :class="{ 'unmatched-text': !row.matched }">
              {{ row.prerequisite_name }}
            </span>
            <el-tag v-if="!row.matched" size="small" type="warning">未匹配</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="120">
          <template #default="{ row }">
            <el-tag v-if="row.matched" type="success" size="small">已匹配</el-tag>
            <el-tag v-else type="info" size="small">需手动关联</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120">
          <template #default="{ row }">
            <el-button
              v-if="row.matched"
              type="primary"
              size="small"
              link
              @click="confirmSingle(row)"
            >
              确认
            </el-button>
            <span v-else class="hint-text">AI 未找到对应 ID</span>
          </template>
        </el-table-column>
      </el-table>
    </PanelCard>

    <!-- 空状态 -->
    <PanelCard v-else-if="!aiLoading && hasSearched">
      <el-empty description="该范围内未生成前置关系建议，请尝试其他学科/档位" />
    </PanelCard>

    <!-- 使用说明 -->
    <PanelCard title="使用说明">
      <div class="help-content">
        <p>1. 选择学科和档位后，点击「AI 生成建议」，AI 会根据知识点名称语义分析前置关系</p>
        <p>2. <el-tag type="success" size="small">已匹配</el-tag> 表示 AI 在数据库中找到了对应的知识点 ID，可直接确认入库</p>
        <p>3. <el-tag type="warning" size="small">未匹配</el-tag> 表示 AI 建议的关系中，某个知识点在数据库中找不到对应记录，需先补充知识点数据</p>
        <p>4. 确认后的前置关系会写入 <code>knowledge_point_prerequisites</code> 表，供知识图谱和推荐算法使用</p>
      </div>
    </PanelCard>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { MagicStick } from '@element-plus/icons-vue'
import {
  aiSuggestPrerequisites,
  bulkConfirmPrerequisites,
  getGraphStructure,
  type PrerequisiteSuggestion,
  type LevelInfo,
} from '@/api/knowledgeGraph'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'

const filterForm = ref({
  subject: 'MA',
  level: '',
})

const levelOptions = ref<LevelInfo[]>([])
const suggestions = ref<PrerequisiteSuggestion[]>([])
const selectedSuggestions = ref<PrerequisiteSuggestion[]>([])
const aiLoading = ref(false)
const confirmLoading = ref(false)
const hasSearched = ref(false)

const matchedCount = computed(() => suggestions.value.filter(s => s.matched).length)
const unmatchedCount = computed(() => suggestions.value.filter(s => !s.matched).length)

const onSubjectChange = async () => {
  filterForm.value.level = ''
  levelOptions.value = []
  // 获取该学科的档位列表
  try {
    const result = await getGraphStructure(filterForm.value.subject)
    if (result.needs_level_selection && result.levels) {
      levelOptions.value = result.levels
    }
  } catch {
    // ignore
  }
}

const fetchAISuggestions = async () => {
  if (!filterForm.value.subject) {
    ElMessage.warning('请先选择学科')
    return
  }

  aiLoading.value = true
  hasSearched.value = true
  suggestions.value = []
  selectedSuggestions.value = []

  try {
    const result = await aiSuggestPrerequisites(
      filterForm.value.subject,
      filterForm.value.level || undefined
    )
    suggestions.value = result.suggestions

    if (result.suggestions.length === 0) {
      ElMessage.info('AI 未生成任何建议，可能该范围内知识点较少')
    } else {
      ElMessage.success(`AI 生成了 ${result.total} 条建议，其中 ${result.matched} 条已匹配`)
    }
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || 'AI 生成建议失败')
  } finally {
    aiLoading.value = false
  }
}

const onSelectionChange = (selection: PrerequisiteSuggestion[]) => {
  selectedSuggestions.value = selection
}

const selectAll = () => {
  // 全选已匹配的（通过 table ref 无法直接操作，提示用户手动选）
  ElMessage.info('请在表格中勾选需要确认的行')
}

const confirmSingle = async (row: PrerequisiteSuggestion) => {
  if (!row.kp_id || !row.prerequisite_id) {
    ElMessage.warning('该条建议未匹配，无法确认')
    return
  }

  confirmLoading.value = true
  try {
    const result = await bulkConfirmPrerequisites([
      { kp_id: row.kp_id, prerequisite_kp_id: row.prerequisite_id },
    ])
    if (result.created > 0) {
      ElMessage.success('已确认入库')
      // 从列表中移除
      const idx = suggestions.value.indexOf(row)
      if (idx !== -1) suggestions.value.splice(idx, 1)
    } else {
      ElMessage.warning(result.errors?.[0] || '已存在该关系，跳过')
    }
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '确认失败')
  } finally {
    confirmLoading.value = false
  }
}

const bulkConfirm = async () => {
  const matchedPairs = selectedSuggestions.value
    .filter(s => s.matched && s.kp_id && s.prerequisite_id)
    .map(s => ({ kp_id: s.kp_id!, prerequisite_kp_id: s.prerequisite_id! }))

  if (matchedPairs.length === 0) {
    ElMessage.warning('选中的建议中没有可确认的已匹配项')
    return
  }

  try {
    await ElMessageBox.confirm(
      `确认将 ${matchedPairs.length} 条前置关系写入数据库？`,
      '批量确认',
      { type: 'info' }
    )
  } catch {
    return // cancelled
  }

  confirmLoading.value = true
  try {
    const result = await bulkConfirmPrerequisites(matchedPairs)
    ElMessage.success(
      `成功 ${result.created} 条，跳过 ${result.skipped} 条` +
      (result.errors?.length ? `，错误 ${result.errors.length} 条` : '')
    )
    // 移除已确认的
    suggestions.value = suggestions.value.filter(
      s => !(s.matched && s.kp_id && s.prerequisite_id &&
        matchedPairs.some(p => p.kp_id === s.kp_id && p.prerequisite_kp_id === s.prerequisite_id))
    )
    selectedSuggestions.value = []
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '批量确认失败')
  } finally {
    confirmLoading.value = false
  }
}

onMounted(() => {
  onSubjectChange()
})
</script>

<style scoped>
.prerequisite-manage-page {
  max-width: 1280px;
  margin: 0 auto;
}

.filter-form {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.filter-form :deep(.el-form-item) {
  margin-bottom: 0;
}

.unmatched-text {
  color: #909399;
  font-style: italic;
}

.hint-text {
  font-size: 12px;
  color: #c0c4cc;
}

.help-content p {
  margin: 8px 0;
  font-size: 14px;
  line-height: 1.6;
  color: #606266;
}

.help-content code {
  background: #f5f7fa;
  padding: 2px 6px;
  border-radius: 3px;
  font-size: 13px;
}
</style>
