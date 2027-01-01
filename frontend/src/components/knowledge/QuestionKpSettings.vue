<template>
  <div class="question-kp-settings">
    <div class="header">
      <span class="title">知识点关联设置</span>
      <el-button type="primary" size="small" @click="addKnowledgePoint">
        <el-icon><Plus /></el-icon>
        添加知识点
      </el-button>
    </div>

    <!-- 知识点列表 -->
    <div class="kp-list" v-if="kpList.length > 0">
      <div
        v-for="(item, index) in kpList"
        :key="item.knowledge_point_id"
        class="kp-item"
        :class="{ 'is-primary': item.is_primary }"
      >
        <div class="kp-main">
          <!-- 主知识点标记 -->
          <el-radio
            :model-value="item.is_primary"
            :true-label="true"
            :false-label="false"
            @change="setPrimary(index)"
            class="primary-radio"
          >
            主
          </el-radio>

          <!-- 知识点名称 -->
          <div class="kp-info">
            <span class="kp-name">{{ item.knowledge_point?.name || '未选择' }}</span>
            <span v-if="item.knowledge_point?.code" class="kp-code">{{ item.knowledge_point.code }}</span>
          </div>

          <!-- 权重设置 -->
          <div class="kp-weight">
            <span class="weight-label">权重:</span>
            <el-input-number
              v-model="item.weight"
              :min="1"
              :max="10"
              size="small"
              controls-position="right"
              style="width: 80px"
            />
          </div>

          <!-- 认知层次 -->
          <el-select
            v-model="item.cognitive_level"
            placeholder="认知层次"
            size="small"
            clearable
            style="width: 100px"
          >
            <el-option label="记忆" value="remember" />
            <el-option label="理解" value="understand" />
            <el-option label="应用" value="apply" />
            <el-option label="分析" value="analyze" />
            <el-option label="评价" value="evaluate" />
            <el-option label="创造" value="create" />
          </el-select>

          <!-- 删除按钮 -->
          <el-button
            type="danger"
            size="small"
            circle
            @click="removeKp(index)"
          >
            <el-icon><Delete /></el-icon>
          </el-button>
        </div>
      </div>
    </div>

    <!-- 空状态 -->
    <el-empty v-else description="暂无关联知识点" :image-size="60" />

    <!-- 知识点选择对话框 -->
    <el-dialog
      v-model="selectorVisible"
      title="选择知识点"
      width="600px"
      append-to-body
    >
      <KnowledgePointSelector
        ref="selectorRef"
        v-model="selectedKpIds"
        :subject="subject"
        :multiple="true"
        @change="handleKpSelect"
      />
      <template #footer>
        <el-button @click="selectorVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmSelect">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { Plus, Delete } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import KnowledgePointSelector from './KnowledgePointSelector.vue'
import {
  knowledgePointsApi,
  type KnowledgePoint,
  type QuestionKnowledgePointCreate,
} from '@/api/questions'

// Props
interface Props {
  modelValue?: QuestionKnowledgePointCreate[]
  subject?: string
}

const props = withDefaults(defineProps<Props>(), {
  modelValue: () => [],
  subject: 'EN',
})

// Emits
const emit = defineEmits<{
  (e: 'update:modelValue', value: QuestionKnowledgePointCreate[]): void
  (e: 'change', value: QuestionKnowledgePointCreate[]): void
}>()

// 状态
const selectorVisible = ref(false)
const selectorRef = ref()
const selectedKpIds = ref<string[]>([])

// 知识点列表（扩展后包含知识点详情）
interface KpItem extends QuestionKnowledgePointCreate {
  knowledge_point?: KnowledgePoint
}

const kpList = ref<KpItem[]>([])

// 初始化
watch(() => props.modelValue, async (newVal) => {
  if (newVal && newVal.length > 0) {
    // 加载知识点详情
    const items: KpItem[] = []
    for (const item of newVal) {
      let kp: KnowledgePoint | undefined
      try {
        kp = await knowledgePointsApi.getById(item.knowledge_point_id)
      } catch (error) {
        console.error('加载知识点失败:', error)
      }
      items.push({
        ...item,
        knowledge_point: kp,
      })
    }
    kpList.value = items
  } else {
    kpList.value = []
  }
}, { immediate: true, deep: true })

// 添加知识点
function addKnowledgePoint() {
  selectedKpIds.value = []
  selectorVisible.value = true
}

// 处理知识点选择
function handleKpSelect(_points: KnowledgePoint[]) {
  // 只记录选中的ID，实际添加在confirmSelect中处理
}

// 确认选择
function confirmSelect() {
  const selector = selectorRef.value
  if (!selector) return

  const selectedPoints = selector.getSelectedPoints() as KnowledgePoint[]
  
  // 过滤掉已存在的
  const existingIds = new Set(kpList.value.map(item => item.knowledge_point_id))
  const newPoints = selectedPoints.filter(p => !existingIds.has(p.id))

  // 添加新知识点
  for (const point of newPoints) {
    kpList.value.push({
      knowledge_point_id: point.id,
      is_primary: kpList.value.length === 0, // 第一个默认为主知识点
      weight: 5,
      cognitive_level: undefined,
      knowledge_point: point,
    })
  }

  selectorVisible.value = false
  emitChange()
}

// 设置主知识点
function setPrimary(index: number) {
  // 只能有一个主知识点
  kpList.value.forEach((item, i) => {
    item.is_primary = i === index
  })
  emitChange()
}

// 移除知识点
function removeKp(index: number) {
  kpList.value.splice(index, 1)
  
  // 如果移除的是主知识点，自动设置第一个为主
  if (kpList.value.length > 0 && !kpList.value.some(item => item.is_primary)) {
    kpList.value[0].is_primary = true
  }
  
  emitChange()
}

// 发射变化事件
function emitChange() {
  const value: QuestionKnowledgePointCreate[] = kpList.value.map(item => ({
    knowledge_point_id: item.knowledge_point_id,
    is_primary: item.is_primary,
    weight: item.weight,
    cognitive_level: item.cognitive_level,
  }))
  emit('update:modelValue', value)
  emit('change', value)
}

// 暴露方法
defineExpose({
  getKpList: () => kpList.value,
  validate: () => {
    if (kpList.value.length === 0) {
      ElMessage.warning('请至少选择一个知识点')
      return false
    }
    if (!kpList.value.some(item => item.is_primary)) {
      ElMessage.warning('请设置一个主知识点')
      return false
    }
    return true
  },
})
</script>

<style scoped>
.question-kp-settings {
  padding: 12px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 4px;
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.title {
  font-size: 14px;
  font-weight: 500;
  color: var(--el-text-color-primary);
}

.kp-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.kp-item {
  padding: 12px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 4px;
  background: var(--el-fill-color-blank);
  transition: all 0.2s;
}

.kp-item.is-primary {
  border-color: var(--el-color-primary-light-5);
  background: var(--el-color-primary-light-9);
}

.kp-main {
  display: flex;
  align-items: center;
  gap: 12px;
}

.primary-radio {
  flex-shrink: 0;
}

.kp-info {
  flex: 1;
  min-width: 0;
}

.kp-name {
  font-size: 14px;
  color: var(--el-text-color-primary);
}

.kp-code {
  margin-left: 8px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  font-family: monospace;
}

.kp-weight {
  display: flex;
  align-items: center;
  gap: 4px;
}

.weight-label {
  font-size: 12px;
  color: var(--el-text-color-regular);
}
</style>
