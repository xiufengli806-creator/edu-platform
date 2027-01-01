<template>
  <div class="paper-upload">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>上传试卷照片</span>
          <span></span>
        </div>
      </template>

      <!-- 上传表单 -->
      <div v-if="!uploadSuccess" class="upload-form">
        <el-form label-width="80px">
          <el-form-item label="试卷标题">
            <el-input v-model="title" placeholder="可选，如：期末测试卷" />
          </el-form-item>
          <el-form-item label="学科">
            <el-select v-model="subject" placeholder="选择学科" clearable>
              <el-option label="数学" value="MA" />
              <el-option label="语文" value="ZH" />
              <el-option label="英语" value="EN" />
            </el-select>
          </el-form-item>
          <el-form-item label="年级">
            <el-select v-model="grade" placeholder="选择年级" clearable>
              <el-option v-for="g in 6" :key="g" :label="`${g}年级`" :value="g" />
            </el-select>
          </el-form-item>
        </el-form>

        <!-- 照片上传 -->
        <div class="upload-area">
          <el-upload
            v-model:file-list="fileList"
            list-type="picture-card"
            accept="image/*"
            :auto-upload="false"
            :limit="10"
            :on-exceed="() => ElMessage.warning('最多上传10张照片')"
          >
            <el-icon><Plus /></el-icon>
          </el-upload>
          <p class="upload-tip">支持拍照或从相册选择，最多10张</p>
        </div>

        <div class="submit-area">
          <el-button
            type="primary"
            size="large"
            :loading="uploading"
            :disabled="fileList.length === 0"
            @click="handleUpload"
          >
            {{ uploading ? '上传中...' : '上传试卷' }}
          </el-button>
        </div>
      </div>

      <!-- 上传成功 -->
      <div v-else class="upload-success">
        <el-result icon="success" title="上传成功">
          <template #sub-title>
            <p>试卷照片已上传，等待老师处理</p>
            <p>提交ID：{{ submissionId }}</p>
          </template>
          <template #extra>
            <el-button type="primary" @click="resetForm">继续上传</el-button>
            <el-button @click="router.push('/student/homework')">返回列表</el-button>
          </template>
        </el-result>
      </div>
    </el-card>

    <!-- 我的上传历史 -->
    <el-card class="history-card" v-if="!uploadSuccess">
      <template #header>
        <span>我的上传记录</span>
      </template>
      <div v-loading="historyLoading" class="history-list">
        <div
          v-for="paper in myPapers"
          :key="paper.id"
          class="history-item"
        >
          <div class="item-top">
            <span class="item-title">{{ paper.title || '未命名试卷' }}</span>
            <el-tag :type="getStatusType(paper.ai_review_status)" size="small">
              {{ getStatusText(paper.ai_review_status) }}
            </el-tag>
          </div>
          <div class="item-meta">
            <span>{{ formatTime(paper.created_at) }}</span>
            <span v-if="paper.subject">{{ getSubjectName(paper.subject) }}</span>
            <span v-if="paper.import_status === 'completed'" class="imported-tag">已入库</span>
          </div>
          <div class="item-photos" v-if="paper.photo_urls?.length">
            <el-image
              v-for="(url, idx) in paper.photo_urls.slice(0, 3)"
              :key="idx"
              :src="url"
              fit="cover"
              class="photo-thumb"
              :preview-src-list="paper.photo_urls"
            />
            <span v-if="paper.photo_urls.length > 3" class="more-photos">+{{ paper.photo_urls.length - 3 }}</span>
          </div>
        </div>
        <el-empty v-if="!historyLoading && myPapers.length === 0" description="暂无上传记录" />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import type { UploadUserFile } from 'element-plus'
import { paperApi, type PaperSubmission } from '@/api/paperSubmission'

const router = useRouter()
const title = ref('')
const subject = ref('')
const grade = ref<number | undefined>(undefined)
const fileList = ref<UploadUserFile[]>([])
const uploading = ref(false)
const uploadSuccess = ref(false)
const submissionId = ref('')
const historyLoading = ref(false)
const myPapers = ref<PaperSubmission[]>([])

function getStatusType(status: string): 'info' | 'warning' | 'success' | 'danger' {
  const map: Record<string, 'info' | 'warning' | 'success' | 'danger'> = {
    pending: 'info',
    processing: 'warning',
    reviewed: 'success',
    completed: 'success',
  }
  return map[status] || 'info'
}

function getStatusText(status: string): string {
  const map: Record<string, string> = {
    pending: '待处理',
    processing: '处理中',
    reviewed: '待校对',
    completed: '已完成',
  }
  return map[status] || status
}

function getSubjectName(code: string): string {
  const map: Record<string, string> = { MA: '数学', ZH: '语文', EN: '英语' }
  return map[code] || code
}

function formatTime(time: string | null): string {
  if (!time) return ''
  return new Date(time).toLocaleString('zh-CN', {
    year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
  })
}

async function handleUpload() {
  if (fileList.value.length === 0) {
    ElMessage.warning('请至少选择一张照片')
    return
  }

  uploading.value = true
  try {
    const files = fileList.value.map((f) => f.raw!).filter(Boolean)
    const result = await paperApi.uploadPaper(
      files,
      title.value || undefined,
      subject.value || undefined,
      grade.value,
    )
    submissionId.value = result.paper_submission_id
    uploadSuccess.value = true
    ElMessage.success('上传成功')
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '上传失败')
  } finally {
    uploading.value = false
  }
}

function resetForm() {
  title.value = ''
  subject.value = ''
  grade.value = undefined
  fileList.value = []
  uploadSuccess.value = false
  submissionId.value = ''
}

async function loadHistory() {
  historyLoading.value = true
  try {
    const res = await paperApi.getMyPapers(1, 20)
    myPapers.value = res.items
  } catch (e) {
    // silent
  } finally {
    historyLoading.value = false
  }
}

onMounted(() => {
  loadHistory()
})
</script>

<style scoped>
.paper-upload {
  padding: 16px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.upload-form {
  max-width: 600px;
  margin: 0 auto;
}

.upload-area {
  text-align: center;
  margin: 20px 0;
}

.upload-tip {
  color: #999;
  font-size: 13px;
  margin-top: 8px;
}

.submit-area {
  text-align: center;
  margin-top: 24px;
}

.upload-success {
  padding: 20px 0;
}

.history-card {
  margin-top: 16px;
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.history-item {
  background: #f8fafc;
  border-radius: 10px;
  padding: 12px;
  border: 1px solid #e5e7eb;
}

.item-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
}

.item-title {
  font-weight: 600;
  font-size: 14px;
}

.item-meta {
  display: flex;
  gap: 12px;
  font-size: 12px;
  color: #9ca3af;
  margin-bottom: 8px;
}

.imported-tag {
  color: #10b981;
  font-weight: 600;
}

.item-photos {
  display: flex;
  gap: 6px;
  align-items: center;
}

.photo-thumb {
  width: 50px;
  height: 50px;
  border-radius: 6px;
}

.more-photos {
  font-size: 12px;
  color: #9ca3af;
}

@media (max-width: 768px) {
  .paper-upload {
    padding: 0;
  }
}
</style>
