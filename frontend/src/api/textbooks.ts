/**
 * 教材和知识点选择器 API
 */
import request from '@/utils/request'

// ============ 教材相关类型 ============

export interface Textbook {
  id: string
  name: string
  publisher?: string
  subject: string
  grade?: number
  semester?: string
  chapter_count: number
  knowledge_point_count: number
  created_at?: string
}

export interface TextbookListResponse {
  items: Textbook[]
  total: number
  skip: number
  limit: number
}

export interface TextbookListParams {
  skip?: number
  limit?: number
  subject?: string
  grade?: number
  search?: string
}

// ============ 章节相关类型 ============

export interface Chapter {
  id: string
  textbook_id: string
  chapter_code: string
  title: string
  parent_code?: string
  level: number
  order_index: number
  children?: Chapter[]
}

export interface ChapterKnowledgePoint {
  id: string
  code?: string
  name: string
  category?: string
  difficulty?: number
  description?: string
  is_core: boolean
  chapter_id?: string
  chapter_title?: string
}

// ============ 知识点选择器相关类型 ============

export interface KnowledgePointSelectParams {
  textbook_id?: string
  chapter_id?: string
  subject?: string
  search?: string
  difficulty?: number
  limit?: number
}

export interface KnowledgePointTreeItem {
  chapter_id: string
  chapter_code: string
  chapter_title: string
  level: number
  knowledge_points: ChapterKnowledgePoint[]
}

export interface KnowledgePointSelectResponse {
  mode: 'tree' | 'list'
  data: KnowledgePointTreeItem[] | ChapterKnowledgePoint[]
}

// ============ AI知识点匹配相关类型 ============

export interface AIKnowledgeMatchRequest {
  question_content: string
  question_type?: string
  options?: string[]
  answer?: string
  analysis?: string
  subject?: string
}

export interface AIKnowledgeMatchItem {
  knowledge_point_id: string
  code?: string
  name: string
  is_primary: boolean
  weight: number
  confidence: number
  reason: string
}

export interface AIKnowledgeMatchResponse {
  success: boolean
  message: string
  matched: AIKnowledgeMatchItem[]
}

// ============ API 方法 ============

export const textbooksApi = {
  /**
   * 获取教材列表
   */
  async getList(params: TextbookListParams = {}): Promise<TextbookListResponse> {
    const response = await request.get('/api/v1/knowledge-import/textbooks', { params })
    return response.data
  },

  /**
   * 获取教材详情（含章节树）
   */
  async getById(id: string): Promise<{
    textbook: Textbook
    chapters: Chapter[]
  }> {
    const response = await request.get(`/api/v1/knowledge-import/textbooks/${id}`)
    return response.data
  },

  /**
   * 删除教材
   */
  async delete(id: string): Promise<{ success: boolean; message: string }> {
    const response = await request.delete(`/api/v1/knowledge-import/textbooks/${id}`)
    return response.data
  },

  /**
   * 清空所有教材和知识点（用于测试）
   */
  async clearAll(): Promise<{ success: boolean; message: string }> {
    const response = await request.delete('/api/v1/knowledge-import/textbooks/clear-all')
    return response.data
  },
}

export const knowledgePointSelectorApi = {
  /**
   * 知识点选择器 - 获取知识点
   */
  async select(params: KnowledgePointSelectParams = {}): Promise<KnowledgePointSelectResponse> {
    const response = await request.get('/api/v1/knowledge-import/knowledge-points/select', { params })
    return response.data
  },

  /**
   * AI智能关联知识点
   */
  async aiMatch(data: AIKnowledgeMatchRequest): Promise<AIKnowledgeMatchResponse> {
    const response = await request.post('/api/v1/knowledge-import/knowledge-points/ai-match', data)
    return response.data
  },

  /**
   * 获取所有知识点的关联题目数量统计
   */
  async getStats(): Promise<Record<string, number>> {
    const response = await request.get('/api/v1/knowledge-import/knowledge-points/stats')
    return response.data
  },

  /**
   * 获取单个知识点的统计信息
   */
  async getKpStats(kpId: string): Promise<{
    id: string
    code: string
    name: string
    subject: string
    dimension: string
    question_count: number
    has_explanation: boolean
    explanation_id: string | null
  }> {
    const response = await request.get(`/api/v1/knowledge-import/knowledge-points/${kpId}/stats`)
    return response.data
  },

  /**
   * 获取知识点的前置关系
   */
  async getPrerequisites(kpId: string): Promise<{
    prerequisites: Array<{ id: string; knowledge_point_id: string; code: string; name: string }>
    dependents: Array<{ id: string; knowledge_point_id: string; code: string; name: string }>
  }> {
    const response = await request.get(`/api/v1/knowledge-import/knowledge-points/${kpId}/prerequisites`)
    return response.data
  },

  /**
   * 添加前置关系
   */
  async addPrerequisite(kpId: string, prerequisiteKpId: string): Promise<{ success: boolean; message: string }> {
    const response = await request.post('/api/v1/knowledge-import/knowledge-points/prerequisites', {
      kp_id: kpId,
      prerequisite_kp_id: prerequisiteKpId
    })
    return response.data
  },

  /**
   * 删除前置关系
   */
  async deletePrerequisite(prereqId: string): Promise<{ success: boolean; message: string }> {
    const response = await request.delete(`/api/v1/knowledge-import/knowledge-points/prerequisites/${prereqId}`)
    return response.data
  },

  /**
   * 获取学习路径
   */
  async getLearningPath(kpId: string): Promise<{
    current: { id: string; code: string; name: string; subject: string; dimension: string; level: string }
    learning_path: Array<{ id: string; code: string; name: string; subject: string; dimension: string; level: string }>
    total_prerequisites: number
  }> {
    const response = await request.get(`/api/v1/knowledge-import/knowledge-points/${kpId}/learning-path`)
    return response.data
  }
}
