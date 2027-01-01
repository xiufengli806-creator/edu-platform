<template>
  <div class="question-import-demo">
    <el-row :gutter="20">
      <!-- 左侧：上传配置 + 图片预览 -->
      <el-col :span="10">
        <el-card shadow="never" class="upload-card">
          <template #header>
            <span>上传试卷文件</span>
          </template>
          
          <el-form label-width="100px" size="default">
            <el-form-item label="OCR服务商">
              <el-radio-group v-model="form.ocrProvider">
                <el-radio value="aliyun">阿里云</el-radio>
                <el-radio value="mock">模拟</el-radio>
              </el-radio-group>
            </el-form-item>
            
            <el-form-item label="识别模式">
              <el-radio-group v-model="form.ocrApi">
                <el-radio value="structured">结构化切题</el-radio>
                <el-radio value="paper">整页识别</el-radio>
              </el-radio-group>
            </el-form-item>

            <el-form-item label="支持格式">
              <el-tag size="small">图片</el-tag>
              <el-tag size="small" type="success">PDF</el-tag>
              <el-tag size="small" type="warning">Word</el-tag>
            </el-form-item>
          </el-form>

          <el-upload
            ref="uploadRef"
            class="upload-area"
            drag
            :auto-upload="false"
            :limit="1"
            accept=".jpg,.jpeg,.png,.pdf,.docx,.doc"
            :on-change="handleFileChange"
            :on-exceed="handleExceed"
          >
            <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
            <div class="el-upload__text">拖拽文件到此处，或 <em>点击上传</em></div>
            <template #tip>
              <div class="el-upload__tip">支持 JPG、PNG、PDF、Word 文件</div>
            </template>
          </el-upload>

          <div class="upload-actions">
            <el-button
              type="primary"
              :loading="loading"
              :disabled="!form.file"
              @click="submitPreview"
            >
              {{ loading ? '识别中...' : '开始识别' }}
            </el-button>
            <el-button @click="resetForm">重置</el-button>
          </div>
        </el-card>

        <!-- 原图预览 -->
        <el-card v-if="imagePreview" shadow="never" class="preview-card">
          <template #header>
            <div class="preview-header">
              <span>原图预览</span>
              <el-button size="small" @click="openImagePreview">
                <el-icon><ZoomIn /></el-icon> 放大
              </el-button>
            </div>
          </template>
          <el-image
            :src="imagePreview"
            fit="contain"
            class="preview-image"
            :preview-src-list="[imagePreview]"
            :z-index="9999"
          />
        </el-card>
      </el-col>

      <!-- 右侧：识别结果 + 入库预览 -->
      <el-col :span="14">
        <el-card shadow="never" class="result-card">
          <template #header>
            <div class="result-header">
              <span>识别结果</span>
              <template v-if="result">
                <el-tag :type="result.success ? 'success' : 'danger'">
                  {{ result.success ? '成功' : '失败' }}
                </el-tag>
                <span class="process-time">{{ result.process_time_ms }}ms</span>
              </template>
            </div>
          </template>

          <!-- 错误提示 -->
          <el-alert
            v-if="result && !result.success"
            :title="result.error || '识别失败'"
            type="error"
            show-icon
            :closable="false"
            class="error-alert"
          />

          <!-- 成功结果 -->
          <template v-if="result && result.success">
            <!-- 统计信息 -->
            <el-descriptions :column="4" border class="stats-desc">
              <el-descriptions-item label="文件类型">{{ result.file_type }}</el-descriptions-item>
              <el-descriptions-item label="识别题目数">{{ result.question_count }}</el-descriptions-item>
              <el-descriptions-item label="平均置信度">
                {{ (result.overall_confidence * 100).toFixed(1) }}%
              </el-descriptions-item>
              <el-descriptions-item label="OCR API">{{ result.ocr_api }}</el-descriptions-item>
            </el-descriptions>

            <!-- 入库设置 -->
            <el-divider>入库设置</el-divider>
            <el-form :inline="true" size="default" class="import-settings">
              <el-form-item label="学科">
                <el-select v-model="importSettings.subject" style="width: 100px">
                  <el-option label="数学" value="数学" />
                  <el-option label="语文" value="语文" />
                  <el-option label="英语" value="英语" />
                  <el-option label="物理" value="物理" />
                  <el-option label="化学" value="化学" />
                </el-select>
              </el-form-item>
              <el-form-item label="年级">
                <el-select v-model="importSettings.grade" style="width: 100px" clearable>
                  <el-option v-for="g in 12" :key="g" :label="`${g}年级`" :value="g" />
                </el-select>
              </el-form-item>
              <el-form-item label="难度">
                <el-rate v-model="importSettings.difficulty" :max="5" />
              </el-form-item>
              <el-form-item>
                <el-button type="success" @click="selectAllQuestions">全选</el-button>
                <el-button @click="deselectAllQuestions">取消全选</el-button>
              </el-form-item>
            </el-form>

            <!-- 题目列表（层级结构） -->
            <el-divider>待入库题目 (勾选确认入库)</el-divider>
            
            <!-- 层级结构显示 -->
            <div v-if="result && result.parts && result.parts.length > 0" class="hierarchy-view">
              <el-collapse v-model="activeParts" class="parts-collapse">
                <el-collapse-item 
                  v-for="part in result.parts" 
                  :key="part.part_number"
                  :name="part.part_number"
                >
                  <template #title>
                    <div class="part-title">
                      <el-checkbox 
                        :model-value="isPartSelected(part)"
                        :indeterminate="isPartIndeterminate(part)"
                        @change="(val: string | number | boolean) => togglePartSelection(part, !!val)"
                        @click.stop
                      />
                      <span class="part-label">{{ part.part_title || `第${part.part_number}大题` }}</span>
                      <el-tag size="small" type="info">{{ part.questions.length }}题</el-tag>
                    </div>
                  </template>
                  
                  <!-- 小题列表 -->
                  <el-table 
                    :data="getPartQuestions(part)" 
                    stripe 
                    row-key="number"
                    @selection-change="handleSelectionChange"
                  >
                    <el-table-column type="selection" width="50" />
                    <el-table-column prop="number" label="题号" width="60" />
                    <el-table-column prop="question_type" label="类型" width="100">
                      <template #default="{ row }">
                        <el-select v-model="row.question_type" size="small" style="width: 80px">
                          <el-option label="选择题" value="choice" />
                          <el-option label="填空题" value="fill_blank" />
                          <el-option label="简答题" value="short_answer" />
                          <el-option label="计算题" value="calculation" />
                          <el-option label="几何题" value="geometry" />
                        </el-select>
                      </template>
                    </el-table-column>
                    <el-table-column prop="question_text" label="题干（可编辑）" min-width="250">
                      <template #default="{ row }">
                        <el-input
                          v-model="row.question_text"
                          type="textarea"
                          :rows="2"
                          placeholder="题干内容"
                        />
                        <!-- 子题显示 -->
                        <div v-if="row.sub_questions && row.sub_questions.length > 0" class="sub-questions">
                          <el-tag size="small" type="warning">含{{ row.sub_questions.length }}个子题</el-tag>
                          <el-button 
                            size="small" 
                            type="primary" 
                            link
                            @click="toggleSubQuestions(row)"
                          >
                            {{ expandedQuestions.has(row.number) ? '收起' : '展开' }}子题
                          </el-button>
                        </div>
                        <!-- 子题列表 -->
                        <div v-if="row.sub_questions && row.sub_questions.length > 0 && expandedQuestions.has(row.number)" class="sub-questions-list">
                          <div v-for="(sq, sIdx) in row.sub_questions" :key="sq.number" class="sub-question-item">
                            <div class="sub-question-header">
                              <el-checkbox v-model="sq.selected" />
                              <el-tag size="small" type="info">({{ sq.sub_number || (sIdx + 1) }})</el-tag>
                              <el-select v-model="sq.question_type" size="small" style="width: 80px; margin-left: 8px">
                                <el-option label="选择题" value="choice" />
                                <el-option label="填空题" value="fill_blank" />
                                <el-option label="简答题" value="short_answer" />
                                <el-option label="计算题" value="calculation" />
                              </el-select>
                            </div>
                            <el-input
                              v-model="sq.question_text"
                              type="textarea"
                              :rows="2"
                              placeholder="子题内容"
                              class="sub-question-input"
                            />
                            <div class="sub-question-answer">
                              <span class="answer-label">答案:</span>
                              <el-input v-model="sq.answer" size="small" style="width: 100px" />
                            </div>
                          </div>
                        </div>
                      </template>
                    </el-table-column>
                    <el-table-column prop="answer" label="答案" width="120">
                      <template #default="{ row }">
                        <el-input v-model="row.answer" placeholder="答案" size="small" />
                      </template>
                    </el-table-column>
                    <el-table-column label="操作" width="80">
                      <template #default="{ $index }">
                        <el-button 
                          type="danger" 
                          size="small" 
                          :icon="Delete"
                          circle
                          @click="removeQuestion($index)"
                        />
                      </template>
                    </el-table-column>
                  </el-table>
                </el-collapse-item>
              </el-collapse>
            </div>
            
            <!-- 扁平列表显示（备用） -->
            <el-table 
              v-else
              :data="editableQuestions" 
              stripe 
              max-height="350" 
              row-key="number"
              @selection-change="handleSelectionChange"
            >
              <el-table-column type="selection" width="50" />
              <el-table-column prop="number" label="题号" width="60" />
              <el-table-column prop="question_type" label="类型" width="100">
                <template #default="{ row }">
                  <el-select v-model="row.question_type" size="small" style="width: 80px">
                    <el-option label="选择题" value="choice" />
                    <el-option label="填空题" value="fill_blank" />
                    <el-option label="简答题" value="short_answer" />
                    <el-option label="计算题" value="calculation" />
                    <el-option label="几何题" value="geometry" />
                  </el-select>
                </template>
              </el-table-column>
              <el-table-column prop="question_text" label="题干（可编辑）" min-width="250">
                <template #default="{ row }">
                  <el-input
                    v-model="row.question_text"
                    type="textarea"
                    :rows="2"
                    placeholder="题干内容"
                  />
                  <div class="question-tags">
                    <el-tag v-if="row.formulas && row.formulas.length > 0" size="small" type="info">
                      含公式 ({{ row.formulas.length }})
                    </el-tag>
                    <el-tag v-if="row.has_geometry" size="small" type="warning">几何题</el-tag>
                  </div>
                </template>
              </el-table-column>
              <el-table-column prop="answer" label="答案" width="120">
                <template #default="{ row }">
                  <el-input v-model="row.answer" placeholder="答案" size="small" />
                </template>
              </el-table-column>
              <el-table-column label="操作" width="80">
                <template #default="{ $index }">
                  <el-button 
                    type="danger" 
                    size="small" 
                    :icon="Delete"
                    circle
                    @click="removeQuestion($index)"
                  />
                </template>
              </el-table-column>
            </el-table>

            <!-- 入库按钮 -->
            <div class="import-actions">
              <el-button 
                type="primary" 
                size="large"
                :loading="importing"
                :disabled="selectedQuestions.length === 0"
                @click="showImportPreview"
              >
                <el-icon><Check /></el-icon>
                确认入库 ({{ selectedQuestions.length }}题)
              </el-button>
              <span class="import-hint">
                已选择 {{ selectedQuestions.length }} 道题目入库
              </span>
            </div>
          </template>

          <!-- 空状态 -->
          <el-empty v-if="!result" description="请上传文件进行识别测试" />
        </el-card>
      </el-col>
    </el-row>

    <!-- 入库预览对话框 -->
    <el-dialog
      v-model="importDialogVisible"
      title="入库预览"
      width="700px"
      :close-on-click-modal="false"
    >
      <el-alert
        type="info"
        :closable="false"
        class="import-dialog-alert"
      >
        <template #title>
          即将入库 <strong>{{ selectedQuestions.length }}</strong> 道题目到题库
        </template>
      </el-alert>
      
      <el-table :data="selectedQuestions" max-height="400" stripe>
        <el-table-column prop="number" label="题号" width="60" />
        <el-table-column prop="question_type" label="类型" width="80">
          <template #default="{ row }">
            <el-tag size="small" :type="getQuestionTypeTag(row.question_type)">
              {{ getQuestionTypeLabel(row.question_type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="question_text" label="题干" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="preview-text">{{ row.question_text.substring(0, 50) }}{{ row.question_text.length > 50 ? '...' : '' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="answer" label="答案" width="100" show-overflow-tooltip />
      </el-table>

      <template #footer>
        <el-button @click="importDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="importing" @click="confirmImport">
          确认入库
        </el-button>
      </template>
    </el-dialog>

    <!-- 入库结果对话框 -->
    <el-dialog
      v-model="resultDialogVisible"
      title="入库结果"
      width="500px"
    >
      <el-result
        :icon="importResult?.success ? 'success' : 'error'"
        :title="importResult?.success ? '入库完成' : '入库失败'"
      >
        <template #sub-title>
          <div v-if="importResult?.success">
            成功入库 <strong>{{ importResult?.imported }}</strong> 道题目
            <span v-if="importResult?.failed > 0">
              ，失败 <strong>{{ importResult?.failed }}</strong> 道
            </span>
          </div>
          <div v-else>{{ importResult?.error }}</div>
        </template>
        <template #extra>
          <el-button type="primary" @click="closeResultDialog">确定</el-button>
        </template>
      </el-result>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { ElMessage } from 'element-plus'
import { UploadFilled, ZoomIn, Check, Delete } from '@element-plus/icons-vue'
import ocrDemoApi, { 
  type OCRPreviewResponse, 
  type OCRPaperPart,
  type QuestionImportItem,
  type QuestionImportResponse 
} from '@/api/ocrDemo'

const uploadRef = ref()
const loading = ref(false)
const result = ref<OCRPreviewResponse | null>(null)
const imagePreview = ref<string | null>(null)
const editableQuestions = ref<QuestionImportItem[]>([])
const selectedQuestions = ref<QuestionImportItem[]>([])
const importing = ref(false)
const importDialogVisible = ref(false)
const resultDialogVisible = ref(false)
const importResult = ref<QuestionImportResponse | null>(null)
const activeParts = ref<number[]>([])  // 展开的大题
const expandedQuestions = ref<Set<number>>(new Set())  // 展开子题的题目

const form = reactive({
  file: null as File | null,
  ocrProvider: 'aliyun',
  ocrApi: 'structured',
})

const importSettings = reactive({
  subject: '数学',
  grade: null as number | null,
  difficulty: 3,
})

const handleFileChange = (uploadFile: any) => {
  form.file = uploadFile.raw
  // 立即预览图片
  if (uploadFile.raw && uploadFile.raw.type.startsWith('image/')) {
    const reader = new FileReader()
    reader.onload = (e) => {
      imagePreview.value = e.target?.result as string
    }
    reader.readAsDataURL(uploadFile.raw)
  }
}

const handleExceed = () => {
  ElMessage.warning('只能上传一个文件')
}

const openImagePreview = () => {
  // el-image 会自动处理预览
}

const submitPreview = async () => {
  if (!form.file) return
  
  loading.value = true
  try {
    result.value = await ocrDemoApi.previewQuestions(
      form.file,
      form.ocrProvider,
      form.ocrApi
    )
    
    if (result.value.success) {
      // 转换为可编辑格式
      editableQuestions.value = result.value.questions.map(q => ({
        number: q.number,
        question_text: q.question_text,
        question_type: q.question_type,
        options: q.options || [],
        answer: q.answer || '',
        analysis: '',
        subject: importSettings.subject,
        grade: importSettings.grade,
        difficulty: importSettings.difficulty,
        formulas: q.formulas || [],
        image_regions: q.image_regions || [],
        has_geometry: q.has_geometry || false,
        selected: true,
        // 层级结构
        part_number: q.part_number || 0,
        part_title: q.part_title || '',
        sub_number: q.sub_number || 0,
      }))
      
      // 默认展开所有大题
      if (result.value.parts && result.value.parts.length > 0) {
        activeParts.value = result.value.parts.map(p => p.part_number)
      }
      
      // 设置图片预览
      if (result.value.image_preview) {
        imagePreview.value = result.value.image_preview
      }
      
      ElMessage.success(`识别成功，共 ${result.value.question_count} 道题目`)
    } else {
      ElMessage.error(result.value.error || '识别失败')
    }
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '识别失败')
  } finally {
    loading.value = false
  }
}

const handleSelectionChange = (selection: QuestionImportItem[]) => {
  selectedQuestions.value = selection
}

const selectAllQuestions = () => {
  editableQuestions.value.forEach(q => q.selected = true)
  selectedQuestions.value = [...editableQuestions.value]
}

const deselectAllQuestions = () => {
  editableQuestions.value.forEach(q => q.selected = false)
  selectedQuestions.value = []
}

const removeQuestion = (index: number) => {
  editableQuestions.value.splice(index, 1)
}

const showImportPreview = () => {
  // 收集所有选中的题目（包括子题）
  const allSelected: QuestionImportItem[] = []
  
  editableQuestions.value.forEach(q => {
    // 如果是大题（有子题），检查子题的选择状态
    if (q.sub_questions && q.sub_questions.length > 0) {
      q.sub_questions.forEach(sq => {
        if (sq.selected) {
          allSelected.push({
            number: sq.number,
            question_text: sq.question_text,
            question_type: sq.question_type,
            options: [],
            answer: sq.answer || '',
            analysis: '',
            subject: importSettings.subject,
            grade: importSettings.grade,
            difficulty: importSettings.difficulty,
            formulas: [],
            image_regions: [],
            has_geometry: false,
            selected: true,
            part_number: q.part_number,
            part_title: q.part_title,
            sub_number: sq.sub_number,
          })
        }
      })
    } else if (q.selected) {
      // 普通题目
      allSelected.push(q)
    }
  })
  
  if (allSelected.length === 0) {
    ElMessage.warning('请至少选择一道题目入库')
    return
  }
  
  selectedQuestions.value = allSelected
  importDialogVisible.value = true
}

const confirmImport = async () => {
  importing.value = true
  
  try {
    // 更新入库设置
    const questionsToImport = selectedQuestions.value.map(q => ({
      ...q,
      subject: importSettings.subject,
      grade: importSettings.grade,
      difficulty: importSettings.difficulty,
    }))
    
    const response = await ocrDemoApi.importQuestions(questionsToImport)
    importResult.value = response
    
    if (response.success) {
      importDialogVisible.value = false
      resultDialogVisible.value = true
    } else {
      ElMessage.error(response.error || '入库失败')
    }
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '入库失败')
  } finally {
    importing.value = false
  }
}

const closeResultDialog = () => {
  resultDialogVisible.value = false
  // 清空已入库的题目
  if (importResult.value?.success) {
    const importedNumbers = new Set(
      importResult.value.results
        .filter(r => r.success)
        .map(r => r.number)
    )
    editableQuestions.value = editableQuestions.value.filter(
      q => !importedNumbers.has(q.number)
    )
  }
}

const resetForm = () => {
  form.file = null
  form.ocrProvider = 'aliyun'
  form.ocrApi = 'structured'
  result.value = null
  imagePreview.value = null
  editableQuestions.value = []
  selectedQuestions.value = []
  uploadRef.value?.clearFiles()
}

const getQuestionTypeTag = (type: string): 'primary' | 'success' | 'info' | 'warning' | 'danger' | undefined => {
  const map: Record<string, 'primary' | 'success' | 'info' | 'warning' | 'danger'> = {
    choice: 'primary',
    fill_blank: 'success',
    short_answer: 'info',
    geometry: 'warning',
  }
  return map[type] || 'info'
}

const getQuestionTypeLabel = (type: string) => {
  const map: Record<string, string> = {
    choice: '选择题',
    fill_blank: '填空题',
    short_answer: '简答题',
    calculation: '计算题',
    geometry: '几何题',
  }
  return map[type] || type
}

// 层级结构相关方法
const getPartQuestions = (part: OCRPaperPart): QuestionImportItem[] => {
  // 从editableQuestions中获取该大题的题目
  return editableQuestions.value.filter(q => q.part_number === part.part_number)
}

const isPartSelected = (part: OCRPaperPart): boolean => {
  const partQuestions = getPartQuestions(part)
  return partQuestions.length > 0 && partQuestions.every(q => q.selected)
}

const isPartIndeterminate = (part: OCRPaperPart): boolean => {
  const partQuestions = getPartQuestions(part)
  const selectedCount = partQuestions.filter(q => q.selected).length
  return selectedCount > 0 && selectedCount < partQuestions.length
}

const togglePartSelection = (part: OCRPaperPart, selected: boolean) => {
  const partQuestions = getPartQuestions(part)
  partQuestions.forEach(q => {
    q.selected = selected
  })
  // 更新selectedQuestions
  selectedQuestions.value = editableQuestions.value.filter(q => q.selected)
}

// 切换子题展开/收起
const toggleSubQuestions = (question: QuestionImportItem) => {
  if (expandedQuestions.value.has(question.number)) {
    expandedQuestions.value.delete(question.number)
  } else {
    expandedQuestions.value.add(question.number)
  }
  // 强制触发响应式更新
  expandedQuestions.value = new Set(expandedQuestions.value)
}
</script>

<style scoped>
.question-import-demo {
  padding: 10px;
}

.upload-card {
  margin-bottom: 20px;
}

.upload-area {
  width: 100%;
  margin-bottom: 20px;
}

.upload-actions {
  display: flex;
  justify-content: center;
  gap: 10px;
}

.preview-card {
  margin-top: 20px;
}

.preview-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.preview-image {
  max-width: 100%;
  max-height: 300px;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
}

.result-card {
  min-height: 600px;
}

.result-header {
  display: flex;
  align-items: center;
  gap: 10px;
}

.process-time {
  color: #909399;
  font-size: 12px;
}

.error-alert {
  margin-bottom: 20px;
}

.stats-desc {
  margin-bottom: 20px;
}

.import-settings {
  margin-bottom: 10px;
}

.question-tags {
  margin-top: 5px;
  display: flex;
  gap: 5px;
}

.import-actions {
  margin-top: 20px;
  display: flex;
  align-items: center;
  gap: 20px;
  justify-content: center;
}

.import-hint {
  color: #909399;
  font-size: 14px;
}

.import-dialog-alert {
  margin-bottom: 20px;
}

.preview-text {
  font-size: 13px;
}

/* 层级结构样式 */
.hierarchy-view {
  margin-top: 10px;
}

.parts-collapse {
  border: 1px solid #e4e7ed;
  border-radius: 4px;
}

.part-title {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
}

.part-label {
  font-weight: 500;
  font-size: 14px;
}

.sub-questions {
  margin-top: 5px;
}

.sub-questions-list {
  margin-top: 10px;
  padding: 10px;
  background-color: #f5f7fa;
  border-radius: 4px;
  border-left: 3px solid var(--color-primary);
}

.sub-question-item {
  margin-bottom: 12px;
  padding: 8px;
  background-color: #fff;
  border-radius: 4px;
  border: 1px solid #e4e7ed;
}

.sub-question-item:last-child {
  margin-bottom: 0;
}

.sub-question-header {
  display: flex;
  align-items: center;
  margin-bottom: 8px;
}

.sub-question-input {
  margin-bottom: 8px;
}

.sub-question-answer {
  display: flex;
  align-items: center;
  gap: 8px;
}

.answer-label {
  font-size: 12px;
  color: #606266;
  white-space: nowrap;
}
</style>
