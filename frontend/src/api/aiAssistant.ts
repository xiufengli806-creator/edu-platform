/**
 * AI Assistant API
 * 智能内容处理助手API
 */
import request from '@/utils/request'

// ============ 类型定义 ============

export type TaskType = 'document_organize' | 'knowledge_structure' | 'content_generate' | 'custom'
export type TaskStatus = 'pending' | 'processing' | 'preview' | 'confirmed' | 'exported' | 'failed'

export interface AITask {
  id: string
  status: TaskStatus
  task_type: TaskType
  command: string
  intent_summary: string | null
  keywords: string[]
  output_structure: string
  data_sources: string[]
  preview_content: string | null
  error_message: string | null
  created_at: string
  processed_at: string | null
}

export interface TaskListResponse {
  items: AITask[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface CreateTaskRequest {
  command: string
  file_ids?: string[]
  urls?: string[]
  enable_web_fetch?: boolean
  output_format?: string
  // 新增：AI智能搜索
  enable_smart_search?: boolean
  // 新增：文档内容
  document_content?: string
  // 新增：直接输入内容
  direct_input?: string
}

export interface WebFetchResult {
  url: string
  title?: string
  content?: string
  markdown?: string
  error?: string
}

// ============ 任务API ============

/**
 * 创建AI处理任务
 */
export async function createTask(data: CreateTaskRequest): Promise<{ task_id: string; status: string }> {
  const response = await request.post('/api/v1/ai-assistant/task', data)
  return response.data.data
}

/**
 * 获取任务状态
 */
export async function getTask(taskId: string): Promise<AITask> {
  const response = await request.get(`/api/v1/ai-assistant/task/${taskId}`)
  return response.data
}

/**
 * 获取任务列表
 */
export async function getTasks(params: {
  page?: number
  page_size?: number
  status?: string
}): Promise<TaskListResponse> {
  const response = await request.get('/api/v1/ai-assistant/tasks', { params })
  return response.data
}

/**
 * 确认任务结果
 */
export async function confirmTask(taskId: string, modifiedContent?: string): Promise<void> {
  await request.post(`/api/v1/ai-assistant/task/${taskId}/confirm`, {
    modified_content: modifiedContent
  })
}

/**
 * 导出任务结果
 */
export async function exportTask(taskId: string, format: 'word' | 'pdf'): Promise<{ download_url: string }> {
  const response = await request.post(`/api/v1/ai-assistant/task/${taskId}/export`, null, {
    params: { format }
  })
  return response.data.data
}

// ============ 网页爬取API ============

/**
 * 获取网页内容
 */
export async function fetchUrl(url: string): Promise<WebFetchResult> {
  const response = await request.post('/api/v1/ai-assistant/fetch-url', { url })
  return response.data.data
}

/**
 * 批量获取网页内容
 */
export async function fetchMultipleUrls(urls: string[]): Promise<WebFetchResult[]> {
  const response = await request.post('/api/v1/ai-assistant/fetch-multiple', { urls })
  return response.data.data
}

// ============ 快捷功能API ============

/**
 * 快速生成历史脉络表
 */
export async function quickHistoryTimeline(topic: string): Promise<{ content: string }> {
  const response = await request.post('/api/v1/ai-assistant/quick/history-timeline', null, {
    params: { topic },
    timeout: 120000  // AI请求可能需要较长时间
  })
  return response.data.data
}

/**
 * 快速生成诗人年表
 */
export async function quickPoetTimeline(poet: string): Promise<{ content: string }> {
  const response = await request.post('/api/v1/ai-assistant/quick/poet-timeline', null, {
    params: { poet },
    timeout: 120000
  })
  return response.data.data
}

/**
 * 快速提取英文词汇
 */
export async function quickExtractVocabulary(content: string): Promise<{ content: string }> {
  const response = await request.post('/api/v1/ai-assistant/quick/extract-vocabulary', null, {
    params: { content },
    timeout: 120000
  })
  return response.data.data
}

// ============ 文档处理API ============

export interface DocumentParseResult {
  filename: string
  file_type: string
  content: string
  char_count: number
  paragraph_count: number
}

export interface ExtractContentResult {
  filename: string
  extract_type: string
  content: string
  headings?: string[]
  tables?: Array<{ index: number; data: string[][] }>
  matched_paragraphs?: string[]
}

/**
 * 上传并解析文档
 */
export async function uploadDocument(file: File): Promise<DocumentParseResult> {
  const formData = new FormData()
  formData.append('file', file)
  const response = await request.post('/api/v1/ai-assistant/upload-document', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 60000
  })
  return response.data.data
}

/**
 * 从文档中提取指定内容
 */
export async function extractContent(
  file: File,
  extractType: 'all' | 'headings' | 'tables' | 'keywords',
  keywords?: string
): Promise<ExtractContentResult> {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('extract_type', extractType)
  if (keywords) {
    formData.append('keywords', keywords)
  }
  const response = await request.post('/api/v1/ai-assistant/extract-content', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 60000
  })
  return response.data.data
}

/**
 * 直接导出内容为文档
 */
export async function exportContent(
  content: string,
  title: string,
  format: 'word' | 'pdf'
): Promise<Blob> {
  const formData = new FormData()
  formData.append('content', content)
  formData.append('title', title)
  formData.append('format', format)
  const response = await request.post('/api/v1/ai-assistant/export-content', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    responseType: 'blob',
    timeout: 60000
  })
  return response.data
}

/**
 * 下载任务导出文档
 */
export async function downloadExport(taskId: string, format: 'word' | 'pdf'): Promise<Blob> {
  const response = await request.get(`/api/v1/ai-assistant/download/${taskId}`, {
    params: { format },
    responseType: 'blob',
    timeout: 60000
  })
  return response.data
}
