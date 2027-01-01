/**
 * Questions API
 */
import request from '@/utils/request'

export interface QuestionContent {
  text: string
  options?: string[]
  images?: string[]
}

export interface QuestionAnswer {
  correct: string | string[]
  explanation?: string
}

// 知识点所属章节来源
export interface ChapterSource {
  chapter_id: string
  chapter_code: string
  chapter_title: string
  textbook_id: string
  textbook_name: string
  is_core: boolean
  order_index?: number
}

export interface KnowledgePoint {
  id: string
  subject: string
  name: string
  parent_id: string | null
  grade: number | null
  // v1.1.0 新增字段
  code?: string
  dimension?: string  // grammar/vocabulary/topic/phonics/pattern/skill
  curriculum?: string  // Power Up
  level?: string  // PU0/PU1/PU2...
  stage?: number  // 1=初学, 2=巩固, 3=拓展
  unit?: string  // U1/U2/U3...
  description?: string
  content_items?: ContentItem[]  // 具体内容项列表
  chapter_sources?: ChapterSource[]  // 所属章节来源
  created_at: string
}

// 知识点内容项类型
export interface ContentItem {
  text?: string  // 字词文本
  meaning?: string  // 含义
  type?: string  // 类型：会意字、形声字等
  title?: string  // 古诗标题
  author?: string  // 作者
  content?: string  // 古诗内容
  requirements?: string[]  // 要求：背诵、默写等
  pattern?: string  // 句型模式
  usage?: string  // 用法
  examples?: string[]  // 例句
  [key: string]: unknown  // 其他自定义字段
}

// v1.1.0 新增: 题目-知识点关联
export interface QuestionKnowledgePoint {
  id: string
  knowledge_point_id: string
  is_primary: boolean
  weight: number  // 1-10
  cognitive_level?: string  // remember/understand/apply/analyze/evaluate/create
  knowledge_point?: KnowledgePoint
  created_at: string
}

export interface Question {
  id: string
  subject: string
  grade: number | null
  question_type: string
  difficulty: number
  content: QuestionContent
  answer: QuestionAnswer
  analysis: string | null
  source: string
  created_by: string
  created_at: string
  updated_at: string
  knowledge_points: KnowledgePoint[]  // 兼容旧字段
  question_knowledge_points?: QuestionKnowledgePoint[]  // v1.1.0 新字段
}

export interface QuestionListResponse {
  items: Question[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface QuestionCreate {
  subject: string
  grade?: number
  question_type: string
  difficulty: number
  content: QuestionContent
  answer: QuestionAnswer
  analysis?: string
  knowledge_point_ids?: string[]  // 兼容旧接口
  knowledge_points?: QuestionKnowledgePointCreate[]  // v1.1.0 新接口
}

// v1.1.0 新增
export interface QuestionKnowledgePointCreate {
  knowledge_point_id: string
  is_primary?: boolean
  weight?: number  // 1-10
  cognitive_level?: string
}

export interface QuestionUpdate {
  subject?: string
  grade?: number
  question_type?: string
  difficulty?: number
  content?: QuestionContent
  answer?: QuestionAnswer
  analysis?: string
  knowledge_point_ids?: string[]  // 兼容旧接口
  knowledge_points?: QuestionKnowledgePointCreate[]  // v1.1.0 新接口
}

export interface QuestionListParams {
  page?: number
  page_size?: number
  subject?: string
  grade?: number
  question_type?: string
  difficulty?: number
  knowledge_point_id?: string
}

export interface KnowledgePointCreate {
  subject: string
  name: string
  parent_id?: string
  grade?: number
  // v1.1.0 新增字段
  code?: string
  dimension?: string
  curriculum?: string
  level?: string
  stage?: number
  unit?: string
  description?: string
}

// v1.1.0 新增: 知识点筛选参数
export interface KnowledgePointFilterParams {
  subject?: string
  grade?: number
  dimension?: string
  curriculum?: string
  level?: string
  unit?: string
  parent_id?: string
  keyword?: string
  /** 轻量模式：不返回 content_items/chapter_sources，供仅按 level/unit 归类的列表页快速加载 */
  lite?: boolean
}

// v1.1.0 新增: 知识点树形节点
export interface KnowledgePointTree extends KnowledgePoint {
  children: KnowledgePointTree[]
}

// Question Import types
export interface ParsedQuestion {
  question_type: string
  content: {
    text: string
    options?: string[]
  }
  answer: {
    correct: string | string[]
    explanation?: string
  }
  analysis?: string
}

export interface QuestionImportPreviewResponse {
  questions: ParsedQuestion[]
  total: number
  extracted_text: string
}

export interface QuestionImportError {
  index: number
  content: string
  error: string
}

export interface QuestionImportResponse {
  success: number
  failed: number
  questions: Question[]
  errors: QuestionImportError[]
}

// JSON Import types
export interface QuestionJsonItem {
  question_type: string
  question_text: string
  options?: string[]
  correct_answer: string | boolean | string[]
  explanation?: string
  knowledge_tags?: string[]
  difficulty?: number
  source?: string
  estimated_time?: number
  scoring_points?: { point: string; score: number }[]
}

export interface QuestionJsonImport {
  subject: string
  grade?: number
  questions: QuestionJsonItem[]
}

export interface QuestionJsonValidateResult {
  is_valid: boolean
  message: string
  total_count: number
  valid_count: number
  errors: { index: number; error: string }[]
  questions: any[]
}

export interface QuestionJsonImportResult {
  success: number
  failed: number
  message: string
  questions: Question[]
  errors: { index: number; question_text: string; error: string }[]
}

export const questionsApi = {
  /**
   * Get question list
   */
  async getList(params: QuestionListParams = {}): Promise<QuestionListResponse> {
    const response = await request.get('/api/v1/questions', { params })
    return response.data
  },

  /**
   * Get question by ID
   */
  async getById(id: string): Promise<Question> {
    const response = await request.get(`/api/v1/questions/${id}`)
    return response.data
  },

  /**
   * Create question
   */
  async create(data: QuestionCreate): Promise<Question> {
    const response = await request.post('/api/v1/questions', data)
    return response.data
  },

  /**
   * Update question
   */
  async update(id: string, data: QuestionUpdate): Promise<Question> {
    const response = await request.patch(`/api/v1/questions/${id}`, data)
    return response.data
  },

  /**
   * Delete question
   */
  async delete(id: string): Promise<void> {
    await request.delete(`/api/v1/questions/${id}`)
  },

  /**
   * Preview import questions from file
   */
  async previewImport(
    file: File,
    questionType: string = 'auto'
  ): Promise<QuestionImportPreviewResponse> {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('question_type', questionType)
    const response = await request.post('/api/v1/questions/import/preview', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    })
    return response.data
  },

  /**
   * Import questions from file
   */
  async importQuestions(
    file: File,
    subject: string,
    options?: {
      grade?: number
      difficulty?: number
      questionType?: string
    }
  ): Promise<QuestionImportResponse> {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('subject', subject)
    if (options?.grade !== undefined) {
      formData.append('grade', String(options.grade))
    }
    if (options?.difficulty !== undefined) {
      formData.append('difficulty', String(options.difficulty))
    }
    if (options?.questionType) {
      formData.append('question_type', options.questionType)
    }
    const response = await request.post('/api/v1/questions/import', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    })
    return response.data
  },

  /**
   * Validate JSON import data
   */
  async validateJsonImport(data: QuestionJsonImport): Promise<QuestionJsonValidateResult> {
    const response = await request.post('/api/v1/questions/import-json/validate', data)
    return response.data
  },

  /**
   * Import questions from JSON
   */
  async importJsonQuestions(data: QuestionJsonImport): Promise<QuestionJsonImportResult> {
    const response = await request.post('/api/v1/questions/import-json', data)
    return response.data
  },
}

export const knowledgePointsApi = {
  /**
   * Get knowledge points list - v1.1.0 升级支持多维度筛选
   */
  async getList(params: KnowledgePointFilterParams = {}, silent = false): Promise<KnowledgePoint[]> {
    const response = await request.get('/api/v1/knowledge-points', {
      params,
      silentErrors: silent,
    })
    return response.data
  },

  /**
   * Get knowledge point tree - v1.1.0 新增
   */
  async getTree(params: KnowledgePointFilterParams = {}): Promise<KnowledgePointTree[]> {
    const response = await request.get('/api/v1/knowledge-points/tree', {
      params
    })
    return response.data
  },

  /**
   * Get available dimensions - v1.1.0 新增
   */
  async getDimensions(subject?: string): Promise<string[]> {
    const response = await request.get('/api/v1/knowledge-points/dimensions', {
      params: { subject }
    })
    return response.data
  },

  /**
   * Get available curriculums - v1.1.0 新增
   */
  async getCurriculums(subject?: string): Promise<string[]> {
    const response = await request.get('/api/v1/knowledge-points/curriculums', {
      params: { subject }
    })
    return response.data
  },

  /**
   * Get available levels - v1.1.0 新增
   */
  async getLevels(curriculum?: string): Promise<string[]> {
    const response = await request.get('/api/v1/knowledge-points/levels', {
      params: { curriculum }
    })
    return response.data
  },

  /**
   * Get knowledge point by ID - v1.1.0 新增
   */
  async getById(id: string): Promise<KnowledgePoint> {
    const response = await request.get(`/api/v1/knowledge-points/${id}`)
    return response.data
  },

  /**
   * Get prerequisites for a knowledge point - v1.1.0 新增
   */
  async getPrerequisites(id: string): Promise<KnowledgePoint[]> {
    const response = await request.get(`/api/v1/knowledge-points/${id}/prerequisites`)
    return response.data
  },

  /**
   * Create knowledge point
   */
  async create(data: KnowledgePointCreate): Promise<KnowledgePoint> {
    const response = await request.post('/api/v1/knowledge-points', data)
    return response.data
  },

  /**
   * Update knowledge point - v1.1.0 新增
   */
  async update(id: string, data: Partial<KnowledgePointCreate>): Promise<KnowledgePoint> {
    const response = await request.patch(`/api/v1/knowledge-points/${id}`, data)
    return response.data
  },

  /**
   * Delete knowledge point - v1.1.0 新增
   */
  async delete(id: string): Promise<void> {
    await request.delete(`/api/v1/knowledge-points/${id}`)
  },
}
