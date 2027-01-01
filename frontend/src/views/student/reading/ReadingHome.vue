<template>
  <div class="reading-home" v-loading="loading">
    <LearnHubHeader title="阅读闯关" description="读一本好书，闯一关测试，看看你掌握了多少">
      <template #icon>
        <el-icon><Reading /></el-icon>
      </template>
    </LearnHubHeader>

    <router-link :to="{ name: 'PictureBook' }" class="picture-book-entry">
      <el-icon><Reading /></el-icon> 绘本点读 · 紫悦丢失的书包
    </router-link>

    <div v-if="authStore.isAdmin" class="admin-actions">
      <el-button type="primary" plain size="small" @click="showUploadDialog">
        <el-icon><Upload /></el-icon> 导入书籍
      </el-button>
    </div>

    <div class="category-tabs">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        type="button"
        class="tab-item"
        :class="{ active: activeTab === tab.key }"
        @click="switchTab(tab.key)"
      >
        {{ tab.label }}
        <span class="tab-count">{{ tab.key === 'all' ? books.length : books.filter(b => b.category === tab.key).length }}</span>
      </button>
    </div>

    <div class="book-grid" v-if="filteredBooks.length">
      <button
        v-for="book in filteredBooks"
        :key="book.id"
        type="button"
        class="book-card"
        @click="openBook(book)"
      >
        <div class="book-cover" :class="`cover--${book.book_format || 'md'}`">
          <el-icon :size="26"><component :is="coverIcon(book)" /></el-icon>
        </div>
        <div class="book-info">
          <div class="book-title">
            {{ book.title.replace('（小学生版）', '') }}
            <span class="format-badge" :class="`format-${book.book_format || 'md'}`">
              {{ formatLabel(book.book_format || 'md') }}
            </span>
          </div>
          <div class="book-meta">
            <span>{{ formatWordCount(book.word_count) }}</span>
            <span v-if="book.toc?.length">{{ book.toc.length }} 章节</span>
          </div>
          <div class="book-mastery" v-if="book.mastery !== null">
            <el-progress
              :percentage="book.mastery"
              :stroke-width="8"
              :color="masteryColor(book.mastery)"
              :show-text="false"
            />
            <span class="mastery-label" :style="{ color: masteryColor(book.mastery) }">
              掌握度 {{ book.mastery }}%
            </span>
          </div>
          <div class="book-mastery empty" v-else>
            <span class="mastery-label">还没闯关，快来试试！</span>
          </div>
        </div>
      </button>
    </div>

    <el-empty v-else-if="!loading" description="这个分类下还没有书籍" />

    <el-dialog v-model="uploadDialogVisible" title="导入书籍" width="420px" :close-on-click-modal="false">
      <div class="upload-form">
        <el-form label-width="80px">
          <el-form-item label="分类">
            <el-radio-group v-model="uploadCategory">
              <el-radio-button value="curriculum">课内</el-radio-button>
              <el-radio-button value="extra">课外</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="学科">
            <el-select v-model="uploadSubject" style="width: 100%">
              <el-option label="语文" value="ZH" />
              <el-option label="数学" value="MA" />
              <el-option label="英语" value="EN" />
              <el-option label="历史" value="HI" />
            </el-select>
          </el-form-item>
          <el-form-item label="文件">
            <el-upload
              ref="uploadRef"
              :auto-upload="false"
              :limit="1"
              accept=".md,.txt,.epub,.pdf"
              :on-change="handleFileChange"
              :on-remove="handleFileRemove"
              drag
            >
              <el-icon class="el-icon--upload"><Upload /></el-icon>
              <div class="el-upload__text">拖拽文件到此处，或<em>点击选择</em></div>
              <template #tip>
                <div class="el-upload__tip">支持 MD / TXT / EPUB / PDF 格式</div>
              </template>
            </el-upload>
          </el-form-item>
        </el-form>
      </div>
      <template #footer>
        <el-button @click="uploadDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="uploading" :disabled="!selectedFile" @click="doUpload">上传</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, type Component } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Upload, Reading, Document, Notebook, Collection } from '@element-plus/icons-vue'
import { readingApi } from '@/api/reading'
import type { ReadingBookListItem } from '@/api/reading'
import { playClickSound } from '@/utils/soundEffects'
import { useAuthStore } from '@/store/auth'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'

const router = useRouter()
const authStore = useAuthStore()
const loading = ref(false)
const books = ref<ReadingBookListItem[]>([])
const activeTab = ref<'all' | 'curriculum' | 'extra'>('all')

const uploadDialogVisible = ref(false)
const uploading = ref(false)
const uploadCategory = ref('extra')
const uploadSubject = ref('ZH')
const selectedFile = ref<File | null>(null)
const uploadRef = ref()

function showUploadDialog() {
  playClickSound()
  uploadDialogVisible.value = true
  selectedFile.value = null
  uploadCategory.value = 'extra'
  uploadSubject.value = 'ZH'
}

function handleFileChange(file: any) {
  selectedFile.value = file.raw
}

function handleFileRemove() {
  selectedFile.value = null
}

async function doUpload() {
  if (!selectedFile.value) return
  uploading.value = true
  try {
    await readingApi.uploadBook(selectedFile.value, uploadCategory.value, uploadSubject.value)
    ElMessage.success('导入成功')
    uploadDialogVisible.value = false
    loadBooks()
  } catch (e: any) {
    console.error('上传失败', e)
    ElMessage.error(e?.response?.data?.detail || '上传失败，请稍后重试')
  } finally {
    uploading.value = false
  }
}

const tabs = [
  { key: 'all' as const, label: '全部' },
  { key: 'curriculum' as const, label: '课内' },
  { key: 'extra' as const, label: '课外' },
]

const filteredBooks = computed(() =>
  activeTab.value === 'all' ? books.value : books.value.filter(b => b.category === activeTab.value)
)

function switchTab(key: 'all' | 'curriculum' | 'extra') {
  playClickSound()
  activeTab.value = key
}

function coverIcon(book: ReadingBookListItem): Component {
  const format = book.book_format || 'md'
  if (format === 'pdf') return Document
  if (format === 'epub') return Collection
  if (/诗人|古诗词/.test(book.title)) return Notebook
  return Reading
}

function formatLabel(format: string) {
  const labels: Record<string, string> = { md: 'MD', epub: 'EPUB', txt: 'TXT', pdf: 'PDF' }
  return labels[format] || format.toUpperCase()
}

function formatWordCount(count: number) {
  if (count >= 10000) return `${(count / 10000).toFixed(1)}万字`
  return `${count}字`
}

function masteryColor(mastery: number) {
  if (mastery >= 85) return 'var(--color-success)'
  if (mastery >= 60) return 'var(--color-warning)'
  return 'var(--color-danger)'
}

function openBook(book: ReadingBookListItem) {
  playClickSound()
  router.push(`/student/reading/book/${book.id}`)
}

async function loadBooks() {
  loading.value = true
  try {
    books.value = await readingApi.getBooks()
  } catch (e) {
    console.error('加载书库失败', e)
    ElMessage.error('加载书库失败')
  } finally {
    loading.value = false
  }
}

onMounted(loadBooks)
</script>

<style scoped>
.picture-book-entry {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin: 8px 0 16px;
  padding: 10px 14px;
  border-radius: 10px;
  background: #f4ecfb;
  color: #52376b;
  text-decoration: none;
}

.reading-home {
  padding: 4px 0 16px;
  max-width: 960px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.admin-actions {
  display: flex;
  justify-content: flex-end;
}

.upload-form {
  padding: 0 10px;
}

.category-tabs {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.tab-item {
  min-height: var(--touch-target);
  padding: 0 16px;
  border-radius: var(--radius-full);
  background: var(--bg-muted);
  color: var(--text-secondary);
  border: 1px solid var(--border-light);
  cursor: pointer;
  font: inherit;
  font-size: 13px;
  transition: background var(--transition-fast), color var(--transition-fast), border-color var(--transition-fast);
}

.tab-item.active {
  background: var(--color-primary);
  border-color: var(--color-primary);
  color: var(--text-inverse);
}

.tab-count {
  margin-left: 4px;
  opacity: 0.75;
  font-size: 12px;
}

.book-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 12px;
}

.book-card {
  display: flex;
  gap: 12px;
  width: 100%;
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-xl);
  padding: 14px;
  box-shadow: var(--shadow-sm);
  cursor: pointer;
  text-align: left;
  font: inherit;
  color: inherit;
  transition: border-color var(--transition-fast), transform var(--transition-fast);
}

.book-card:hover {
  transform: translateY(-2px);
  border-color: color-mix(in srgb, var(--color-primary) 35%, var(--border-base));
}

.book-cover {
  flex-shrink: 0;
  width: 64px;
  height: 80px;
  border-radius: var(--radius-md);
  display: flex;
  align-items: center;
  justify-content: center;
  background: color-mix(in srgb, var(--color-primary) 12%, var(--bg-muted));
  color: var(--color-primary);
}

.cover--pdf {
  background: color-mix(in srgb, var(--color-danger) 12%, var(--bg-muted));
  color: var(--color-danger);
}

.cover--epub {
  background: color-mix(in srgb, var(--color-info) 12%, var(--bg-muted));
  color: var(--color-info);
}

.book-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.book-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  line-height: 1.4;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.format-badge {
  display: inline-block;
  font-size: 10px;
  font-weight: 500;
  padding: 1px 5px;
  border-radius: 4px;
  margin-left: 4px;
  vertical-align: middle;
  line-height: 1.4;
}

.format-md {
  background: color-mix(in srgb, var(--color-success) 14%, transparent);
  color: var(--color-success);
}

.format-epub {
  background: color-mix(in srgb, var(--color-info) 14%, transparent);
  color: var(--color-info);
}

.format-txt {
  background: color-mix(in srgb, var(--color-warning) 14%, transparent);
  color: var(--color-warning);
}

.format-pdf {
  background: color-mix(in srgb, var(--color-danger) 14%, transparent);
  color: var(--color-danger);
}

.book-meta {
  margin-top: 4px;
  font-size: 12px;
  color: var(--text-tertiary);
  display: flex;
  gap: 8px;
}

.book-mastery {
  margin-top: auto;
  padding-top: 8px;
}

.book-mastery.empty {
  padding-top: 12px;
}

.mastery-label {
  font-size: 12px;
  color: var(--text-tertiary);
}

@media (max-width: 600px) {
  .book-grid {
    grid-template-columns: 1fr;
  }
}
</style>
