<template>
  <div class="formula-recognition-demo">
    <el-row :gutter="20">
      <!-- 左侧：上传配置 -->
      <el-col :span="8">
        <el-card shadow="never" class="upload-card">
          <template #header>
            <span>上传公式图片</span>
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
              <div class="el-upload__tip">支持数学公式图片，输出LaTeX格式</div>
            </template>
          </el-upload>

          <div class="upload-actions">
            <el-button
              type="primary"
              :loading="loading"
              :disabled="!form.file"
              @click="submitPreview"
            >
              {{ loading ? '识别中...' : '识别公式' }}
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
            <el-descriptions :column="3" border class="stats-desc">
              <el-descriptions-item label="OCR服务商">{{ result.ocr_provider }}</el-descriptions-item>
              <el-descriptions-item label="置信度">
                {{ (result.confidence * 100).toFixed(1) }}%
              </el-descriptions-item>
              <el-descriptions-item label="处理时间">{{ result.process_time_ms }}ms</el-descriptions-item>
            </el-descriptions>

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

            <!-- LaTeX结果 -->
            <el-divider>LaTeX公式</el-divider>
            <div class="latex-result">
              <div class="latex-code">
                <code>{{ result.latex }}</code>
              </div>
              <el-button type="primary" size="small" @click="copyLatex">
                复制LaTeX
              </el-button>
            </div>

            <!-- 公式渲染预览 -->
            <el-divider>公式渲染预览</el-divider>
            <div class="formula-preview">
              <div v-if="renderedFormula" class="rendered-formula" v-html="renderedFormula"></div>
              <el-text v-else type="info">公式渲染需要安装KaTeX</el-text>
            </div>
          </template>

          <!-- 空状态 -->
          <el-empty v-if="!result" description="请上传公式图片进行识别测试" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import ocrDemoApi, { type FormulaPreviewResponse } from '@/api/ocrDemo'

const uploadRef = ref()
const loading = ref(false)
const result = ref<FormulaPreviewResponse | null>(null)

const form = reactive({
  file: null as File | null,
  ocrProvider: 'aliyun',
})

// 简单的LaTeX渲染（实际项目中建议使用KaTeX）
const renderedFormula = computed(() => {
  if (!result.value?.latex) return null
  
  // 这里只是简单展示，实际需要KaTeX库
  // 项目中可以安装: npm install katex
  return `<span style="font-size: 24px; font-family: 'Times New Roman', serif;">${result.value.latex}</span>`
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
    result.value = await ocrDemoApi.previewFormula(form.file, form.ocrProvider)
    
    if (result.value.success) {
      ElMessage.success('公式识别成功')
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
  uploadRef.value?.clearFiles()
}

const copyLatex = async () => {
  if (!result.value?.latex) return
  
  try {
    await navigator.clipboard.writeText(result.value.latex)
    ElMessage.success('LaTeX已复制到剪贴板')
  } catch {
    ElMessage.error('复制失败')
  }
}
</script>

<style scoped>
.formula-recognition-demo {
  padding: 10px;
}

.upload-card {
  height: 100%;
}

.upload-area {
  width: 100%;
  margin-bottom: 20px;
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

.stats-desc {
  margin-bottom: 20px;
}

.image-preview-section {
  margin-bottom: 20px;
}

.preview-image {
  max-width: 100%;
  max-height: 200px;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
}

.latex-result {
  display: flex;
  align-items: center;
  gap: 15px;
}

.latex-code {
  flex: 1;
  background: #f5f7fa;
  padding: 15px;
  border-radius: 4px;
  font-family: 'Courier New', monospace;
  font-size: 14px;
  overflow-x: auto;
}

.latex-code code {
  white-space: pre-wrap;
  word-break: break-all;
}

.formula-preview {
  background: #fafafa;
  padding: 30px;
  border-radius: 4px;
  text-align: center;
  min-height: 80px;
}

.rendered-formula {
  font-size: 24px;
}
</style>
