<template>
  <div class="question-type-config">
    <div class="type-row" v-for="(item, index) in typeList" :key="index">
      <el-checkbox v-model="item.enabled" class="type-check" @change="emitChange">
        {{ item.name }}
      </el-checkbox>
      
      <div class="type-controls" v-if="item.enabled">
        <el-input-number
          v-model="item.count"
          :min="1"
          :max="50"
          size="small"
          controls-position="right"
          class="count-input"
          @change="emitChange"
        />
        <span class="control-label">道</span>
        
        <el-select v-model="item.difficulty" size="small" class="difficulty-select" @change="emitChange">
          <el-option
            v-for="opt in difficultyOptions"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </el-select>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, onMounted } from 'vue'
import type { QuestionTypeConfig } from '@/api/questionGenerate'
import { questionGenerateApi } from '@/api/questionGenerate'

interface TypeItem {
  type: string
  name: string
  count: number
  difficulty: number
  enabled: boolean
}

interface Props {
  modelValue?: QuestionTypeConfig[]
}

const props = withDefaults(defineProps<Props>(), {
  modelValue: () => [],
})

const emit = defineEmits<{
  (e: 'update:modelValue', value: QuestionTypeConfig[]): void
}>()

const typeList = ref<TypeItem[]>([])
const difficultyOptions = ref<{ value: number; label: string }[]>([])

// 加载默认配置
async function loadDefaults() {
  try {
    const defaults = await questionGenerateApi.getDefaults()
    difficultyOptions.value = defaults.difficulty_options
    
    typeList.value = defaults.question_types.map(qt => ({
      type: qt.type,
      name: qt.name,
      count: qt.default_count,
      difficulty: qt.default_difficulty,
      enabled: qt.type === 'choice' || qt.type === 'fill_blank', // 默认启用选择和填空
    }))
    
    emitChange()
  } catch (error) {
    console.error('加载默认配置失败:', error)
    // 使用硬编码的默认值
    typeList.value = [
      { type: 'choice', name: '选择题', count: 5, difficulty: 2, enabled: true },
      { type: 'fill_blank', name: '填空题', count: 3, difficulty: 3, enabled: true },
      { type: 'judgment', name: '判断题', count: 3, difficulty: 1, enabled: false },
      { type: 'short_answer', name: '简答题', count: 2, difficulty: 3, enabled: false },
    ]
    difficultyOptions.value = [
      { value: 1, label: '基础（识记）' },
      { value: 2, label: '简单（理解）' },
      { value: 3, label: '中等（应用）' },
      { value: 4, label: '较难（分析）' },
      { value: 5, label: '困难（综合）' },
    ]
    emitChange()
  }
}

function emitChange() {
  const enabledTypes = typeList.value
    .filter(item => item.enabled)
    .map(item => ({
      type: item.type,
      count: item.count,
      difficulty: item.difficulty,
    }))
  emit('update:modelValue', enabledTypes)
}

// 监听外部值变化
watch(() => props.modelValue, (newVal) => {
  if (newVal && newVal.length > 0) {
    // 同步外部值到内部状态
    const enabledTypes = new Set(newVal.map(v => v.type))
    for (const item of typeList.value) {
      if (enabledTypes.has(item.type)) {
        const external = newVal.find(v => v.type === item.type)
        if (external) {
          item.enabled = true
          item.count = external.count
          item.difficulty = external.difficulty
        }
      } else {
        item.enabled = false
      }
    }
  }
}, { deep: true })

onMounted(() => {
  loadDefaults()
})
</script>

<style scoped>
.question-type-config {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.type-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 12px;
  border-radius: 8px;
  background: var(--el-fill-color-lighter);
  transition: all 0.2s;
}

.type-row:hover {
  background: var(--el-fill-color);
}

.type-check {
  width: 100px;
  flex-shrink: 0;
}

.type-controls {
  display: flex;
  align-items: center;
  gap: 8px;
}

.count-input {
  width: 100px;
}

.control-label {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.difficulty-select {
  width: 150px;
}
</style>
