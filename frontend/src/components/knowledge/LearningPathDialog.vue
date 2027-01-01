<template>
  <el-dialog
    v-model="visible"
    title="学习路径"
    width="700px"
    destroy-on-close
    @close="handleClose"
  >
    <div v-loading="loading" class="learning-path-content">
      <!-- 当前知识点 -->
      <div class="current-kp">
        <el-tag type="success" size="large">
          📚 {{ currentKp?.name }}
        </el-tag>
        <span class="kp-code" v-if="currentKp?.code">{{ currentKp.code }}</span>
      </div>

      <!-- 学习路径 -->
      <div v-if="learningPath.length > 0" class="path-container">
        <h4>前置知识点路径 (共 {{ learningPath.length }} 个)</h4>
        <div class="path-flow">
          <template v-for="(kp, index) in learningPath" :key="kp.id">
            <div class="path-node">
              <div class="node-order">{{ index + 1 }}</div>
              <div class="node-content">
                <div class="node-name">{{ kp.name }}</div>
                <div class="node-meta">
                  <el-tag v-if="kp.code" size="small" type="info">{{ kp.code }}</el-tag>
                  <el-tag v-if="kp.level" size="small">{{ kp.level }}</el-tag>
                </div>
              </div>
            </div>
            <div v-if="index < learningPath.length - 1" class="path-arrow">
              <el-icon><ArrowDown /></el-icon>
            </div>
          </template>
          <div class="path-arrow">
            <el-icon><ArrowDown /></el-icon>
          </div>
          <div class="path-node current">
            <div class="node-order target">🎯</div>
            <div class="node-content">
              <div class="node-name">{{ currentKp?.name }}</div>
              <div class="node-meta">
                <el-tag v-if="currentKp?.code" size="small" type="info">{{ currentKp.code }}</el-tag>
              </div>
            </div>
          </div>
        </div>
      </div>

      <el-empty v-else description="该知识点暂无前置知识点" />

      <!-- 前置关系管理 -->
      <el-divider />
      <div class="prerequisite-management">
        <h4>管理前置关系</h4>
        
        <!-- 已有的前置知识点 -->
        <div v-if="prerequisites.length > 0" class="existing-prereqs">
          <el-tag
            v-for="prereq in prerequisites"
            :key="prereq.id"
            closable
            type="primary"
            @close="removePrerequisite(prereq.id)"
            style="margin: 4px"
          >
            {{ prereq.name }}
            <span v-if="prereq.code" style="margin-left: 4px; font-size: 10px; color: #909399">
              ({{ prereq.code }})
            </span>
          </el-tag>
        </div>
        <p v-else class="no-prereqs">暂无前置知识点</p>

        <!-- 添加前置知识点 -->
        <div class="add-prereq">
          <el-select
            v-model="selectedPrereqId"
            placeholder="选择前置知识点"
            filterable
            style="width: 300px"
          >
            <el-option
              v-for="kp in availableKnowledgePoints"
              :key="kp.id"
              :label="kp.name"
              :value="kp.id"
            >
              <span>{{ kp.name }}</span>
              <span style="margin-left: 8px; color: #909399; font-size: 12px">{{ kp.code }}</span>
            </el-option>
          </el-select>
          <el-button type="primary" @click="addPrerequisite" :disabled="!selectedPrereqId" style="margin-left: 10px">
            添加前置
          </el-button>
        </div>
      </div>

      <!-- 后继知识点 -->
      <el-divider />
      <div class="dependents-section" v-if="dependents.length > 0">
        <h4>后继知识点</h4>
        <p class="hint">以下知识点以当前知识点为前置：</p>
        <div class="dependents-list">
          <el-tag v-for="dep in dependents" :key="dep.id" style="margin: 4px">
            {{ dep.name }}
          </el-tag>
        </div>
      </div>
    </div>

    <template #footer>
      <el-button @click="visible = false">关闭</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { ArrowDown } from '@element-plus/icons-vue'
import { knowledgePointSelectorApi } from '@/api/textbooks'
import { knowledgePointsApi, type KnowledgePoint } from '@/api/questions'

const props = defineProps<{
  modelValue: boolean
  knowledgePointId: string | null
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
}>()

const visible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

const loading = ref(false)
const currentKp = ref<{ id: string; code: string; name: string; subject: string; dimension: string; level: string } | null>(null)
const learningPath = ref<any[]>([])
const prerequisites = ref<Array<{ id: string; knowledge_point_id: string; code: string; name: string }>>([])
const dependents = ref<Array<{ id: string; knowledge_point_id: string; code: string; name: string }>>([])
const selectedPrereqId = ref('')
const allKnowledgePoints = ref<KnowledgePoint[]>([])

// 可选择的前置知识点（排除自己）
const availableKnowledgePoints = computed(() => {
  const currentId = props.knowledgePointId
  const existingIds = new Set(prerequisites.value.map(p => p.knowledge_point_id))
  return allKnowledgePoints.value.filter(kp => kp.id !== currentId && !existingIds.has(kp.id))
})

const loadData = async () => {
  if (!props.knowledgePointId) return
  
  loading.value = true
  try {
    // 加载学习路径
    const pathData = await knowledgePointSelectorApi.getLearningPath(props.knowledgePointId)
    currentKp.value = pathData.current
    learningPath.value = pathData.learning_path

    // 加载前置关系
    const prereqData = await knowledgePointSelectorApi.getPrerequisites(props.knowledgePointId)
    prerequisites.value = prereqData.prerequisites
    dependents.value = prereqData.dependents

    // 加载所有知识点（用于选择前置）
    const kpData = await knowledgePointsApi.getList({})
    allKnowledgePoints.value = kpData
  } catch (error) {
    console.error('加载学习路径失败:', error)
    ElMessage.error('加载失败')
  } finally {
    loading.value = false
  }
}

const addPrerequisite = async () => {
  if (!props.knowledgePointId || !selectedPrereqId.value) return
  
  try {
    await knowledgePointSelectorApi.addPrerequisite(props.knowledgePointId, selectedPrereqId.value)
    ElMessage.success('添加成功')
    selectedPrereqId.value = ''
    await loadData()
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '添加失败')
  }
}

const removePrerequisite = async (prereqId: string) => {
  try {
    await knowledgePointSelectorApi.deletePrerequisite(prereqId)
    ElMessage.success('删除成功')
    await loadData()
  } catch (error) {
    ElMessage.error('删除失败')
  }
}

const handleClose = () => {
  visible.value = false
}

watch(() => props.modelValue, (val) => {
  if (val && props.knowledgePointId) {
    loadData()
  }
})
</script>

<style scoped>
.learning-path-content {
  min-height: 300px;
}

.current-kp {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 20px;
}

.kp-code {
  color: #909399;
  font-size: 12px;
  font-family: monospace;
}

.path-container {
  margin: 20px 0;
}

.path-container h4 {
  margin-bottom: 16px;
  color: #303133;
}

.path-flow {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 16px;
  background: #fafafa;
  border-radius: 8px;
}

.path-node {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  background: #fff;
  border-radius: 8px;
  border: 1px solid #e4e7ed;
  min-width: 250px;
}

.path-node.current {
  background: #f0f9eb;
  border-color: #67c23a;
}

.node-order {
  width: 28px;
  height: 28px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--color-primary);
  color: #fff;
  border-radius: 50%;
  font-size: 14px;
  font-weight: bold;
}

.node-order.target {
  background: transparent;
  font-size: 24px;
}

.node-content {
  flex: 1;
}

.node-name {
  font-weight: 500;
  color: #303133;
}

.node-meta {
  margin-top: 4px;
  display: flex;
  gap: 4px;
}

.path-arrow {
  color: #909399;
  padding: 4px 0;
}

.prerequisite-management h4,
.dependents-section h4 {
  margin-bottom: 12px;
  color: #303133;
}

.existing-prereqs {
  margin-bottom: 16px;
}

.no-prereqs {
  color: #909399;
  font-size: 14px;
  margin-bottom: 16px;
}

.add-prereq {
  display: flex;
  align-items: center;
}

.dependents-section .hint {
  color: #909399;
  font-size: 12px;
  margin-bottom: 8px;
}

.dependents-list {
  display: flex;
  flex-wrap: wrap;
}
</style>
