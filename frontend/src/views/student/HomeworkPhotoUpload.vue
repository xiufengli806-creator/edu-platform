<template>
  <div class="photo-upload">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>拍照上传作业</span>
        </div>
      </template>

      <div v-loading="loading" class="upload-area">
        <!-- 已上传照片预览 -->
        <div v-if="uploadedPhotos.length > 0" class="photo-preview-list">
          <div v-for="(photo, idx) in uploadedPhotos" :key="idx" class="photo-item">
            <img :src="getPhotoUrl(photo)" alt="照片{{ idx + 1 }}" />
            <span class="photo-label">第{{ idx + 1 }}页</span>
          </div>
        </div>

        <!-- 拍照/选择区域 -->
        <div class="capture-section">
          <label class="capture-btn">
            <el-icon :size="48"><Camera /></el-icon>
            <span>点击拍照或选择图片</span>
            <input
              type="file"
              accept="image/*"
              capture="environment"
              multiple
              style="display: none"
              @change="handleFileSelect"
            />
          </label>
        </div>

        <!-- 待上传预览 -->
        <div v-if="pendingFiles.length > 0" class="pending-preview">
          <div v-for="(file, idx) in pendingFiles" :key="idx" class="pending-item">
            <img :src="file.preview" alt="待上传" />
            <el-button
              type="danger"
              size="small"
              circle
              class="remove-btn"
              @click="removePending(idx)"
            >
              ×
            </el-button>
          </div>
        </div>

        <!-- 上传进度 -->
        <div v-if="uploading" class="upload-progress">
          <el-progress :percentage="uploadProgress" :stroke-width="10" />
          <p>正在上传...</p>
        </div>

        <!-- 操作按钮 -->
        <div class="action-bar">
          <el-button
            type="primary"
            size="large"
            :disabled="pendingFiles.length === 0"
            :loading="uploading"
            @click="uploadPhotos"
          >
            上传照片 ({{ pendingFiles.length }}张)
          </el-button>
          <el-button
            v-if="uploadedPhotos.length > 0"
            type="success"
            size="large"
            :loading="recognizing"
            @click="startOcr"
          >
            开始识别
          </el-button>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Camera } from '@element-plus/icons-vue'
import { homeworkApi } from '@/api/homework'

const router = useRouter()
const route = useRoute()
const submissionId = route.params.id as string

const loading = ref(false)
const uploading = ref(false)
const recognizing = ref(false)
const uploadProgress = ref(0)
const uploadedPhotos = ref<string[]>([])
const pendingFiles = ref<{ file: File; preview: string }[]>([])

function getPhotoUrl(path: string): string {
  if (path.startsWith('http')) return path
  return path
}

function handleFileSelect(event: Event) {
  const input = event.target as HTMLInputElement
  if (!input.files) return

  for (const file of Array.from(input.files)) {
    // Basic blur detection: check file size (very small files might be blank)
    if (file.size < 10000) {
      ElMessage.warning(`图片 "${file.name}" 太小，可能不清晰`)
      continue
    }
    const preview = URL.createObjectURL(file)
    pendingFiles.value.push({ file, preview })
  }
  // Reset input
  input.value = ''
}

function removePending(index: number) {
  URL.revokeObjectURL(pendingFiles.value[index].preview)
  pendingFiles.value.splice(index, 1)
}

async function uploadPhotos() {
  if (pendingFiles.value.length === 0) return

  uploading.value = true
  uploadProgress.value = 0

  try {
    const files = pendingFiles.value.map(p => p.file)
    const result = await homeworkApi.uploadPhotos(submissionId, files)
    uploadedPhotos.value = result.photo_urls || []
    pendingFiles.value.forEach(p => URL.revokeObjectURL(p.preview))
    pendingFiles.value = []
    ElMessage.success(`成功上传 ${files.length} 张照片`)
  } catch (e: any) {
    ElMessage.error('上传失败：' + (e?.response?.data?.detail || '未知错误'))
  } finally {
    uploading.value = false
    uploadProgress.value = 0
  }
}

async function startOcr() {
  recognizing.value = true
  try {
    await homeworkApi.recognizeOcr(submissionId)
    ElMessage.success('识别完成')
    router.push(`/student/homework/confirm/${submissionId}`)
  } catch (e: any) {
    ElMessage.error('识别失败：' + (e?.response?.data?.detail || '未知错误'))
  } finally {
    recognizing.value = false
  }
}

onMounted(async () => {
  // Load existing photos if any
  loading.value = true
  try {
    const detail = await homeworkApi.getPhotoSubmission(submissionId)
    if (detail.photo_urls) {
      uploadedPhotos.value = detail.photo_urls
    }
  } catch (e) {
    // Ignore, might be new submission
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.photo-upload {
  padding: 16px;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 12px;
}

.upload-area {
  min-height: 300px;
}

.photo-preview-list {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 20px;
}

.photo-item {
  position: relative;
  width: 100px;
  text-align: center;
}

.photo-item img {
  width: 100px;
  height: 100px;
  object-fit: cover;
  border-radius: 8px;
  border: 2px solid #e5e7eb;
}

.photo-label {
  font-size: 12px;
  color: #666;
  margin-top: 4px;
  display: block;
}

.capture-section {
  margin: 20px 0;
}

.capture-btn {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  width: 200px;
  height: 150px;
  border: 2px dashed #d1d5db;
  border-radius: 12px;
  cursor: pointer;
  color: #9ca3af;
  transition: all 0.2s;
}

.capture-btn:hover {
  border-color: var(--color-primary);
  color: var(--color-primary);
}

.capture-btn span {
  font-size: 13px;
}

.pending-preview {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 20px;
}

.pending-item {
  position: relative;
  width: 100px;
}

.pending-item img {
  width: 100px;
  height: 100px;
  object-fit: cover;
  border-radius: 8px;
  border: 2px solid var(--color-primary);
}

.remove-btn {
  position: absolute;
  top: -8px;
  right: -8px;
  width: 24px;
  height: 24px;
  font-size: 14px;
}

.upload-progress {
  margin: 20px 0;
  text-align: center;
}

.upload-progress p {
  color: #666;
  margin-top: 8px;
}

.action-bar {
  display: flex;
  gap: 12px;
  justify-content: center;
  margin-top: 20px;
}

@media (max-width: 768px) {
  .photo-upload {
    padding: 0;
  }
  .capture-btn {
    width: 100%;
  }
}
</style>
