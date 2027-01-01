/**
 * 智能出题 API
 */
import request from '@/utils/request'

// 题型配置
export interface QuestionTypeConfig {
  type: string       // choice/fill_blank/judgment/short_answer
  count: number      // 题目数量
  difficulty: number // 难度1-5
}

// 生成提示词请求
export interface PromptGenerateRequest {
  knowledge_point_ids: string[]
  subject: string
  curriculum?: string
  level?: string
  dimension?: string
  grade?: number
  question_types: QuestionTypeConfig[]
  requirements?: string
  template_id?: string
}

// 知识点简要信息
export interface KnowledgePointInfo {
  id: string
  name: string
  code?: string
  dimension?: string
  description?: string
  content_items?: any[]
}

// 生成提示词响应
export interface PromptGenerateResponse {
  prompt: string
  knowledge_points: KnowledgePointInfo[]
  related_knowledge_points: {
    id: string
    name: string
    dimension?: string
    relation: string
  }[]
  estimated_questions: number
}

// 默认配置
export interface QuestionGenerateDefaults {
  question_types: {
    type: string
    name: string
    default_count: number
    default_difficulty: number
  }[]
  difficulty_options: {
    value: number
    label: string
  }[]
  subjects: {
    value: string
    label: string
  }[]
  dimensions: {
    value: string
    label: string
  }[]
  curriculums: {
    value: string
    label: string
  }[]
  levels: {
    value: string
    label: string
  }[]
}

// 模板简要信息
export interface TemplateBrief {
  id: string
  name: string
  category: string
  description?: string
  is_default: boolean
  use_count: number
}

// 自动生成试题响应
export interface AutoGenerateResponse {
  success: boolean
  message: string
  created_count: number
  questions: {
    id: string
    status: string
    question_type: string
    content: { text: string; options?: Record<string, string> }
    answer: { correct: string }
    analysis?: string
    difficulty: number
    knowledge_point_ids: string[]
  }[]
  errors: string[]
}

export const questionGenerateApi = {
  /**
   * 生成出题提示词
   */
  async generatePrompt(data: PromptGenerateRequest): Promise<PromptGenerateResponse> {
    const response = await request.post('/api/v1/question-generate/prompt', data)
    return response.data
  },

  /**
   * 全自动生成试题（直接调用AI API并入库）
   */
  async autoGenerate(data: PromptGenerateRequest): Promise<AutoGenerateResponse> {
    const response = await request.post('/api/v1/question-generate/auto', data, { timeout: 300000 })
    return response.data
  },

  /**
   * 获取智能出题默认配置
   */
  async getDefaults(): Promise<QuestionGenerateDefaults> {
    const response = await request.get('/api/v1/question-generate/defaults')
    return response.data
  },

  /**
   * 获取可用于智能出题的提示词模板
   */
  async getTemplates(): Promise<TemplateBrief[]> {
    const response = await request.get('/api/v1/question-generate/templates')
    return response.data
  },
}

export interface PendingQuestion {
  id: string
  question_type: string
  difficulty: number
  content: { text: string; options?: Record<string, string>; word_bank?: string[]; images?: string[] }
}
export interface ReviewAttemptResult {
  id: string
  fingerprint: string
  independent_answer: string
  agrees: boolean | null
  answer: { correct: string; explanation?: string }
  analysis?: string
  tested_rule?: string
  micro_skill?: string
  task_type?: string
  knowledge_points?: { id: string; name: string; is_primary: boolean }[]
  grammar_topics?: { code: string; name: string }[]
  source_rule?: string
  source_section?: { title: string; index: number; digest: string }
  distractor_diagnostics: Record<string, { misconception_code: string; explanation: string }>
}
export const questionReviewApi = {
  async pending(page = 1) {
    const res = await request.get<{ total: number; items: PendingQuestion[] }>('/api/v1/question-generate/review/pending', { params: { page, page_size: 10 } })
    return res.data
  },
  async attempt(id: string, answer: string): Promise<ReviewAttemptResult> {
    return (await request.post(`/api/v1/question-generate/review/${id}/attempt`, { answer })).data
  },
  async decide(id: string, decision: Record<string, unknown>) {
    return (await request.post(`/api/v1/question-generate/review/${id}/decision`, decision)).data
  },
}
