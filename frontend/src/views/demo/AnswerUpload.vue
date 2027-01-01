<template>
  <div class="answer-upload">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>答题卡拍照上传（Demo）</span>
          <el-tag type="warning" size="small">测试功能</el-tag>
        </div>
      </template>

      <!-- 快速OCR测试 -->
      <el-collapse class="ocr-test-collapse">
        <el-collapse-item title="🔬 快速OCR测试（无需选择试卷）" name="test">
          <div class="ocr-test-section">
            <el-form :inline="true">
              <el-form-item label="API类型">
                <el-select v-model="ocrTestApiType" style="width: 150px">
                  <el-option label="整页识别" value="paper" />
                  <el-option label="结构化切题" value="structured" />
                  <el-option label="口算判题" value="oral" />
                  <el-option label="公式识别" value="formula" />
                </el-select>
              </el-form-item>
              <el-form-item label="OCR服务商">
                <el-select v-model="ocrTestProvider" style="width: 120px">
                  <el-option label="阿里云" value="aliyun" />
                  <el-option label="模拟" value="mock" />
                </el-select>
              </el-form-item>
              <el-form-item>
                <el-upload
                  :show-file-list="false"
                  :before-upload="(file: File) => { testOCR(file); return false }"
                  accept=".jpg,.jpeg,.png"
                >
                  <el-button type="success" :loading="ocrTestLoading">
                    {{ ocrTestLoading ? '识别中...' : '上传测试' }}
                  </el-button>
                </el-upload>
              </el-form-item>
            </el-form>

            <!-- OCR测试结果 -->
            <div v-if="ocrTestResult" class="ocr-test-result">
              <el-divider>识别结果</el-divider>
              <el-alert
                v-if="!ocrTestResult.success"
                :title="ocrTestResult.error || '识别失败'"
                type="error"
                show-icon
                :closable="false"
              />
              <template v-else>
                <!-- paper类型 -->
                <div v-if="ocrTestApiType === 'paper'">
                  <el-descriptions :column="3" border>
                    <el-descriptions-item label="图片尺寸">{{ ocrTestResult.width }} x {{ ocrTestResult.height }}</el-descriptions-item>
                    <el-descriptions-item label="文字块数量">{{ ocrTestResult.element_count }}</el-descriptions-item>
                  </el-descriptions>
                  <div class="result-content">
                    <strong>识别内容：</strong>
                    <pre>{{ ocrTestResult.content?.substring(0, 500) }}...</pre>
                  </div>
                </div>
                <!-- structured类型 -->
                <div v-else-if="ocrTestApiType === 'structured'">
                  <el-descriptions :column="1" border>
                    <el-descriptions-item label="识别题目数">{{ ocrTestResult.question_count }}</el-descriptions-item>
                  </el-descriptions>
                  <el-table :data="ocrTestResult.questions" stripe max-height="300">
                    <el-table-column prop="number" label="题号" width="80" />
                    <el-table-column prop="type" label="类型" width="100">
                      <template #default="{ row }">
                        <el-tag size="small">{{ row.type }}</el-tag>
                      </template>
                    </el-table-column>
                    <el-table-column prop="text" label="题干" show-overflow-tooltip />
                  </el-table>
                </div>
                <!-- oral类型 -->
                <div v-else-if="ocrTestApiType === 'oral'">
                  <el-descriptions :column="2" border>
                    <el-descriptions-item label="识别题目数">{{ ocrTestResult.question_count }}</el-descriptions-item>
                    <el-descriptions-item label="整体置信度">{{ ((ocrTestResult.overall_confidence || 0) * 100).toFixed(1) }}%</el-descriptions-item>
                  </el-descriptions>
                  <el-table :data="ocrTestResult.answers" stripe max-height="300">
                    <el-table-column prop="number" label="题号" width="80" />
                    <el-table-column prop="title" label="题目" show-overflow-tooltip />
                    <el-table-column prop="result" label="判题结果" width="100">
                      <template #default="{ row }">
                        <el-tag :type="row.result === 'right' ? 'success' : row.result === 'wrong' ? 'danger' : 'info'">
                          {{ row.result === 'right' ? '正确' : row.result === 'wrong' ? '错误' : '未知' }}
                        </el-tag>
                      </template>
                    </el-table-column>
                  </el-table>
                </div>
                <!-- formula类型 -->
                <div v-else-if="ocrTestApiType === 'formula'">
                  <el-descriptions :column="1" border>
                    <el-descriptions-item label="置信度">{{ ((ocrTestResult.confidence || 0) * 100).toFixed(1) }}%</el-descriptions-item>
                  </el-descriptions>
                  <div class="result-latex">
                    <strong>LaTeX公式：</strong>
                    <code>{{ ocrTestResult.latex }}</code>
                  </div>
                </div>
              </template>
            </div>
          </div>
        </el-collapse-item>
      </el-collapse>

      <el-divider>完整流程测试</el-divider>

      <el-steps :active="currentStep" finish-status="success" simple class="steps">
        <el-step title="选择试卷" />
        <el-step title="上传图片" />
        <el-step title="开始识别" />
        <el-step title="查看结果" />
      </el-steps>

      <!-- Step 1: 选择试卷 -->
      <div v-if="currentStep === 0" class="step-content">
        <el-form :model="form" label-width="100px">
          <el-form-item label="选择试卷" required>
            <el-select
              v-model="form.examId"
              placeholder="请选择试卷"
              style="width: 100%"
              :loading="examsLoading"
            >
              <el-option
                v-for="exam in exams"
                :key="exam.id"
                :label="`${exam.title} (${exam.subject}${exam.grade ? ` - ${exam.grade}年级` : ''})`"
                :value="exam.id"
              >
                <div style="display: flex; justify-content: space-between">
                  <span>{{ exam.title }}</span>
                  <el-tag size="small" type="info">{{ exam.question_count }}题</el-tag>
                </div>
              </el-option>
            </el-select>
          </el-form-item>

          <el-form-item label="OCR服务商">
            <el-radio-group v-model="form.ocrProvider">
              <el-radio
                v-for="provider in ocrProviders"
                :key="provider.provider"
                :value="provider.provider"
                :disabled="!provider.available"
              >
                {{ provider.name }}
                <el-tag v-if="!provider.available" size="small" type="danger">不可用</el-tag>
              </el-radio>
            </el-radio-group>
            <div v-if="selectedProvider" class="provider-desc">
              {{ selectedProvider.description }}
            </div>
          </el-form-item>
        </el-form>

        <div class="step-actions">
          <el-button type="primary" :disabled="!form.examId" @click="currentStep = 1">
            下一步
          </el-button>
        </div>
      </div>

      <!-- Step 2: 上传图片 -->
      <div v-if="currentStep === 1" class="step-content">
        <el-upload
          ref="uploadRef"
          class="upload-area"
          drag
          :auto-upload="false"
          :limit="1"
          accept=".jpg,.jpeg,.png"
          :on-change="handleFileChange"
          :on-exceed="handleExceed"
        >
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div class="el-upload__text">
            将答题卡图片拖到此处，或 <em>点击上传</em>
          </div>
          <template #tip>
            <div class="el-upload__tip">
              支持 JPG、PNG 格式，建议图片清晰、光线充足
            </div>
          </template>
        </el-upload>

        <!-- 图片预览 -->
        <div v-if="previewUrl" class="preview-container">
          <el-divider>图片预览</el-divider>
          <el-image
            :src="previewUrl"
            fit="contain"
            style="max-height: 400px"
          />
        </div>

        <div class="step-actions">
          <el-button @click="currentStep = 0">上一步</el-button>
          <el-button type="primary" :disabled="!selectedFile" @click="uploadAndRecognize" :loading="uploading">
            上传并识别
          </el-button>
        </div>
      </div>

      <!-- Step 3: 识别中 -->
      <div v-if="currentStep === 2" class="step-content processing">
        <el-icon class="processing-icon" :size="60"><Loading /></el-icon>
        <p class="processing-text">正在识别中，请稍候...</p>
        <el-progress :percentage="progress" :status="progressStatus" />
        <p class="processing-tip">OCR识别 + 答案对比中</p>
      </div>

      <!-- Step 4: 结果 -->
      <div v-if="currentStep === 3" class="step-content">
        <div v-if="answerSheet?.status === 'completed'" class="result-success">
          <el-result icon="success" title="识别完成" :sub-title="`得分：${scoringResult?.total_score || 0} 分`">
            <template #extra>
              <el-descriptions :column="4" border>
                <el-descriptions-item label="总题数">{{ scoringResult?.total_questions }}</el-descriptions-item>
                <el-descriptions-item label="正确数">
                  <el-tag type="success">{{ scoringResult?.correct_count }}</el-tag>
                </el-descriptions-item>
                <el-descriptions-item label="错误数">
                  <el-tag type="danger">{{ scoringResult?.wrong_count }}</el-tag>
                </el-descriptions-item>
                <el-descriptions-item label="正确率">
                  <el-tag :type="getAccuracyTagType(scoringResult?.accuracy || 0)">
                    {{ scoringResult?.accuracy }}%
                  </el-tag>
                </el-descriptions-item>
              </el-descriptions>

              <el-divider>答题详情</el-divider>

              <el-table :data="scoringResult?.items" stripe>
                <el-table-column prop="question_number" label="题号" width="80" />
                <el-table-column prop="student_answer" label="学生答案" width="120">
                  <template #default="{ row }">
                    <el-tag :type="row.is_correct ? 'success' : 'danger'">
                      {{ row.student_answer || '未识别' }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="correct_answer" label="正确答案" width="120">
                  <template #default="{ row }">
                    <el-tag type="info">{{ row.correct_answer }}</el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="is_correct" label="结果" width="100">
                  <template #default="{ row }">
                    <el-icon v-if="row.is_correct" color="#67c23a" :size="20"><CircleCheckFilled /></el-icon>
                    <el-icon v-else color="#f56c6c" :size="20"><CircleCloseFilled /></el-icon>
                  </template>
                </el-table-column>
                <el-table-column prop="score" label="得分" width="100">
                  <template #default="{ row }">
                    {{ row.score }} / {{ row.max_score }}
                  </template>
                </el-table-column>
                <el-table-column prop="ocr_confidence" label="识别置信度">
                  <template #default="{ row }">
                    <el-progress
                      :percentage="(row.ocr_confidence || 0) * 100"
                      :stroke-width="10"
                      :format="(p: number) => p.toFixed(0) + '%'"
                    />
                  </template>
                </el-table-column>
              </el-table>
            </template>
          </el-result>
        </div>

        <div v-else-if="answerSheet?.status === 'failed'" class="result-failed">
          <el-result icon="error" title="识别失败" :sub-title="answerSheet?.error_message || ''">
            <template #extra>
              <el-button type="primary" @click="resetAndRetry">重新上传</el-button>
            </template>
          </el-result>
        </div>

        <div class="step-actions">
          <el-button type="primary" @click="resetAndRetry">继续测试</el-button>
          <el-button @click="goToList">查看历史记录</el-button>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { UploadFilled, Loading, CircleCheckFilled, CircleCloseFilled } from '@element-plus/icons-vue'
import demoAnswerApi, { type ExamInfo, type OCRProvider, type AnswerSheet, type ScoringResult, type OCRTestResult } from '@/api/demoAnswer'

const router = useRouter()

// Data
const currentStep = ref(0)
const exams = ref<ExamInfo[]>([])
const examsLoading = ref(false)
const ocrProviders = ref<OCRProvider[]>([])
const selectedFile = ref<File | null>(null)
const previewUrl = ref<string>('')
const uploading = ref(false)
const progress = ref(0)
const progressStatus = ref<'success' | 'exception' | 'warning' | ''>('')
const answerSheet = ref<AnswerSheet | null>(null)
const scoringResult = ref<ScoringResult | null>(null)

// OCR Test
const ocrTestApiType = ref('structured')
const ocrTestProvider = ref('aliyun')
const ocrTestLoading = ref(false)
const ocrTestResult = ref<OCRTestResult | null>(null)

// Form
const form = reactive({
  examId: '',
  ocrProvider: 'aliyun',
})

// Computed
const selectedProvider = computed(() => {
  return ocrProviders.value.find(p => p.provider === form.ocrProvider)
})

// Methods
const loadExams = async () => {
  examsLoading.value = true
  try {
    const res = await demoAnswerApi.getExams()
    exams.value = res.items
  } catch (error) {
    console.error('Failed to load exams:', error)
    ElMessage.error('加载试卷列表失败')
  } finally {
    examsLoading.value = false
  }
}

const loadOCRProviders = async () => {
  try {
    const res = await demoAnswerApi.getOCRProviders()
    ocrProviders.value = res.providers
  } catch (error) {
    console.error('Failed to load OCR providers:', error)
  }
}

const handleFileChange = (uploadFile: any) => {
  selectedFile.value = uploadFile.raw
  previewUrl.value = URL.createObjectURL(uploadFile.raw)
}

const handleExceed = () => {
  ElMessage.warning('只能上传一张图片')
}

const uploadAndRecognize = async () => {
  if (!selectedFile.value || !form.examId) return

  uploading.value = true
  currentStep.value = 2
  progress.value = 10
  progressStatus.value = ''

  try {
    // 1. 上传图片
    progress.value = 30
    answerSheet.value = await demoAnswerApi.uploadAnswerSheet(
      selectedFile.value,
      form.examId,
      form.ocrProvider
    )

    // 2. 开始识别
    progress.value = 50
    answerSheet.value = await demoAnswerApi.recognizeAnswerSheet(answerSheet.value.id)

    // 3. 轮询等待结果
    progress.value = 70
    await pollForResult()

    // 4. 获取得分结果
    progress.value = 90
    if (answerSheet.value.status === 'completed') {
      scoringResult.value = await demoAnswerApi.getScoringResult(answerSheet.value.id)
    }

    progress.value = 100
    progressStatus.value = answerSheet.value.status === 'completed' ? 'success' : 'exception'
    currentStep.value = 3

  } catch (error: any) {
    console.error('Upload/recognize failed:', error)
    ElMessage.error(error.response?.data?.message || '上传识别失败')
    progressStatus.value = 'exception'
    currentStep.value = 3
  } finally {
    uploading.value = false
  }
}

const pollForResult = async () => {
  const maxAttempts = 30
  const interval = 1000

  for (let i = 0; i < maxAttempts; i++) {
    await new Promise(resolve => setTimeout(resolve, interval))

    if (answerSheet.value) {
      answerSheet.value = await demoAnswerApi.getAnswerSheet(answerSheet.value.id)

      if (answerSheet.value.status === 'completed' || answerSheet.value.status === 'failed') {
        return
      }
    }
  }

  throw new Error('识别超时')
}

const getAccuracyTagType = (accuracy: number): 'success' | 'warning' | 'danger' => {
  if (accuracy >= 80) return 'success'
  if (accuracy >= 60) return 'warning'
  return 'danger'
}

const resetAndRetry = () => {
  currentStep.value = 0
  selectedFile.value = null
  previewUrl.value = ''
  answerSheet.value = null
  scoringResult.value = null
  progress.value = 0
  progressStatus.value = ''
}

const goToList = () => {
  router.push('/demo/answer-list')
}

// OCR Test Methods
const testOCR = async (file: File) => {
  ocrTestLoading.value = true
  ocrTestResult.value = null
  try {
    ocrTestResult.value = await demoAnswerApi.testOCR(file, ocrTestApiType.value, ocrTestProvider.value)
    if (ocrTestResult.value.success) {
      ElMessage.success('识别成功！')
    } else {
      ElMessage.error(ocrTestResult.value.error || '识别失败')
    }
  } catch (error: any) {
    console.error('OCR test failed:', error)
    ElMessage.error(error.response?.data?.message || 'OCR测试失败')
  } finally {
    ocrTestLoading.value = false
  }
}

// Lifecycle
onMounted(() => {
  loadExams()
  loadOCRProviders()
})
</script>

<style scoped>
.answer-upload {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.steps {
  margin-bottom: 30px;
}

.step-content {
  padding: 20px 0;
  min-height: 300px;
}

.provider-desc {
  font-size: 12px;
  color: #909399;
  margin-top: 5px;
}

.step-actions {
  margin-top: 30px;
  text-align: center;
}

.upload-area {
  width: 100%;
}

.preview-container {
  margin-top: 20px;
  text-align: center;
}

.processing {
  text-align: center;
  padding: 60px 0;
}

.processing-icon {
  color: var(--color-primary);
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

.processing-text {
  font-size: 18px;
  color: #303133;
  margin-top: 20px;
}

.processing-tip {
  font-size: 14px;
  color: #909399;
  margin-top: 10px;
}

.result-success,
.result-failed {
  text-align: left;
}

.ocr-test-collapse {
  margin-bottom: 20px;
}

.ocr-test-section {
  padding: 10px 0;
}

.ocr-test-result {
  margin-top: 15px;
}

.result-content pre {
  background: #f5f7fa;
  padding: 10px;
  border-radius: 4px;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 200px;
  overflow-y: auto;
}

.result-latex code {
  display: block;
  background: #f5f7fa;
  padding: 15px;
  border-radius: 4px;
  font-size: 16px;
  margin-top: 10px;
}
</style>
