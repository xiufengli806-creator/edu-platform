<template>
  <div class="knowledge-import-page">
    <PageHeader
      title="知识点导入工具"
      description="使用外部 AI 提取知识点，校验后一键导入系统"
    />

    <el-row :gutter="20">
      <!-- 左侧：提示词模板 -->
      <el-col :span="8">
        <PanelCard title="提示词模板">
          <template #extra>
            <el-button type="primary" size="small" @click="showTemplateDialog = true">
              管理模板
            </el-button>
          </template>

          <div class="template-list">
            <div
              v-for="template in promptTemplates"
              :key="template.id"
              class="template-item"
              :class="{ active: selectedTemplate?.id === template.id }"
              @click="selectTemplate(template)"
            >
              <div class="template-name">
                <el-tag v-if="template.is_default" type="success" size="small">默认</el-tag>
                {{ template.name }}
              </div>
              <div class="template-category">{{ getCategoryLabel(template.category) }}</div>
            </div>
          </div>

          <el-divider />

          <div v-if="selectedTemplate" class="prompt-content">
            <div class="prompt-actions">
              <el-button type="primary" size="small" @click="copyPrompt">
                <el-icon><CopyDocument /></el-icon>
                复制提示词
              </el-button>
            </div>
            <el-input
              v-model="selectedTemplate.prompt_content"
              type="textarea"
              :rows="20"
              readonly
              class="prompt-textarea"
            />
          </div>
          <el-empty v-else description="请选择一个提示词模板" />
        </PanelCard>
      </el-col>

      <!-- 右侧：JSON输入和校验 -->
      <el-col :span="16">
        <PanelCard title="导入数据">
          <template #extra>
            <el-button-group>
              <el-button size="small" @click="loadSampleData">加载示例</el-button>
              <el-button size="small" type="danger" @click="clearData">清空</el-button>
            </el-button-group>
          </template>

          <!-- 步骤指示器 -->
          <el-steps :active="currentStep" finish-status="success" class="steps">
            <el-step title="粘贴JSON" description="粘贴AI输出的JSON数据" />
            <el-step title="校验数据" description="校验数据格式和完整性" />
            <el-step title="确认导入" description="确认后导入系统" />
            <el-step title="查看结果" description="查看导入的知识点" />
          </el-steps>

          <!-- 步骤1：JSON输入 -->
          <div v-show="currentStep === 0" class="step-content">
            <el-input
              v-model="jsonData"
              type="textarea"
              :rows="15"
              placeholder="请粘贴外部AI工具输出的JSON数据..."
              class="json-input"
            />
            <div class="step-actions">
              <el-button type="primary" @click="validateData" :loading="validating">
                校验数据
              </el-button>
            </div>
          </div>

          <!-- 步骤2：校验结果 -->
          <div v-show="currentStep === 1" class="step-content">
            <el-alert
              v-if="validationResult"
              :title="validationResult.message"
              :type="validationResult.is_valid ? 'success' : 'error'"
              show-icon
              class="validation-alert"
            />

            <div v-if="validationResult" class="validation-details">
              <el-descriptions :column="2" border>
                <el-descriptions-item label="章节数">{{ validationResult.stats.chapter_count }}</el-descriptions-item>
                <el-descriptions-item label="知识点数">{{ validationResult.stats.knowledge_point_count }}</el-descriptions-item>
                <el-descriptions-item label="考点数">{{ validationResult.stats.exam_point_count }}</el-descriptions-item>
                <el-descriptions-item label="已存在知识点">{{ validationResult.stats.existing_codes?.length || 0 }}</el-descriptions-item>
              </el-descriptions>

              <!-- 警告信息 -->
              <div v-if="validationResult.warnings?.length" class="validation-warnings">
                <h4>⚠️ 警告</h4>
                <ul>
                  <li v-for="(warning, idx) in validationResult.warnings" :key="idx">{{ warning }}</li>
                </ul>
              </div>

              <!-- 错误信息 -->
              <div v-if="validationResult.errors?.length" class="validation-errors">
                <h4>错误</h4>
                <ul>
                  <li v-for="(error, idx) in validationResult.errors" :key="idx">{{ error }}</li>
                </ul>
              </div>

              <!-- 已存在的知识点 -->
              <div v-if="validationResult.stats.existing_codes?.length" class="existing-kps">
                <h4>已存在的知识点（将更新）</h4>
                <el-tag v-for="kp in validationResult.stats.existing_codes" :key="kp.code" class="kp-tag">
                  {{ kp.code }}: {{ kp.name }}
                </el-tag>
              </div>

              <!-- 重复检测结果 -->
              <div v-if="checkingDuplicates" class="duplicate-check-loading">
                <el-icon class="is-loading"><Loading /></el-icon>
                <span>正在检测重复知识点...</span>
              </div>
              
              <div v-else-if="duplicateCheckResult?.has_duplicates" class="duplicate-check-result">
                <h4>检测到重复知识点</h4>
                <el-alert
                  type="warning"
                  :closable="false"
                  show-icon
                  class="duplicate-alert"
                >
                  <template #title>
                    发现 {{ duplicateCheckResult.duplicates.length }} 组相似知识点，建议检查是否需要合并
                  </template>
                </el-alert>
                
                <!-- 合并建议 -->
                <div v-if="duplicateCheckResult.suggestions?.length" class="suggestions">
                  <h5>💡 合并建议</h5>
                  <ul>
                    <li v-for="(suggestion, idx) in duplicateCheckResult.suggestions" :key="idx">
                      {{ suggestion }}
                    </li>
                  </ul>
                </div>
                
                <!-- 重复详情 -->
                <el-collapse class="duplicate-details">
                  <el-collapse-item title="查看重复详情" name="duplicates">
                    <div 
                      v-for="(dup, idx) in duplicateCheckResult.duplicates" 
                      :key="idx" 
                      class="duplicate-item"
                    >
                      <div class="dup-header">
                        <el-tag :type="dup.similarity >= 0.9 ? 'danger' : 'warning'" size="small">
                          相似度 {{ (dup.similarity * 100).toFixed(0) }}%
                        </el-tag>
                        <span class="dup-reason">{{ dup.reason }}</span>
                      </div>
                      <div class="dup-kps">
                        <div class="dup-kp">
                          <span class="kp-label">待导入:</span>
                          <span class="kp-name">{{ dup.kp1.name }}</span>
                          <span v-if="dup.kp1.code" class="kp-code">({{ dup.kp1.code }})</span>
                          <span v-if="dup.kp1.chapter" class="kp-chapter">- {{ dup.kp1.chapter }}</span>
                        </div>
                        <div class="dup-kp">
                          <span class="kp-label">{{ dup.kp2.id ? '已存在:' : '待导入:' }}</span>
                          <span class="kp-name">{{ dup.kp2.name }}</span>
                          <span v-if="dup.kp2.code" class="kp-code">({{ dup.kp2.code }})</span>
                          <span v-if="dup.kp2.chapter" class="kp-chapter">- {{ dup.kp2.chapter }}</span>
                        </div>
                      </div>
                    </div>
                  </el-collapse-item>
                </el-collapse>
              </div>
            </div>

            <div class="step-actions">
              <el-button @click="currentStep = 0">返回修改</el-button>
              <el-button
                v-if="validationResult?.is_valid"
                type="primary"
                @click="currentStep = 2"
              >
                下一步
              </el-button>
            </div>
          </div>

          <!-- 步骤3：确认导入 -->
          <div v-show="currentStep === 2" class="step-content">
            <el-alert
              title="确认导入"
              type="info"
              show-icon
              class="confirm-alert"
            >
              <template #default>
                即将导入 <strong>{{ validationResult?.stats.chapter_count }}</strong> 个章节、
                <strong>{{ validationResult?.stats.knowledge_point_count }}</strong> 个知识点、
                <strong>{{ validationResult?.stats.exam_point_count }}</strong> 个考点。
                <br />
                请确认数据无误后点击导入按钮。
              </template>
            </el-alert>

            <div class="step-actions">
              <el-button @click="currentStep = 1">返回</el-button>
              <el-button type="primary" @click="doImport" :loading="importing">
                确认导入
              </el-button>
            </div>
          </div>

          <!-- 步骤4：导入结果 -->
          <div v-show="currentStep === 3" class="step-content">
            <el-result
              v-if="importResult?.success"
              icon="success"
              title="导入成功"
              :sub-title="`已成功导入 ${importResult.chapter_count} 个章节、${importResult.knowledge_point_count} 个知识点`"
            >
              <template #extra>
                <el-button type="primary" @click="viewTextbook">查看教材详情</el-button>
                <el-button @click="resetImport">继续导入</el-button>
              </template>
            </el-result>
            <el-result
              v-else
              icon="error"
              title="导入失败"
              :sub-title="importResult?.message"
            >
              <template #extra>
                <el-button @click="currentStep = 1">返回修改</el-button>
              </template>
            </el-result>
          </div>
        </PanelCard>
      </el-col>
    </el-row>

    <!-- 模板管理对话框 -->
    <el-dialog v-model="showTemplateDialog" title="管理提示词模板" width="800px">
      <el-form :model="templateForm" label-width="100px">
        <el-form-item label="模板名称">
          <el-input v-model="templateForm.name" placeholder="输入模板名称" />
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="templateForm.category" placeholder="选择分类">
            <el-option-group label="教材提取">
              <el-option label="语文教材" value="textbook_zh" />
              <el-option label="数学教材" value="textbook_ma" />
              <el-option label="英语教材" value="textbook_en" />
              <el-option label="政治教材" value="textbook_po" />
              <el-option label="历史教材" value="textbook_hi" />
              <el-option label="地理教材" value="textbook_ge" />
              <el-option label="物理教材" value="textbook_ph" />
              <el-option label="化学教材" value="textbook_ch" />
              <el-option label="生物教材" value="textbook_bi" />
            </el-option-group>
            <el-option-group label="拓展阅读">
              <el-option label="古诗文" value="reading_gushi" />
              <el-option label="四大名著" value="reading_mingzhu" />
              <el-option label="名人故事" value="reading_mingren" />
              <el-option label="成语故事" value="reading_chengyu" />
              <el-option label="古文经典" value="reading_guwen" />
              <el-option label="历史故事" value="reading_lishi" />
              <el-option label="科学故事" value="reading_kexue" />
              <el-option label="文学名著" value="reading_wenxue" />
            </el-option-group>
            <el-option-group label="其他">
              <el-option label="考点提取" value="exam_point" />
            </el-option-group>
          </el-select>
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="templateForm.description" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="提示词内容">
          <el-input v-model="templateForm.prompt_content" type="textarea" :rows="15" />
        </el-form-item>
        <el-form-item label="设为默认">
          <el-switch v-model="templateForm.is_default" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showTemplateDialog = false">取消</el-button>
        <el-button type="primary" @click="saveTemplate">保存模板</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { CopyDocument, Loading } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import {
  getPromptTemplates,
  createPromptTemplate,
  validateImportData,
  executeImport,
  checkDuplicates,
  type DuplicateCheckResult
} from '@/api/knowledgeImport'

// 状态
const currentStep = ref(0)
const jsonData = ref('')
const validating = ref(false)
const importing = ref(false)
const checkingDuplicates = ref(false)
const validationResult = ref<any>(null)
const duplicateCheckResult = ref<DuplicateCheckResult | null>(null)
const importResult = ref<any>(null)
const promptTemplates = ref<any[]>([])
const selectedTemplate = ref<any>(null)
const showTemplateDialog = ref(false)
const templateForm = ref({
  name: '',
  category: 'textbook',
  description: '',
  prompt_content: '',
  is_default: false
})

// 加载提示词模板
const loadTemplates = async () => {
  try {
    const res = await getPromptTemplates()
    promptTemplates.value = res.data || []
    // 默认选中第一个
    if (promptTemplates.value.length > 0) {
      const defaultTemplate = promptTemplates.value.find(t => t.is_default)
      selectedTemplate.value = defaultTemplate || promptTemplates.value[0]
    }
  } catch (error) {
    console.error('加载模板失败', error)
  }
}

// 选择模板
const selectTemplate = (template: any) => {
  selectedTemplate.value = template
}

// 复制提示词
const copyPrompt = async () => {
  if (!selectedTemplate.value) return
  
  try {
    await navigator.clipboard.writeText(selectedTemplate.value.prompt_content)
    ElMessage.success('提示词已复制到剪贴板')
  } catch (error) {
    ElMessage.error('复制失败')
  }
}

// 获取分类标签
const getCategoryLabel = (category: string) => {
  const labels: Record<string, string> = {
    // 教材提取
    textbook_zh: '语文教材',
    textbook_ma: '数学教材',
    textbook_en: '英语教材',
    textbook_po: '政治教材',
    textbook_hi: '历史教材',
    textbook_ge: '地理教材',
    textbook_ph: '物理教材',
    textbook_ch: '化学教材',
    textbook_bi: '生物教材',
    // 拓展阅读
    reading_gushi: '古诗文',
    reading_mingzhu: '四大名著',
    reading_mingren: '名人故事',
    reading_chengyu: '成语故事',
    reading_guwen: '古文经典',
    reading_lishi: '历史故事',
    reading_kexue: '科学故事',
    reading_wenxue: '文学名著',
    // 其他
    exam_point: '考点提取'
  }
  return labels[category] || category
}

// 校验数据
const validateData = async () => {
  if (!jsonData.value.trim()) {
    ElMessage.warning('请输入JSON数据')
    return
  }

  validating.value = true
  try {
    const data = JSON.parse(jsonData.value)
    const res = await validateImportData(data)
    validationResult.value = res.data || res
    
    // 校验通过后检测重复
    if (validationResult.value.is_valid) {
      currentStep.value = 1
      // 自动检测重复
      await checkDuplicateKnowledgePoints(data)
    } else {
      currentStep.value = 1
    }
  } catch (error: any) {
    if (error.message?.includes('JSON')) {
      ElMessage.error('JSON格式错误，请检查')
    } else {
      ElMessage.error('校验失败: ' + (error.message || '未知错误'))
    }
  } finally {
    validating.value = false
  }
}

// 检测重复知识点
const checkDuplicateKnowledgePoints = async (data: any) => {
  checkingDuplicates.value = true
  try {
    const res = await checkDuplicates(data)
    duplicateCheckResult.value = res.data || res
  } catch (error: any) {
    console.error('重复检测失败:', error)
    // 重复检测失败不影响导入流程
  } finally {
    checkingDuplicates.value = false
  }
}

// 执行导入
const doImport = async () => {
  importing.value = true
  try {
    const data = JSON.parse(jsonData.value)
    const res = await executeImport(data)
    importResult.value = res.data || res
    currentStep.value = 3
  } catch (error: any) {
    ElMessage.error('导入失败: ' + (error.message || '未知错误'))
  } finally {
    importing.value = false
  }
}

// 查看教材详情
const router = useRouter()
const viewTextbook = () => {
  if (importResult.value?.textbook_id) {
    // 跳转到教材管理页面并自动打开详情
    router.push(`/admin/textbooks?textbook_id=${importResult.value.textbook_id}`)
  } else {
    ElMessage.warning('未找到教材ID')
  }
}

// 重置导入
const resetImport = () => {
  currentStep.value = 0
  jsonData.value = ''
  validationResult.value = null
  duplicateCheckResult.value = null
  importResult.value = null
}

// 清空数据
const clearData = () => {
  jsonData.value = ''
  validationResult.value = null
  duplicateCheckResult.value = null
  importResult.value = null
  currentStep.value = 0
}

// 加载示例数据
const loadSampleData = () => {
  jsonData.value = JSON.stringify({
    textbook: {
      name: "小学数学三年级上册",
      publisher: "人教版",
      subject: "MA",
      grade: 3,
      semester: "上"
    },
    chapters: [
      {
        chapter_code: "U1",
        title: "时、分、秒",
        level: 1,
        order_index: 1,
        knowledge_points: [
          {
            code: "MA-TM-001",
            name: "秒的认识",
            category: "概念",
            difficulty: 2,
            description: "认识时间单位秒，知道1分=60秒",
            keywords: ["秒", "时间单位", "1分=60秒"],
            is_core: true,
            exam_points: [
              {
                name: "秒的单位换算",
                description: "秒与分的单位换算",
                question_types: ["填空题", "选择题"],
                frequency: 4
              }
            ]
          }
        ]
      }
    ]
  }, null, 2)
}

// 保存模板
const saveTemplate = async () => {
  try {
    await createPromptTemplate(templateForm.value)
    ElMessage.success('保存成功')
    showTemplateDialog.value = false
    loadTemplates()
  } catch (error) {
    ElMessage.error('保存失败')
  }
}

onMounted(() => {
  loadTemplates()
})
</script>

<style scoped>
.knowledge-import-page {
  max-width: 1280px;
  margin: 0 auto;
}

.template-list {
  max-height: 300px;
  overflow-y: auto;
}

.template-item {
  padding: 12px;
  border: 1px solid var(--border-light);
  border-radius: var(--radius-md);
  margin-bottom: 8px;
  cursor: pointer;
  transition: border-color var(--transition-fast), background var(--transition-fast);
}

.template-item:hover {
  border-color: var(--color-primary);
}

.template-item.active {
  border-color: var(--color-primary);
  background-color: color-mix(in srgb, var(--color-primary) 10%, var(--bg-primary));
}

.template-name {
  font-weight: 500;
  margin-bottom: 4px;
}

.template-category {
  font-size: 12px;
  color: var(--text-secondary);
}

.prompt-actions {
  margin-bottom: 12px;
}

.prompt-textarea {
  font-family: monospace;
}

.steps {
  margin-bottom: 30px;
}

.step-content {
  min-height: 400px;
}

.json-input {
  font-family: monospace;
}

.step-actions {
  margin-top: 20px;
  text-align: right;
}

.validation-alert {
  margin-bottom: 20px;
}

.validation-details {
  margin-top: 20px;
}

.validation-warnings,
.validation-errors {
  margin-top: 16px;
  padding: 12px;
  border-radius: 4px;
}

.validation-warnings {
  background-color: #fdf6ec;
}

.validation-errors {
  background-color: #fef0f0;
}

.validation-warnings h4,
.validation-errors h4 {
  margin: 0 0 8px 0;
}

.validation-warnings ul,
.validation-errors ul {
  margin: 0;
  padding-left: 20px;
}

.existing-kps {
  margin-top: 16px;
}

.existing-kps h4 {
  margin: 0 0 12px 0;
}

.kp-tag {
  margin: 4px;
}

.confirm-alert {
  margin-bottom: 20px;
}

/* 重复检测样式 */
.duplicate-check-loading {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 16px;
  color: var(--text-secondary);
}

.duplicate-check-result {
  margin-top: 16px;
  padding: 16px;
  background-color: #fdf6ec;
  border-radius: 4px;
}

.duplicate-check-result h4 {
  margin: 0 0 12px 0;
  color: #e6a23c;
}

.duplicate-alert {
  margin-bottom: 12px;
}

.suggestions {
  margin-bottom: 12px;
  padding: 12px;
  background-color: #fff;
  border-radius: 4px;
}

.suggestions h5 {
  margin: 0 0 8px 0;
  color: var(--color-primary);
}

.suggestions ul {
  margin: 0;
  padding-left: 20px;
}

.suggestions li {
  margin: 4px 0;
  color: var(--text-secondary);
}

.duplicate-details {
  margin-top: 12px;
}

.duplicate-item {
  padding: 12px;
  margin-bottom: 8px;
  border: 1px solid var(--border-light);
  border-radius: 4px;
  background-color: #fff;
}

.dup-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.dup-reason {
  color: var(--text-secondary);
  font-size: 13px;
}

.dup-kps {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.dup-kp {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
}

.kp-label {
  color: var(--text-secondary);
  min-width: 60px;
}

.kp-name {
  font-weight: 500;
  color: var(--text-primary);
}

.kp-code {
  color: var(--text-secondary);
  font-family: monospace;
}

.kp-chapter {
  color: #c0c4cc;
}
</style>
