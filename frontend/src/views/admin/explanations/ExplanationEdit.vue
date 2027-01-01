<template>
  <div class="explanation-edit">
    <PageHeader :title="isNew ? '新建讲解' : '编辑讲解'" description="维护知识点讲解内容与关联题目">
      <template #actions>
        <el-button @click="handleSaveDraft" :loading="saving">
          保存草稿
        </el-button>
        <el-button type="primary" @click="handlePublish" :loading="saving">
          保存并发布
        </el-button>
      </template>
    </PageHeader>

    <div v-loading="loading" class="edit-container">
        <!-- 左侧：知识点信息 -->
        <div class="left-panel">
          <el-card shadow="never" class="info-card">
            <template #header>
              <span>知识点信息</span>
            </template>
            <el-descriptions :column="1" border size="small">
              <el-descriptions-item label="知识点名称">
                {{ knowledgePoint?.name || '-' }}
              </el-descriptions-item>
              <el-descriptions-item label="编码">
                {{ knowledgePoint?.code || '-' }}
              </el-descriptions-item>
              <el-descriptions-item label="学科">
                {{ getSubjectLabel(knowledgePoint?.subject) }}
              </el-descriptions-item>
              <el-descriptions-item label="维度">
                {{ getDimensionLabel(knowledgePoint?.dimension) }}
              </el-descriptions-item>
              <el-descriptions-item label="教材">
                {{ knowledgePoint?.curriculum || '-' }}
              </el-descriptions-item>
              <el-descriptions-item label="级别">
                {{ knowledgePoint?.level || '-' }}
              </el-descriptions-item>
            </el-descriptions>
          </el-card>

          <!-- 关联试题 -->
          <el-card shadow="never" class="related-questions-card">
            <template #header>
              <div class="section-header">
                <span>关联试题</span>
                <el-tag size="small">{{ relatedQuestions.length }} 道</el-tag>
              </div>
            </template>
            <div class="related-questions-list">
              <div
                v-for="q in relatedQuestions.slice(0, 5)"
                :key="q.id"
                class="question-item"
              >
                <span class="question-text">{{ q.content?.text?.slice(0, 50) }}...</span>
                <el-tag size="small" :type="getDifficultyType(q.difficulty)">
                  难度{{ q.difficulty }}
                </el-tag>
              </div>
              <el-button v-if="relatedQuestions.length > 5" text type="primary">
                查看更多 ({{ relatedQuestions.length - 5 }})
              </el-button>
            </div>
          </el-card>
        </div>

        <!-- 右侧：编辑区域 -->
        <div class="right-panel">
          <el-form
            ref="formRef"
            :model="formData"
            :rules="formRules"
            label-width="80px"
            class="edit-form"
          >
            <el-form-item label="标题" prop="title">
              <el-input
                v-model="formData.title"
                placeholder="讲解标题（默认使用知识点名称）"
                maxlength="100"
                show-word-limit
              />
            </el-form-item>

            <el-form-item label="概要" prop="summary">
              <el-input
                v-model="formData.summary"
                type="textarea"
                :rows="2"
                placeholder="简短概要，用于列表展示（100字以内）"
                maxlength="100"
                show-word-limit
              />
            </el-form-item>

            <el-form-item label="预计时长">
              <el-input-number
                v-model="formData.estimated_time"
                :min="1"
                :max="60"
                :step="1"
              />
              <span style="margin-left: 8px; color: #909399">分钟</span>
            </el-form-item>

            <!-- 主要内容 -->
            <el-divider content-position="left">主要内容</el-divider>

            <el-form-item label="内容">
              <el-input
                v-model="formData.content"
                type="textarea"
                :rows="6"
                placeholder="输入知识点的详细讲解内容..."
              />
            </el-form-item>

            <!-- 要点列表 -->
            <el-divider content-position="left">
              <span>要点总结</span>
              <el-button type="primary" text size="small" @click="addKeyPoint" style="margin-left: 8px">
                <el-icon><Plus /></el-icon>
                添加要点
              </el-button>
            </el-divider>

            <div class="key-points-section">
              <div
                v-for="(kp, index) in formData.key_points"
                :key="index"
                class="key-point-item"
              >
                <div class="key-point-header">
                  <span class="key-point-index">要点 {{ index + 1 }}</span>
                  <el-button type="danger" text size="small" @click="removeKeyPoint(index)">
                    <el-icon><Delete /></el-icon>
                  </el-button>
                </div>
                <el-input
                  v-model="kp.title"
                  placeholder="要点标题"
                  style="margin-bottom: 8px"
                />
                <el-input
                  v-model="kp.content"
                  type="textarea"
                  :rows="2"
                  placeholder="要点内容"
                />
              </div>
              <el-empty v-if="!formData.key_points?.length" description="暂无要点" :image-size="60" />
            </div>

            <!-- 例句/示例 -->
            <el-divider content-position="left">
              <span>例句/示例</span>
              <el-button type="primary" text size="small" @click="addExample" style="margin-left: 8px">
                <el-icon><Plus /></el-icon>
                添加例句
              </el-button>
            </el-divider>

            <div class="examples-section">
              <div
                v-for="(ex, index) in formData.examples"
                :key="index"
                class="example-item"
              >
                <div class="example-header">
                  <span class="example-index">例句 {{ index + 1 }}</span>
                  <el-button type="danger" text size="small" @click="removeExample(index)">
                    <el-icon><Delete /></el-icon>
                  </el-button>
                </div>
                <el-input
                  v-model="ex.text"
                  placeholder="例句文本"
                  style="margin-bottom: 8px"
                />
                <el-input
                  v-model="ex.note"
                  placeholder="注释说明（可选）"
                />
              </div>
              <el-empty v-if="!formData.examples?.length" description="暂无例句" :image-size="60" />
            </div>
          </el-form>
        </div>
      </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { Plus, Delete } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import {
  explanationsApi,
  type ExplanationUpdate,
} from '@/api/explanations'
import { knowledgePointsApi, type KnowledgePoint } from '@/api/questions'
import { questionsApi } from '@/api/questions'

const route = useRoute()
const router = useRouter()

// 状态
const loading = ref(false)
const saving = ref(false)
const isNew = computed(() => !route.params.id)
const explanationId = computed(() => route.params.id as string)

const formRef = ref<FormInstance>()
const knowledgePoint = ref<KnowledgePoint | null>(null)
const relatedQuestions = ref<any[]>([])

// 表单数据
const formData = reactive<ExplanationUpdate & { knowledge_point_id?: string }>({
  title: '',
  summary: '',
  content: '',
  examples: [],
  key_points: [],
  estimated_time: 5,
})

// 表单验证规则
const formRules: FormRules = {
  title: [{ max: 100, message: '标题不能超过100字', trigger: 'blur' }],
  summary: [{ max: 100, message: '概要不能超过100字', trigger: 'blur' }],
}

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

function getDimensionLabel(dimension?: string): string {
  if (!dimension) return '-'
  return dimensionLabels[dimension] || dimension
}

function getSubjectLabel(subject?: string): string {
  const labels: Record<string, string> = {
    EN: '英语',
    ZH: '语文',
    MA: '数学',
  }
  return labels[subject || ''] || subject || '-'
}

function getDifficultyType(difficulty: number): 'success' | 'warning' | 'danger' {
  if (difficulty <= 2) return 'success'
  if (difficulty <= 4) return 'warning'
  return 'danger'
}

// 加载讲解数据
async function loadExplanation() {
  if (isNew.value) return

  loading.value = true
  try {
    const explanation = await explanationsApi.getById(explanationId.value)
    Object.assign(formData, {
      title: explanation.title,
      summary: explanation.summary,
      content: explanation.content,
      examples: explanation.examples || [],
      key_points: explanation.key_points || [],
      estimated_time: explanation.estimated_time,
      knowledge_point_id: explanation.knowledge_point_id,
    })

    // 加载知识点信息
    if (explanation.knowledge_point) {
      knowledgePoint.value = explanation.knowledge_point as KnowledgePoint
    } else if (explanation.knowledge_point_id) {
      knowledgePoint.value = await knowledgePointsApi.getById(explanation.knowledge_point_id)
    }

    // 加载关联试题
    await loadRelatedQuestions(explanation.knowledge_point_id)
  } catch (error) {
    console.error('加载讲解失败:', error)
    ElMessage.error('加载讲解失败')
  } finally {
    loading.value = false
  }
}

// 加载关联试题
async function loadRelatedQuestions(knowledgePointId: string) {
  try {
    const response = await questionsApi.getList({
      knowledge_point_id: knowledgePointId,
      page_size: 20,
    })
    relatedQuestions.value = response.items
  } catch (error) {
    console.error('加载关联试题失败:', error)
  }
}

// 添加要点
function addKeyPoint() {
  if (!formData.key_points) {
    formData.key_points = []
  }
  formData.key_points.push({
    title: '',
    content: '',
  })
}

// 移除要点
function removeKeyPoint(index: number) {
  formData.key_points?.splice(index, 1)
}

// 添加例句
function addExample() {
  if (!formData.examples) {
    formData.examples = []
  }
  formData.examples.push({
    text: '',
    note: '',
  })
}

// 移除例句
function removeExample(index: number) {
  formData.examples?.splice(index, 1)
}

// 保存草稿
async function handleSaveDraft() {
  await saveExplanation()
}

// 保存并发布
async function handlePublish() {
  await saveExplanation()
  ElMessage.success('保存成功')
  goBack()
}

// 保存讲解
async function saveExplanation() {
  if (!formRef.value) return

  await formRef.value.validate(async (valid) => {
    if (!valid) return

    saving.value = true
    try {
      if (isNew.value) {
        await explanationsApi.create(formData as any)
      } else {
        await explanationsApi.update(explanationId.value, formData)
      }
      ElMessage.success('保存成功')
    } catch (error) {
      ElMessage.error('保存失败')
      throw error
    } finally {
      saving.value = false
    }
  })
}

// 返回
function goBack() {
  router.push('/admin/explanations')
}

// 初始化
onMounted(() => {
  loadExplanation()
})
</script>

<style scoped>
.explanation-edit {
  max-width: 1280px;
  margin: 0 auto;
}

.edit-container {
  display: flex;
  gap: 20px;
}

.left-panel {
  width: 300px;
  flex-shrink: 0;
}

.right-panel {
  flex: 1;
  min-width: 0;
}

.info-card {
  margin-bottom: 20px;
}

.related-questions-card {
  margin-bottom: 20px;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.related-questions-list {
  max-height: 300px;
  overflow-y: auto;
}

.question-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 0;
  border-bottom: 1px solid #ebeef5;
}

.question-item:last-child {
  border-bottom: none;
}

.question-text {
  flex: 1;
  font-size: 13px;
  color: #606266;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.edit-form {
  max-width: 800px;
}

.key-points-section,
.examples-section {
  padding: 0 16px;
}

.key-point-item,
.example-item {
  background: #f5f7fa;
  border-radius: 8px;
  padding: 16px;
  margin-bottom: 12px;
}

.key-point-header,
.example-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.key-point-index,
.example-index {
  font-weight: 600;
  color: var(--color-primary);
}
</style>
