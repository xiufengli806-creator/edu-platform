<template>
  <div class="answer-grading-demo">
    <el-row :gutter="20">
      <!-- 左侧：上传配置 -->
      <el-col :span="8">
        <el-card shadow="never" class="upload-card">
          <template #header>
            <span>上传答题卡图片</span>
          </template>
          
          <el-form label-width="100px" size="default">
            <el-form-item label="OCR服务商">
              <el-radio-group v-model="form.ocrProvider">
                <el-radio value="aliyun">阿里云</el-radio>
                <el-radio value="mock">模拟</el-radio>
              </el-radio-group>
            </el-form-item>

            <el-form-item label="支持格式">
              <el-tag size="small">仅图片（JPG/PNG）</el-tag>
            </el-form-item>
          </el-form>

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
            <div class="el-upload__text">拖拽图片到此处，或 <em>点击上传</em></div>
            <template #tip>
              <div class="el-upload__tip">支持 JPG、PNG 格式（手写体+印刷体）</div>
            </template>
          </el-upload>

          <!-- 正确答案输入 -->
          <el-divider>正确答案</el-divider>
          <el-input
            v-model="correctAnswersText"
            type="textarea"
            :rows="3"
            placeholder="输入正确答案，每行一个，如：&#10;A&#10;B&#10;C&#10;D"
          />
          <div class="answer-tip">每行一个答案，用于对比识别结果</div>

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
      </el-col>

      <!-- 右侧：识别结果 -->
      <el-col :span="16">
        <el-card shadow="never" class="result-card">
          <template #header>
            <div class="result-header">
              <span>批改结果</span>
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
            <!-- 得分统计 -->
            <el-row :gutter="20" class="score-stats">
              <el-col :span="6">
                <el-statistic title="总题数" :value="result.answer_count" />
              </el-col>
              <el-col :span="6">
                <el-statistic title="正确数" :value="result.correct_count">
                  <template #suffix>
                    <el-icon color="#67c23a"><CircleCheckFilled /></el-icon>
                  </template>
                </el-statistic>
              </el-col>
              <el-col :span="6">
                <el-statistic title="错误数" :value="result.wrong_count">
                  <template #suffix>
                    <el-icon color="#f56c6c"><CircleCloseFilled /></el-icon>
                  </template>
                </el-statistic>
              </el-col>
              <el-col :span="6">
                <el-statistic title="正确率" :value="result.accuracy" suffix="%" />
              </el-col>
            </el-row>

            <!-- 图片预览 -->
            <div v-if="result.image_preview" class="image-preview-section">
              <el-divider>原图预览</el-divider>
              <el-image
                :src="result.image_preview"
                fit="contain"
                class="preview-image"
                :preview-src-list="[result.image_preview]"
              />
            </div>

            <!-- 答题详情 -->
            <el-divider>答题详情</el-divider>
            <el-table :data="result.answers" stripe max-height="350">
              <el-table-column prop="question_number" label="题号" width="80" />
              <el-table-column prop="student_answer" label="学生答案" width="120">
                <template #default="{ row }">
                  <el-tag :type="row.is_correct ? 'success' : row.is_correct === false ? 'danger' : 'info'">
                    {{ row.student_answer || '未识别' }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="correct_answer" label="正确答案" width="120">
                <template #default="{ row }">
                  <el-tag type="primary">{{ row.correct_answer || '-' }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="is_correct" label="结果" width="100">
                <template #default="{ row }">
                  <el-icon v-if="row.is_correct === true" color="#67c23a" :size="20"><CircleCheckFilled /></el-icon>
                  <el-icon v-else-if="row.is_correct === false" color="#f56c6c" :size="20"><CircleCloseFilled /></el-icon>
                  <span v-else class="text-muted">-</span>
                </template>
              </el-table-column>
              <el-table-column prop="confidence" label="置信度">
                <template #default="{ row }">
                  <el-progress
                    :percentage="row.confidence * 100"
                    :stroke-width="10"
                    :format="(p: number) => p.toFixed(0) + '%'"
                  />
                </template>
              </el-table-column>
            </el-table>
          </template>

          <!-- 空状态 -->
          <el-empty v-if="!result" description="请上传答题卡图片进行批改测试" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { UploadFilled, CircleCheckFilled, CircleCloseFilled } from '@element-plus/icons-vue'
import ocrDemoApi, { type AnswerPreviewResponse } from '@/api/ocrDemo'

const uploadRef = ref()
const loading = ref(false)
const result = ref<AnswerPreviewResponse | null>(null)
const correctAnswersText = ref('')

const form = reactive({
  file: null as File | null,
  ocrProvider: 'aliyun',
})

const correctAnswers = computed(() => {
  return correctAnswersText.value
    .split('\n')
    .map(s => s.trim())
    .filter(s => s.length > 0)
})

const handleFileChange = (uploadFile: any) => {
  form.file = uploadFile.raw
}

const handleExceed = () => {
  ElMessage.warning('只能上传一张图片')
}

const submitPreview = async () => {
  if (!form.file) return
  
  loading.value = true
  try {
    result.value = await ocrDemoApi.previewAnswers(
      form.file,
      correctAnswers.value,
      form.ocrProvider
    )
    
    if (result.value.success) {
      ElMessage.success(`识别成功，正确率 ${result.value.accuracy}%`)
    } else {
      ElMessage.error(result.value.error || '识别失败')
    }
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '识别失败')
  } finally {
    loading.value = false
  }
}

const resetForm = () => {
  form.file = null
  form.ocrProvider = 'aliyun'
  result.value = null
  correctAnswersText.value = ''
  uploadRef.value?.clearFiles()
}
</script>

<style scoped>
.answer-grading-demo {
  padding: 10px;
}

.upload-card {
  height: 100%;
}

.upload-area {
  width: 100%;
  margin-bottom: 15px;
}

.answer-tip {
  font-size: 12px;
  color: #909399;
  margin-top: 5px;
}

.upload-actions {
  display: flex;
  justify-content: center;
  gap: 10px;
  margin-top: 20px;
}

.result-card {
  height: 100%;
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

.score-stats {
  margin-bottom: 20px;
  text-align: center;
}

.image-preview-section {
  margin-bottom: 20px;
}

.preview-image {
  max-width: 100%;
  max-height: 250px;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
}

.text-muted {
  color: #909399;
}
</style>
