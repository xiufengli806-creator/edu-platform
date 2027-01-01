<template>
  <div class="ai-assistant">
    <PageHeader title="智能内容处理助手" description="用自然语言命令整理文档、网页与文本内容">
      <template #actions>
        <el-tag type="success" size="small">AI 驱动</el-tag>
      </template>
    </PageHeader>

    <PanelCard>
      <el-tabs v-model="activeTab" class="main-tabs" @tab-change="onTabChange">
        <!-- Tab 1: 智能处理 -->
        <el-tab-pane label="智能处理" name="process">
          <div class="process-section">
            <!-- 命令输入区 -->
            <div class="input-section">
              <div class="section-label">
                <span>需求命令</span>
              </div>
              <el-input
                v-model="command"
                type="textarea"
                :rows="4"
                placeholder="输入您的需求，例如：&#10;- 整理这些文档中的英文词汇&#10;- 输出中国历史脉络表，包含朝代、时间、事件、人物&#10;- 梳理李白生平，按时间线输出代表诗作&#10;- 总结这些内容的核心要点"
                class="command-input"
              />
            </div>

            <!-- 数据源区域 -->
            <div class="data-source-section">
              <div class="section-label">
                <span>数据源</span>
                <span class="label-hint">（可选一个或多个）</span>
              </div>

              <!-- 数据源选项卡 -->
              <div class="source-options">
                <!-- 上传文档 -->
                <div class="source-card" :class="{ active: hasUploadedFile }">
                  <div class="source-header">
                    <el-checkbox v-model="enableUpload" disabled />
                    <span class="source-title">上传文档</span>
                  </div>
                  <el-upload
                    ref="uploadRef"
                    class="upload-area"
                    drag
                    :auto-upload="false"
                    :show-file-list="false"
                    :limit="1"
                    accept=".docx,.doc,.txt,.md,.pdf"
                    :on-change="handleFileChange"
                  >
                    <div class="upload-content">
                      <el-icon class="upload-icon"><UploadFilled /></el-icon>
                      <div class="upload-text">
                        <span>拖拽文件到此处，或</span>
                        <em>点击上传</em>
                      </div>
                      <div class="upload-tip">支持 .docx, .doc, .txt, .md, .pdf</div>
                    </div>
                  </el-upload>
                  <div v-if="uploadedFileName" class="uploaded-info">
                    <el-tag type="success" closable @close="clearUploadedFile">
                      {{ uploadedFileName }} ({{ uploadedCharCount }} 字)
                    </el-tag>
                  </div>
                </div>

                <!-- AI智能搜索 -->
                <div class="source-card" :class="{ active: enableSmartSearch }">
                  <div class="source-header">
                    <el-switch v-model="enableSmartSearch" />
                    <span class="source-title">AI 智能搜索</span>
                  </div>
                  <div class="smart-search-content">
                    <p class="search-desc">
                      开启后，AI将自动分析您的需求，判断是否需要搜索网络信息，并整合搜索结果作为补充数据源。
                    </p>
                    <div v-if="enableSmartSearch" class="search-hint">
                      <el-icon><InfoFilled /></el-icon>
                      <span>AI会自动提取关键词并搜索相关内容</span>
                    </div>
                  </div>
                </div>

                <!-- 直接输入 -->
                <div class="source-card" :class="{ active: directInput.length > 0 }">
                  <div class="source-header">
                    <el-checkbox v-model="enableDirectInput" disabled />
                    <span class="source-title">直接输入内容</span>
                  </div>
                  <el-input
                    v-model="directInput"
                    type="textarea"
                    :rows="4"
                    placeholder="可直接粘贴或输入文本内容..."
                    class="direct-input"
                  />
                  <div v-if="directInput.length > 0" class="input-count">
                    已输入 {{ directInput.length }} 字
                  </div>
                </div>
              </div>
            </div>

            <!-- 操作按钮 -->
            <div class="action-buttons">
              <el-button 
                type="primary" 
                size="large" 
                @click="handleProcess" 
                :loading="processing"
                :disabled="!canProcess"
              >
                <el-icon v-if="!processing"><Promotion /></el-icon>
                {{ processing ? '处理中...' : '开始处理' }}
              </el-button>
              <el-button size="large" @click="handleClear">
                <el-icon><RefreshLeft /></el-icon>
                清空
              </el-button>
            </div>
          </div>
        </el-tab-pane>

        <!-- Tab 2: 历史任务 -->
        <el-tab-pane label="历史任务" name="history">
          <div class="history-section">
            <el-table :data="historyTasks" v-loading="loadingHistory" stripe>
              <el-table-column prop="command" label="命令" min-width="200" show-overflow-tooltip />
              <el-table-column prop="task_type" label="类型" width="120">
                <template #default="{ row }">
                  <el-tag size="small">{{ getTaskTypeLabel(row.task_type) }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="status" label="状态" width="100">
                <template #default="{ row }">
                  <el-tag :type="getStatusType(row.status) || 'info'" size="small">
                    {{ getStatusLabel(row.status) }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="created_at" label="创建时间" width="180">
                <template #default="{ row }">
                  {{ formatTime(row.created_at) }}
                </template>
              </el-table-column>
              <el-table-column label="操作" width="120">
                <template #default="{ row }">
                  <el-button type="primary" text size="small" @click="viewTaskResult(row)">
                    查看
                  </el-button>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </el-tab-pane>
      </el-tabs>
    </PanelCard>

    <!-- 结果预览弹窗 -->
    <el-dialog 
      v-model="showResultDialog" 
      title="处理结果" 
      width="85%" 
      top="3vh"
      :close-on-click-modal="false"
    >
      <div class="result-container">
        <!-- 结果工具栏 -->
        <div class="result-toolbar">
          <div class="toolbar-left">
            <el-tag type="success" v-if="resultSources.length">
              <el-icon><Collection /></el-icon>
              数据源：{{ resultSources.join('、') }}
            </el-tag>
          </div>
          <div class="toolbar-right">
            <el-button type="primary" @click="handleExport('word')">
              <el-icon><Document /></el-icon>
              导出 Word
            </el-button>
            <el-button @click="handleExport('pdf')">
              <el-icon><Document /></el-icon>
              导出 PDF
            </el-button>
            <el-button @click="copyResult">
              <el-icon><CopyDocument /></el-icon>
              复制内容
            </el-button>
          </div>
        </div>

        <!-- 结果内容 - 丰富渲染 -->
        <div class="result-content">
          <div class="markdown-body" v-html="renderedResult" />
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { 
  UploadFilled, 
  InfoFilled, 
  Promotion, 
  RefreshLeft,
  Collection,
  Document,
  CopyDocument
} from '@element-plus/icons-vue'
import type { UploadFile } from 'element-plus'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import {
  createTask,
  getTask,
  getTasks,
  uploadDocument,
  exportContent,
  type AITask
} from '@/api/aiAssistant'

// 状态
const activeTab = ref('process')
const command = ref('')
const processing = ref(false)
const loadingHistory = ref(false)
const historyTasks = ref<AITask[]>([])
const currentTaskId = ref('')
const showResultDialog = ref(false)
const resultContent = ref('')
const resultSources = ref<string[]>([])

// 数据源状态
const uploadRef = ref()
const uploadedFile = ref<File | null>(null)
const uploadedFileName = ref('')
const uploadedContent = ref('')
const uploadedCharCount = ref(0)
const enableSmartSearch = ref(false)
const directInput = ref('')

// 计算属性
const hasUploadedFile = computed(() => uploadedFileName.value !== '')
const enableUpload = computed(() => hasUploadedFile.value)
const enableDirectInput = computed(() => directInput.value.length > 0)

const canProcess = computed(() => {
  return command.value.trim() && (
    hasUploadedFile.value || 
    enableSmartSearch.value || 
    directInput.value.trim().length > 0
  )
})

// 计算属性：Markdown渲染
const renderedResult = computed(() => {
  return renderRichMarkdown(resultContent.value)
})

// 丰富的Markdown渲染函数
function renderRichMarkdown(text: string): string {
  if (!text) return ''
  
  let html = text
  
  // 代码块处理 (必须先处理)
  html = html.replace(/```(\w*)\n([\s\S]*?)```/g, (_, lang, code) => {
    return `<div class="code-block"><div class="code-header"><span class="code-lang">${lang || 'text'}</span><button class="copy-btn" onclick="navigator.clipboard.writeText(\`${code.replace(/`/g, '\\`')}\`)">复制</button></div><pre class="code-content"><code>${escapeHtml(code)}</code></pre></div>`
  })
  
  // 标题处理 - 带左边框和图标
  html = html.replace(/^#### (.+)$/gm, '<h4 class="md-h4"><span class="h-icon">📌</span>$1</h4>')
  html = html.replace(/^### (.+)$/gm, '<h3 class="md-h3"><span class="h-icon">📎</span>$1</h3>')
  html = html.replace(/^## (.+)$/gm, '<h2 class="md-h2"><span class="h-icon">📑</span>$1</h2>')
  html = html.replace(/^# (.+)$/gm, '<h1 class="md-h1"><span class="h-icon">📘</span>$1</h1>')
  
  // 表格处理 - 带斑马纹
  html = processTable(html)
  
  // 引用块处理
  html = html.replace(/^> (.+)$/gm, '<blockquote class="md-quote">$1</blockquote>')
  
  // 提示框处理
  html = html.replace(/\[!TIP\]\n?([\s\S]*?)(?=\n\n|$)/g, '<div class="md-alert md-alert-tip"><span class="alert-icon">💡</span><div class="alert-content">$1</div></div>')
  html = html.replace(/\[!WARNING\]\n?([\s\S]*?)(?=\n\n|$)/g, '<div class="md-alert md-alert-warning"><span class="alert-icon">⚠️</span><div class="alert-content">$1</div></div>')
  html = html.replace(/\[!NOTE\]\n?([\s\S]*?)(?=\n\n|$)/g, '<div class="md-alert md-alert-note"><span class="alert-icon">📝</span><div class="alert-content">$1</div></div>')
  
  // 粗体和斜体
  html = html.replace(/\*\*(.+?)\*\*/g, '<strong class="md-bold">$1</strong>')
  html = html.replace(/\*(.+?)\*/g, '<em class="md-italic">$1</em>')
  
  // 行内代码
  html = html.replace(/`([^`]+)`/g, '<code class="md-code">$1</code>')
  
  // 无序列表
  html = html.replace(/^- (.+)$/gm, '<li class="md-li"><span class="li-icon">•</span>$1</li>')
  html = html.replace(/(<li class="md-li">.*<\/li>\n?)+/g, '<ul class="md-ul">$&</ul>')
  
  // 有序列表
  html = html.replace(/^\d+\. (.+)$/gm, '<li class="md-li-ol">$1</li>')
  html = html.replace(/(<li class="md-li-ol">.*<\/li>\n?)+/g, '<ol class="md-ol">$&</ol>')
  
  // 分隔线
  html = html.replace(/^---$/gm, '<hr class="md-hr" />')
  
  // 段落处理
  html = html.replace(/\n\n/g, '</p><p class="md-p">')
  html = '<p class="md-p">' + html + '</p>'
  
  // 清理空段落
  html = html.replace(/<p class="md-p">\s*<\/p>/g, '')
  
  return html
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;')
}

function processTable(html: string): string {
  const lines = html.split('\n')
  const processedLines: string[] = []
  let inTable = false
  let tableRows: string[] = []
  let isFirstRow = true
  
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    
    if (line.includes('|') && line.trim().startsWith('|')) {
      if (!inTable) {
        inTable = true
        tableRows = []
        isFirstRow = true
      }
      
      // 跳过分隔行
      if (line.match(/^\|[\s\-:|]+\|$/)) {
        continue
      }
      
      const cells = line.split('|').filter(c => c.trim())
      const cellClass = isFirstRow ? 'th' : 'td'
      const rowClass = isFirstRow ? 'header-row' : (tableRows.length % 2 === 0 ? 'even-row' : 'odd-row')
      
      const rowHtml = `<tr class="${rowClass}">` + 
        cells.map(c => `<${cellClass}>${c.trim()}</${cellClass}>`).join('') + 
        '</tr>'
      
      tableRows.push(rowHtml)
      isFirstRow = false
    } else {
      if (inTable) {
        processedLines.push('<table class="md-table"><tbody>' + tableRows.join('') + '</tbody></table>')
        inTable = false
        tableRows = []
      }
      processedLines.push(line)
    }
  }
  
  if (inTable) {
    processedLines.push('<table class="md-table"><tbody>' + tableRows.join('') + '</tbody></table>')
  }
  
  return processedLines.join('\n')
}

// 开始处理
async function handleProcess() {
  if (!canProcess.value) {
    ElMessage.warning('请输入需求命令，并至少选择一个数据源')
    return
  }
  
  processing.value = true
  resultSources.value = []
  
  try {
    const result = await createTask({
      command: command.value,
      enable_smart_search: enableSmartSearch.value,
      document_content: uploadedContent.value || undefined,
      direct_input: directInput.value || undefined,
    })
    
    currentTaskId.value = result.task_id
    ElMessage.success('任务已创建，正在处理...')
    
    // 记录数据源
    if (hasUploadedFile.value) resultSources.value.push('上传文档')
    if (enableSmartSearch.value) resultSources.value.push('AI智能搜索')
    if (directInput.value) resultSources.value.push('直接输入')
    
    // 轮询获取结果
    await pollTaskResult(result.task_id)
  } catch (error: any) {
    ElMessage.error(error.message || '创建任务失败')
  } finally {
    processing.value = false
  }
}

// 轮询获取任务结果
async function pollTaskResult(taskId: string) {
  const maxAttempts = 60
  let attempts = 0
  
  while (attempts < maxAttempts) {
    try {
      const task = await getTask(taskId)
      
      if (task.status === 'preview' || task.status === 'confirmed') {
        resultContent.value = task.preview_content || ''
        showResultDialog.value = true
        ElMessage.success('处理完成')
        return
      }
      
      if (task.status === 'failed') {
        ElMessage.error(task.error_message || '处理失败')
        return
      }
      
      // 等待2秒后重试
      await new Promise(resolve => setTimeout(resolve, 2000))
      attempts++
    } catch (error) {
      console.error('获取任务状态失败:', error)
      await new Promise(resolve => setTimeout(resolve, 2000))
      attempts++
    }
  }
  
  ElMessage.warning('处理超时，请稍后查看历史任务')
}

// 清空
function handleClear() {
  command.value = ''
  directInput.value = ''
  enableSmartSearch.value = false
  clearUploadedFile()
}

// 文档上传处理
function handleFileChange(uploadFile: UploadFile) {
  if (uploadFile.raw) {
    uploadedFile.value = uploadFile.raw
    uploadedFileName.value = uploadFile.name
    // 自动上传解析
    handleUploadDocument()
  }
}

function clearUploadedFile() {
  uploadedFile.value = null
  uploadedFileName.value = ''
  uploadedContent.value = ''
  uploadedCharCount.value = 0
}

async function handleUploadDocument() {
  if (!uploadedFile.value) return
  
  try {
    const result = await uploadDocument(uploadedFile.value)
    uploadedContent.value = result.content
    uploadedCharCount.value = result.char_count
    ElMessage.success(`文档解析成功，共 ${result.char_count} 字`)
  } catch (error: any) {
    ElMessage.error(error.message || '文档解析失败')
    clearUploadedFile()
  }
}

// 查看任务结果
async function viewTaskResult(task: AITask) {
  if (task.preview_content) {
    resultContent.value = task.preview_content
    currentTaskId.value = task.id
    resultSources.value = task.data_sources || []
    showResultDialog.value = true
  } else {
    ElMessage.warning('该任务暂无结果')
  }
}

// 导出
async function handleExport(format: 'word' | 'pdf') {
  if (!resultContent.value) {
    ElMessage.warning('没有可导出的内容')
    return
  }
  
  try {
    ElMessage.info('正在生成文档...')
    
    const title = command.value.slice(0, 20) || 'AI处理结果'
    const blob = await exportContent(resultContent.value, title, format)
    
    const url = window.URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${title}.${format === 'word' ? 'docx' : 'pdf'}`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    window.URL.revokeObjectURL(url)
    
    ElMessage.success('导出成功')
  } catch (error: any) {
    ElMessage.error(error.message || '导出失败')
  }
}

// 复制结果
function copyResult() {
  navigator.clipboard.writeText(resultContent.value)
  ElMessage.success('已复制到剪贴板')
}

// 加载历史任务
async function loadHistoryTasks() {
  loadingHistory.value = true
  try {
    const result = await getTasks({ page: 1, page_size: 20 })
    historyTasks.value = result.items
  } catch (error) {
    console.error('加载历史任务失败:', error)
  } finally {
    loadingHistory.value = false
  }
}

// 辅助函数
function getTaskTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    document_organize: '文档整理',
    knowledge_structure: '知识梳理',
    content_generate: '内容生成',
    custom: '自定义'
  }
  return labels[type] || type
}

function getStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    pending: '待处理',
    processing: '处理中',
    preview: '待确认',
    confirmed: '已确认',
    exported: '已导出',
    failed: '失败'
  }
  return labels[status] || status
}

function getStatusType(status: string): 'success' | 'warning' | 'danger' | 'info' {
  const types: Record<string, 'success' | 'warning' | 'danger' | 'info'> = {
    pending: 'info',
    processing: 'warning',
    preview: 'info',
    confirmed: 'success',
    exported: 'success',
    failed: 'danger'
  }
  return types[status] || 'info'
}

function formatTime(time: string): string {
  if (!time) return ''
  return new Date(time).toLocaleString('zh-CN')
}

// 监听Tab切换
function onTabChange() {
  if (activeTab.value === 'history') {
    loadHistoryTasks()
  }
}
</script>

<style scoped>
.ai-assistant {
  max-width: 1100px;
  margin: 0 auto;
}

.main-tabs {
  min-height: 500px;
}

.process-section {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

/* 输入区域样式 */
.input-section {
  background: #fafbfc;
  border-radius: 8px;
  padding: 16px;
}

.section-label {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
  font-weight: 600;
  color: #303133;
}

.label-icon {
  font-size: 18px;
}

.label-hint {
  font-weight: 400;
  color: #909399;
  font-size: 13px;
}

.command-input {
  font-size: 15px;
}

/* 数据源区域 */
.data-source-section {
  background: #fafbfc;
  border-radius: 8px;
  padding: 16px;
}

.source-options {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
  margin-top: 12px;
}

.source-card {
  background: #fff;
  border: 2px solid #e4e7ed;
  border-radius: 8px;
  padding: 16px;
  transition: all 0.3s;
}

.source-card.active {
  border-color: var(--color-primary);
  background: #ecf5ff;
}

.source-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
}

.source-icon {
  font-size: 20px;
}

.source-title {
  font-weight: 600;
  color: #303133;
}

/* 上传区域 */
.upload-area {
  width: 100%;
}

.upload-content {
  text-align: center;
  padding: 20px 10px;
}

.upload-icon {
  font-size: 32px;
  color: #909399;
  margin-bottom: 8px;
}

.upload-text {
  color: #606266;
  font-size: 14px;
}

.upload-text em {
  color: var(--color-primary);
  font-style: normal;
}

.upload-tip {
  font-size: 12px;
  color: #909399;
  margin-top: 8px;
}

.uploaded-info {
  margin-top: 12px;
}

/* AI智能搜索 */
.smart-search-content {
  padding: 8px 0;
}

.search-desc {
  font-size: 13px;
  color: #606266;
  line-height: 1.6;
  margin: 0 0 10px 0;
}

.search-hint {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--color-primary);
  background: #ecf5ff;
  padding: 8px 12px;
  border-radius: 4px;
}

/* 直接输入 */
.direct-input {
  font-size: 14px;
}

.input-count {
  text-align: right;
  font-size: 12px;
  color: #909399;
  margin-top: 8px;
}

/* 操作按钮 */
.action-buttons {
  display: flex;
  gap: 12px;
  justify-content: center;
  padding-top: 8px;
}

/* 历史任务 */
.history-section {
  padding: 10px;
}

/* 结果预览 */
.result-container {
  max-height: 80vh;
  display: flex;
  flex-direction: column;
}

.result-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  background: #f5f7fa;
  border-radius: 8px;
  margin-bottom: 16px;
}

.toolbar-left {
  display: flex;
  gap: 12px;
}

.toolbar-right {
  display: flex;
  gap: 10px;
}

.result-content {
  flex: 1;
  overflow-y: auto;
  padding: 24px;
  background: #fff;
  border: 1px solid #ebeef5;
  border-radius: 8px;
}

/* ========== 丰富Markdown样式 ========== */

/* 标题样式 */
.result-content :deep(.md-h1) {
  font-size: 1.75em;
  margin: 1.2em 0 0.8em;
  padding: 12px 16px;
  background: linear-gradient(135deg, var(--color-primary) 0%, #66b1ff 100%);
  color: #fff;
  border-radius: 8px;
  display: flex;
  align-items: center;
  gap: 10px;
}

.result-content :deep(.md-h1 .h-icon) {
  font-size: 1.2em;
}

.result-content :deep(.md-h2) {
  font-size: 1.4em;
  margin: 1em 0 0.6em;
  padding: 10px 16px;
  background: #ecf5ff;
  border-left: 4px solid var(--color-primary);
  border-radius: 0 8px 8px 0;
  display: flex;
  align-items: center;
  gap: 8px;
  color: #303133;
}

.result-content :deep(.md-h3) {
  font-size: 1.2em;
  margin: 0.8em 0 0.5em;
  padding: 8px 14px;
  background: #f5f7fa;
  border-left: 3px solid #67c23a;
  display: flex;
  align-items: center;
  gap: 6px;
  color: #303133;
}

.result-content :deep(.md-h4) {
  font-size: 1.05em;
  margin: 0.6em 0 0.4em;
  color: #606266;
  display: flex;
  align-items: center;
  gap: 6px;
}

/* 表格样式 */
.result-content :deep(.md-table) {
  width: 100%;
  border-collapse: collapse;
  margin: 1em 0;
  border-radius: 8px;
  overflow: hidden;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
}

.result-content :deep(.md-table th),
.result-content :deep(.md-table td) {
  padding: 12px 16px;
  text-align: left;
}

.result-content :deep(.md-table .header-row) {
  background: linear-gradient(135deg, var(--color-primary) 0%, #66b1ff 100%);
}

.result-content :deep(.md-table .header-row th) {
  color: #fff;
  font-weight: 600;
}

.result-content :deep(.md-table .odd-row) {
  background: #fff;
}

.result-content :deep(.md-table .even-row) {
  background: #fafbfc;
}

.result-content :deep(.md-table tr:hover) {
  background: #ecf5ff !important;
}

/* 代码块样式 */
.result-content :deep(.code-block) {
  margin: 1em 0;
  border-radius: 8px;
  overflow: hidden;
  background: #1e1e1e;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}

.result-content :deep(.code-header) {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 16px;
  background: #2d2d2d;
  border-bottom: 1px solid #404040;
}

.result-content :deep(.code-lang) {
  font-size: 12px;
  color: #8b949e;
  text-transform: uppercase;
}

.result-content :deep(.copy-btn) {
  background: transparent;
  border: 1px solid #8b949e;
  color: #8b949e;
  padding: 4px 10px;
  border-radius: 4px;
  font-size: 12px;
  cursor: pointer;
  transition: all 0.2s;
}

.result-content :deep(.copy-btn:hover) {
  background: var(--color-primary);
  border-color: var(--color-primary);
  color: #fff;
}

.result-content :deep(.code-content) {
  padding: 16px;
  margin: 0;
  overflow-x: auto;
}

.result-content :deep(.code-content code) {
  font-family: 'Fira Code', 'Source Code Pro', Consolas, monospace;
  font-size: 14px;
  line-height: 1.6;
  color: #d4d4d4;
}

/* 行内代码 */
.result-content :deep(.md-code) {
  background: #f5f7fa;
  color: #e6a23c;
  padding: 3px 8px;
  border-radius: 4px;
  font-family: Consolas, monospace;
  font-size: 0.9em;
}

/* 列表样式 */
.result-content :deep(.md-ul),
.result-content :deep(.md-ol) {
  padding-left: 0;
  margin: 0.8em 0;
}

.result-content :deep(.md-li),
.result-content :deep(.md-li-ol) {
  list-style: none;
  padding: 8px 0 8px 24px;
  position: relative;
  line-height: 1.6;
}

.result-content :deep(.md-li .li-icon) {
  position: absolute;
  left: 0;
  color: var(--color-primary);
  font-weight: bold;
}

.result-content :deep(.md-ol) {
  counter-reset: item;
}

.result-content :deep(.md-li-ol::before) {
  content: counter(item) ".";
  counter-increment: item;
  position: absolute;
  left: 0;
  color: var(--color-primary);
  font-weight: 600;
}

/* 引用块 */
.result-content :deep(.md-quote) {
  margin: 1em 0;
  padding: 12px 16px;
  background: #f5f7fa;
  border-left: 4px solid #909399;
  border-radius: 0 8px 8px 0;
  color: #606266;
  font-style: italic;
}

/* 提示框 */
.result-content :deep(.md-alert) {
  display: flex;
  gap: 12px;
  padding: 16px;
  border-radius: 8px;
  margin: 1em 0;
}

.result-content :deep(.md-alert-tip) {
  background: #f0f9eb;
  border-left: 4px solid #67c23a;
}

.result-content :deep(.md-alert-warning) {
  background: #fdf6ec;
  border-left: 4px solid #e6a23c;
}

.result-content :deep(.md-alert-note) {
  background: #ecf5ff;
  border-left: 4px solid var(--color-primary);
}

.result-content :deep(.alert-icon) {
  font-size: 20px;
  flex-shrink: 0;
}

.result-content :deep(.alert-content) {
  flex: 1;
  line-height: 1.6;
}

/* 粗体和斜体 */
.result-content :deep(.md-bold) {
  color: #303133;
}

.result-content :deep(.md-italic) {
  color: #606266;
}

/* 分隔线 */
.result-content :deep(.md-hr) {
  border: none;
  height: 2px;
  background: linear-gradient(90deg, transparent, #dcdfe6, transparent);
  margin: 2em 0;
}

/* 段落 */
.result-content :deep(.md-p) {
  line-height: 1.8;
  color: #303133;
  margin: 0.8em 0;
}
</style>
