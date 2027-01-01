/**
 * 知识点导入相关API
 */
import request from '@/utils/request'

// ============ 提示词模板 ============

/** 获取提示词模板列表 */
export function getPromptTemplates(params?: { category?: string }) {
  return request.get('/api/v1/knowledge-import/prompt-templates', { params })
}

/** 创建提示词模板 */
export function createPromptTemplate(data: {
  name: string
  category: string
  description?: string
  prompt_content: string
  output_format?: string
  is_default?: boolean
}) {
  return request.post('/api/v1/knowledge-import/prompt-templates', data)
}

/** 获取提示词模板详情 */
export function getPromptTemplate(id: string) {
  return request.get(`/api/v1/knowledge-import/prompt-templates/${id}`)
}

/** 删除提示词模板 */
export function deletePromptTemplate(id: string) {
  return request.delete(`/api/v1/knowledge-import/prompt-templates/${id}`)
}

// ============ JSON校验与导入 ============

/** 校验导入数据 */
export function validateImportData(data: {
  textbook: {
    name: string
    publisher?: string
    subject: string
    grade?: number
    semester?: string
  }
  chapters: Array<{
    chapter_code: string
    title: string
    parent_code?: string
    level?: number
    order_index?: number
    knowledge_points?: Array<{
      code?: string
      name: string
      category?: string
      difficulty?: number
      description?: string
      keywords?: string[]
      is_core?: boolean
      exam_points?: Array<{
        name: string
        description?: string
        question_types?: string[]
        frequency?: number
      }>
    }>
  }>
}) {
  return request.post('/api/v1/knowledge-import/validate', data)
}

/** 执行导入 */
export function executeImport(data: Parameters<typeof validateImportData>[0]) {
  return request.post('/api/v1/knowledge-import/import', data)
}

// ============ 重复检测 ============

/** 重复检测结果 */
export interface DuplicateCheckResult {
  has_duplicates: boolean
  duplicates: Array<{
    kp1: {
      name: string
      code?: string
      chapter?: string
      id?: string
    }
    kp2: {
      name: string
      code?: string
      chapter?: string
      id?: string
    }
    similarity: number
    reason: string
  }>
  suggestions: string[]
}

/** 检测重复知识点 */
export function checkDuplicates(data: Parameters<typeof validateImportData>[0]) {
  return request.post<DuplicateCheckResult>('/api/v1/knowledge-import/check-duplicates', data)
}

// ============ 导入结果查看 ============

/** 获取教材详情 */
export function getTextbookDetail(textbookId: string) {
  return request.get(`/api/v1/knowledge-import/textbooks/${textbookId}`)
}

/** 获取章节的知识点列表 */
export function getChapterKnowledgePoints(textbookId: string, chapterId: string) {
  return request.get(`/api/v1/knowledge-import/textbooks/${textbookId}/chapters/${chapterId}/knowledge-points`)
}
