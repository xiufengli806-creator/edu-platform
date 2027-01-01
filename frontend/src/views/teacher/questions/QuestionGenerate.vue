<template>
  <div class="question-generate-page">
    <PageHeader
      title="知识点智能出题"
      description="选择知识点 → 生成候选题 → 独立审题后上架"
    />

    <!-- 步骤条 -->
    <el-steps :active="currentStep" align-center class="step-bar">
      <el-step title="选择知识点" />
      <el-step title="设置参数" />
      <el-step title="生成结果" />
    </el-steps>

    <div class="main-content">
      <!-- 第一步：选择知识点 -->
      <PanelCard v-show="currentStep === 0" title="选择知识点">
        <template #extra>
          <el-tag type="info" size="small">已选 {{ selectedKpIds.length }} 个</el-tag>
        </template>
        <KnowledgePointSelector
          v-model="selectedKpIds"
          :subject="formData.subject"
          @change="handleKpChange"
        />
        <div class="step-actions">
          <el-button type="primary" :disabled="selectedKpIds.length === 0" @click="currentStep = 1">
            下一步
          </el-button>
        </div>
      </PanelCard>

      <!-- 第二步：设置参数 -->
      <PanelCard v-show="currentStep === 1" title="设置出题参数">
        <el-form label-width="100px" class="param-form">
          <el-form-item label="学科">
            <el-select v-model="formData.subject" placeholder="选择学科">
              <el-option
                v-for="s in defaults.subjects"
                :key="s.value"
                :label="s.label"
                :value="s.value"
              />
            </el-select>
          </el-form-item>
          
          <el-form-item label="教材体系">
            <el-select v-model="formData.curriculum" placeholder="全部教材" clearable @change="handleCurriculumChange">
              <el-option
                v-for="c in defaults.curriculums"
                :key="c.value"
                :label="c.label"
                :value="c.value"
              />
            </el-select>
          </el-form-item>

          <el-form-item label="级别">
            <el-select v-model="formData.level" placeholder="全部级别" clearable>
              <el-option
                v-for="l in defaults.levels"
                :key="l.value"
                :label="l.label"
                :value="l.value"
              />
            </el-select>
          </el-form-item>

          <el-form-item label="知识点类别">
            <el-select v-model="formData.dimension" placeholder="全部类别" clearable>
              <el-option
                v-for="d in defaults.dimensions"
                :key="d.value"
                :label="d.label"
                :value="d.value"
              />
            </el-select>
          </el-form-item>

          <el-form-item label="提示词模板">
            <el-select v-model="formData.template_id" placeholder="使用默认模板" clearable>
              <el-option
                v-for="tpl in templates"
                :key="tpl.id"
                :label="tpl.name"
                :value="tpl.id"
              />
            </el-select>
          </el-form-item>

          <el-form-item label="题型配置">
            <QuestionTypeConfig v-model="formData.question_types" />
          </el-form-item>

          <el-form-item label="附加要求">
            <el-input
              v-model="formData.requirements"
              type="textarea"
              :rows="3"
              placeholder="可输入特定的出题要求，如：重点关注be动词用法、结合日常对话场景..."
            />
          </el-form-item>
        </el-form>

        <div class="step-actions">
          <el-button @click="currentStep = 0">上一步</el-button>
          <el-button type="success" @click="handleAutoGenerate" :loading="autoGenerating" size="large">
            <el-icon style="margin-right: 4px"><MagicStick /></el-icon>
            生成待审题
          </el-button>
        </div>
      </PanelCard>

      <!-- 第三步：生成结果 -->
      <PanelCard v-show="currentStep === 2" title="生成结果">
        <template #extra>
          <el-tag :type="autoResult?.success ? 'success' : 'danger'" size="small">
            {{ autoResult?.message }}
          </el-tag>
        </template>

        <!-- 统计信息 -->
        <div v-if="autoResult" class="result-summary">
          <el-row :gutter="20">
            <el-col :span="8">
              <div class="stat-card stat-success">
                <div class="stat-number">{{ autoResult.created_count }}</div>
                <div class="stat-label">待审题目</div>
              </div>
            </el-col>
            <el-col :span="8">
              <div class="stat-card stat-info">
                <div class="stat-number">{{ autoResult.questions.length }}</div>
                <div class="stat-label">题目预览</div>
              </div>
            </el-col>
            <el-col :span="8">
              <div class="stat-card" :class="autoResult.errors.length ? 'stat-warning' : 'stat-success'">
                <div class="stat-number">{{ autoResult.errors.length }}</div>
                <div class="stat-label">异常题目</div>
              </div>
            </el-col>
          </el-row>
        </div>

        <!-- 题目预览列表 -->
        <div v-if="autoResult?.questions?.length" class="questions-preview">
          <h4>待审题目（{{ autoResult.questions.length }}道）</h4>
          <el-collapse>
            <el-collapse-item
              v-for="(q, idx) in autoResult.questions"
              :key="idx"
              :name="idx"
            >
              <template #title>
                <span class="q-title">
                  <el-tag :type="qTypeTag(q.question_type)" size="small">{{ qTypeLabel(q.question_type) }}</el-tag>
                  <span style="margin-left: 8px">{{ truncate(q.content?.text, 60) }}</span>
                  <el-tag type="info" size="small" style="margin-left: 8px">难度 {{ q.difficulty }}</el-tag>
                </span>
              </template>
              <div class="q-detail">
                <p v-if="q.content?.options && Object.keys(q.content.options).length" class="q-options">
                  <span v-for="opt in q.content.options" :key="opt" class="option-item">{{ opt }}</span>
                </p>
                <p>答案与解析将在独立作答后展示。</p>
                <p v-if="q.analysis"><strong>解析：</strong>{{ q.analysis }}</p>
              </div>
            </el-collapse-item>
          </el-collapse>
        </div>

        <!-- 异常信息 -->
        <div v-if="autoResult?.errors?.length" class="error-list">
          <h4>异常详情</h4>
          <el-alert
            v-for="(err, idx) in autoResult.errors"
            :key="idx"
            :title="err"
            type="warning"
            :closable="false"
            show-icon
            style="margin-bottom: 8px"
          />
        </div>

        <div class="step-actions">
          <el-button @click="handleReset">继续出题</el-button>
          <el-button type="success" @click="$router.push('/teacher/question-review')">独立审题</el-button>
          <el-button type="primary" @click="$router.push('/teacher/questions')">
            去题库查看
          </el-button>
        </div>
      </PanelCard>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { MagicStick } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import KnowledgePointSelector from '@/components/knowledge/KnowledgePointSelector.vue'
import QuestionTypeConfig from '@/components/question/QuestionTypeConfig.vue'
import { questionGenerateApi, type QuestionTypeConfig as QTConfig, type KnowledgePointInfo, type QuestionGenerateDefaults, type AutoGenerateResponse } from '@/api/questionGenerate'
import type { QuestionJsonValidateResult, QuestionJsonImportResult } from '@/api/questions'
import type { KnowledgePoint } from '@/api/questions'

// 当前步骤
const currentStep = ref(0)

// 选中的知识点
const selectedKpIds = ref<string[]>([])
const selectedKps = ref<KnowledgePoint[]>([])

// 默认配置（从后端动态加载）
const defaults = reactive<QuestionGenerateDefaults>({
  question_types: [],
  difficulty_options: [],
  subjects: [],
  dimensions: [],
  curriculums: [],
  levels: [],
})

// 表单数据
const formData = reactive({
  subject: 'EN',
  curriculum: undefined as string | undefined,
  level: undefined as string | undefined,
  dimension: undefined as string | undefined,
  grade: undefined as number | undefined,
  question_types: [] as QTConfig[],
  requirements: '',
  template_id: undefined as string | undefined,
})

// 模板列表
const templates = ref<any[]>([])

// 生成相关
const generatedPrompt = ref('')
const usedKnowledgePoints = ref<KnowledgePointInfo[]>([])
const estimatedQuestions = ref(0)

// 自动生成相关
const autoGenerating = ref(false)
const autoResult = ref<AutoGenerateResponse | null>(null)

// 导入相关
const jsonInput = ref('')
const validateResult = ref<QuestionJsonValidateResult | null>(null)
const importResult = ref<QuestionJsonImportResult | null>(null)


watch(() => formData.subject, () => { selectedKpIds.value = []; selectedKps.value = []; currentStep.value = 0 })

// 处理知识点选择变化
function handleKpChange(points: KnowledgePoint[]) {
  selectedKps.value = points
}

// 一键自动生成试题
async function handleAutoGenerate() {
  if (selectedKpIds.value.length === 0) {
    ElMessage.warning('请先选择知识点')
    return
  }
  if (formData.question_types.length === 0) {
    ElMessage.warning('请至少启用一种题型')
    return
  }

  autoGenerating.value = true
  autoResult.value = null
  
  const totalExpected = formData.question_types.reduce((sum, qt) => sum + qt.count, 0)
  ElMessage.info(`正在调用AI生成 ${totalExpected} 道试题，预计需要10-30秒...`)
  
  try {
    const result = await questionGenerateApi.autoGenerate({
      knowledge_point_ids: selectedKpIds.value,
      subject: formData.subject,
      curriculum: formData.curriculum || undefined,
      level: formData.level || undefined,
      dimension: formData.dimension || undefined,
      grade: formData.grade,
      question_types: formData.question_types,
      requirements: formData.requirements || undefined,
      template_id: formData.template_id || undefined,
    })
    
    autoResult.value = result
    
    if (result.success) {
      ElMessage.success(result.message)
      currentStep.value = 2
    } else {
      ElMessage.error(result.message || '生成失败')
    }
  } catch (error: any) {
    const msg = error?.response?.data?.message || error?.response?.data?.detail || 'AI生成失败，请稍后重试'
    ElMessage.error(msg)
  } finally {
    autoGenerating.value = false
  }
}

// 题型标签
const qTypeLabelMap: Record<string, string> = {
  choice: '选择题', fill_blank: '填空题', judgment: '判断题',
  short_answer: '简答题', essay: '作文题', calculation: '计算题', geometry: '几何题',
}
const qTypeTagMap: Record<string, string> = {
  choice: 'primary', fill_blank: 'success', judgment: 'warning',
  short_answer: 'info', essay: 'danger', calculation: '', geometry: '',
}
function qTypeLabel(type: string) { return qTypeLabelMap[type] || type }
function qTypeTag(type: string): any { return qTypeTagMap[type] || '' }
function truncate(text: string, len: number) { return text && text.length > len ? text.slice(0, len) + '...' : text || '' }

// 重置
function handleReset() {
  currentStep.value = 0
  selectedKpIds.value = []
  selectedKps.value = []
  generatedPrompt.value = ''
  usedKnowledgePoints.value = []
  estimatedQuestions.value = 0
  autoResult.value = null
  jsonInput.value = ''
  validateResult.value = null
  importResult.value = null
}

// 教材变更时重置级别
function handleCurriculumChange() {
  formData.level = undefined
}

// 加载默认配置
async function loadDefaults() {
  try {
    const data = await questionGenerateApi.getDefaults()
    Object.assign(defaults, data)
  } catch {
    console.error('加载默认配置失败')
  }
}

// 加载模板
async function loadTemplates() {
  try {
    templates.value = await questionGenerateApi.getTemplates()
  } catch {
    templates.value = []
  }
}

loadDefaults()
loadTemplates()
</script>

<style scoped>
.question-generate-page {
  max-width: 1100px;
  margin: 0 auto;
}

.step-bar {
  margin-bottom: 24px;
}

.main-content {
  min-height: 500px;
}

.step-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid var(--border-light);
}

.param-form {
  max-width: 600px;
}

.used-kps {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 16px;
  padding: 12px;
  background: var(--el-fill-color-lighter);
  border-radius: 8px;
}

.used-kps .label {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.kp-tag .kp-dimension {
  margin-left: 4px;
  font-size: 11px;
  opacity: 0.7;
}

.prompt-content {
  margin-top: 8px;
}

.prompt-textarea :deep(textarea) {
  font-family: 'Monaco', 'Menlo', 'Courier New', monospace;
  font-size: 13px;
  line-height: 1.6;
}

.import-tip {
  margin-bottom: 16px;
}

.import-form {
  margin-top: 12px;
}

.json-input :deep(textarea) {
  font-family: 'Monaco', 'Menlo', 'Courier New', monospace;
  font-size: 13px;
  line-height: 1.6;
}

.import-actions {
  display: flex;
  gap: 12px;
  margin-top: 16px;
}

.validate-result,
.import-result {
  margin-top: 16px;
}

.error-item {
  font-size: 13px;
  color: var(--el-color-danger);
  margin: 4px 0;
}

/* 生成结果样式 */
.result-summary {
  margin-bottom: 24px;
}

.stat-card {
  text-align: center;
  padding: 20px 16px;
  border-radius: 10px;
  background: var(--el-fill-color-lighter);
  transition: transform 0.2s;
}

.stat-card:hover {
  transform: translateY(-2px);
}

.stat-number {
  font-size: 32px;
  font-weight: 700;
  line-height: 1.2;
}

.stat-label {
  font-size: 13px;
  color: var(--el-text-color-secondary);
  margin-top: 6px;
}

.stat-success { background: color-mix(in srgb, var(--el-color-success) 12%, var(--bg-primary)); }
.stat-success .stat-number { color: var(--el-color-success); }

.stat-info { background: color-mix(in srgb, var(--color-primary) 12%, var(--bg-primary)); }
.stat-info .stat-number { color: var(--color-primary); }

.stat-warning { background: color-mix(in srgb, var(--el-color-warning) 12%, var(--bg-primary)); }
.stat-warning .stat-number { color: var(--el-color-warning); }

.questions-preview {
  margin-top: 20px;
}

.questions-preview h4 {
  font-size: 15px;
  font-weight: 600;
  margin-bottom: 12px;
  color: var(--el-text-color-primary);
}

.q-title {
  display: flex;
  align-items: center;
  font-size: 13px;
}

.q-detail {
  padding: 8px 0;
  font-size: 13px;
  line-height: 1.8;
}

.q-detail p {
  margin: 4px 0;
}

.q-options {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.option-item {
  background: var(--el-fill-color-lighter);
  padding: 2px 10px;
  border-radius: 4px;
  font-size: 13px;
}

.error-list {
  margin-top: 20px;
}

.error-list h4 {
  font-size: 15px;
  font-weight: 600;
  margin-bottom: 12px;
  color: var(--el-color-warning);
}
</style>
