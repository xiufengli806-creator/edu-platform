/**
 * Knowledge Explanations API - 知识讲解模块
 */
import request from '@/utils/request'

// ============ 类型定义 ============

export interface SectionItem {
  title: string
  content: string
  type: 'text' | 'image' | 'formula' | 'table' | 'tips'
}

export interface ExampleItem {
  text: string
  image?: string
  note?: string
  type?: 'positive' | 'negative'
}

export interface KeyPointItem {
  title?: string
  content: string
  importance?: '高' | '中' | '低'
}

export interface CommonMistakeItem {
  mistake: string
  correction: string
  explanation?: string
}

export interface ExamAnalysisItem {
  name: string
  description?: string
  frequency?: '高频' | '中频' | '低频'
  question_types?: string[]
  tips?: string
}

export interface TeachingTipItem {
  scenario: string
  suggestion: string
}

export interface PrerequisiteItem {
  name: string
  description?: string
  level?: string
}

export interface ExtensionItem {
  title: string
  content: string
  type?: string
}

export interface LearningObjectiveItem {
  objective: string
  bloom_level?: string
}

export interface KnowledgePointBrief {
  id: string
  name: string
  code?: string
  subject: string
  dimension?: string
  curriculum?: string
  level?: string
  unit?: string
  grade?: number
  description?: string
  content_items?: ContentItem[]
}

// 知识点内容项类型
export interface ContentItem {
  text?: string
  meaning?: string
  type?: string
  title?: string
  author?: string
  content?: string
  requirements?: string[]
  pattern?: string
  usage?: string
  examples?: string[]
  // 故事类字段（四大名著低幼版）
  story_title?: string
  book?: string
  story_order?: number
  characters?: Array<{ name: string; identity: string; trait: string }>
  timeline?: Array<{ order: number; stage: string; event: string }>
  story_content?: string
  key_events?: string[]
  fun_questions?: Array<{
    question: string
    type: 'choice' | 'fill_blank' | 'judgment'
    options?: string[]
    answer: string | boolean
    hint?: string
    explanation?: string
  }>
  [key: string]: unknown
}

export interface Explanation {
  id: string
  knowledge_point_id: string
  knowledge_point: KnowledgePointBrief
  title: string
  summary?: string
  content?: string
  examples?: ExampleItem[]
  key_points?: KeyPointItem[]
  sections?: SectionItem[]
  // 扩展字段
  common_mistakes?: CommonMistakeItem[]
  exam_analysis?: ExamAnalysisItem[]
  teaching_tips?: TeachingTipItem[]
  prerequisites?: PrerequisiteItem[]
  extensions?: ExtensionItem[]
  difficulty_level?: '基础' | '进阶' | '拓展'
  learning_objectives?: LearningObjectiveItem[]
  // 统计字段
  estimated_time: number
  view_count: number
  question_count: number
  ai_generated: boolean
  created_by?: string
  created_at: string
  updated_at: string
}

export interface ExplanationCreate {
  knowledge_point_id: string
  title?: string
  summary?: string
  content?: string
  examples?: ExampleItem[]
  key_points?: KeyPointItem[]
  sections?: SectionItem[]
  common_mistakes?: CommonMistakeItem[]
  exam_analysis?: ExamAnalysisItem[]
  teaching_tips?: TeachingTipItem[]
  prerequisites?: PrerequisiteItem[]
  extensions?: ExtensionItem[]
  difficulty_level?: '基础' | '进阶' | '拓展'
  learning_objectives?: LearningObjectiveItem[]
  estimated_time?: number
}

export interface ExplanationUpdate {
  title?: string
  summary?: string
  content?: string
  examples?: ExampleItem[]
  key_points?: KeyPointItem[]
  sections?: SectionItem[]
  common_mistakes?: CommonMistakeItem[]
  exam_analysis?: ExamAnalysisItem[]
  teaching_tips?: TeachingTipItem[]
  prerequisites?: PrerequisiteItem[]
  extensions?: ExtensionItem[]
  difficulty_level?: '基础' | '进阶' | '拓展'
  learning_objectives?: LearningObjectiveItem[]
  estimated_time?: number
}

export interface AIGenerateParams {
  knowledge_point_ids: string[]
  mode: 'basic' | 'complete' | 'upgrade' | 'exam'
  style: 'standard' | 'fun' | 'exam'
}

export interface AIGenerateResult {
  knowledge_point_id: string
  knowledge_point_name: string
  explanation?: Explanation
  success: boolean
  message?: string
}

export interface ExplanationListResponse {
  items: Explanation[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface ExplanationFilterParams {
  page?: number
  page_size?: number
  subject?: string
  dimension?: string
  curriculum?: string
  level?: string
  keyword?: string
  has_content?: boolean
  knowledge_point_id?: string
  grade?: number
}

// ============ 学习记录类型 ============

export interface LearningRecord {
  id: string
  user_id: string
  explanation_id: string
  progress: number
  time_spent: number
  last_position: number
  status: 'not_started' | 'learning' | 'completed'
  completed_at?: string
  created_at: string
  updated_at: string
}

export interface LearningRecordUpdate {
  progress?: number
  time_spent?: number
  last_position?: number
  status?: 'not_started' | 'learning' | 'completed'
}

export interface LearningProgressStats {
  total_explanations: number
  completed_count: number
  learning_count: number
  not_started_count: number
  total_time_spent: number
  completion_rate: number
}

// ============ 讲解页相关练习（作答闭环）类型 ============

export interface PracticeQuestion {
  id: string
  question_type: 'choice' | 'judgment' | 'fill_blank'
  difficulty?: number
  content: { text?: string; options?: string[] }
}

export interface PracticeFetchResult {
  explanation_id: string
  knowledge_point_id: string
  total: number
  questions: PracticeQuestion[]
}

export interface PracticeAnswerPayload {
  question_id: string
  answer: string
  confidence?: 'sure' | 'unsure' | 'unknown' | null
}

export interface PracticeResultItem {
  question_id: string
  is_correct: number
  correct_answer: string
  analysis?: string
  signal?: string
}

export interface PracticeSubmitResult {
  total: number
  correct_count: number
  mastery_status: string
  mastery_label: string
  /** 后端按「提交即算学过」回写的学习记录状态，用于同步页头进度 */
  learning_status?: 'not_started' | 'learning' | 'completed'
  learning_progress?: number
  results: PracticeResultItem[]
}

// ============ API 函数 ============

export const explanationsApi = {
  /**
   * 获取讲解列表
   */
  async getList(params: ExplanationFilterParams = {}): Promise<ExplanationListResponse> {
    const response = await request.get('/api/v1/explanations', { params })
    return response.data
  },

  /**
   * 获取讲解详情
   */
  async getById(id: string): Promise<Explanation> {
    const response = await request.get(`/api/v1/explanations/${id}`)
    return response.data
  },

  /**
   * 通过知识点ID获取讲解
   * 如果知识点还没有讲解，返回404是预期行为，不需要显示错误通知
   */
  async getByKnowledgePointId(knowledgePointId: string): Promise<Explanation> {
    const response = await request.get(`/api/v1/explanations/by-kp/${knowledgePointId}`, {
      silentErrors: [404]  // 404是预期行为（知识点没有讲解），静默处理
    })
    return response.data
  },

  /**
   * 创建讲解
   */
  async create(data: ExplanationCreate): Promise<Explanation> {
    const response = await request.post('/api/v1/explanations', data)
    return response.data
  },

  /**
   * 更新讲解
   */
  async update(id: string, data: ExplanationUpdate): Promise<Explanation> {
    const response = await request.put(`/api/v1/explanations/${id}`, data)
    return response.data
  },

  /**
   * 删除讲解
   */
  async delete(id: string): Promise<void> {
    await request.delete(`/api/v1/explanations/${id}`)
  },

  // ============ 学习记录相关 ============

  /**
   * 获取学习记录
   */
  async getLearningRecord(explanationId: string): Promise<LearningRecord> {
    const response = await request.get(`/api/v1/explanations/${explanationId}/learning-record`)
    return response.data
  },

  /**
   * 更新学习记录
   */
  async updateLearningRecord(explanationId: string, data: LearningRecordUpdate): Promise<LearningRecord> {
    const response = await request.post(`/api/v1/explanations/${explanationId}/learning-record`, data)
    return response.data
  },

  /**
   * 获取我的学习进度统计
   */
  async getMyLearningProgress(silent = false): Promise<LearningProgressStats> {
    const response = await request.get('/api/v1/explanations/users/me/learning-progress', {
      silentErrors: silent,
    })
    return response.data
  },

  // ============ 讲解页相关练习（作答闭环） ============

  /**
   * 获取本讲解知识点的练习题（脱敏，不含答案）
   */
  async getPractice(explanationId: string): Promise<PracticeFetchResult> {
    const response = await request.get(`/api/v1/explanations/${explanationId}/practice`)
    return response.data
  },

  /**
   * 提交相关练习：判分 + 回写四态掌握画像/错题本
   */
  async submitPractice(explanationId: string, answers: PracticeAnswerPayload[]): Promise<PracticeSubmitResult> {
    const response = await request.post(`/api/v1/explanations/${explanationId}/practice/submit`, { answers })
    return response.data
  },

  // ============ AI 生成相关 ============

  /**
   * AI 批量生成讲解
   */
  async aiGenerate(params: AIGenerateParams): Promise<AIGenerateResult[]> {
    const response = await request.post('/api/v1/explanations/ai-generate', params)
    return response.data
  },

  /**
   * 检查知识点是否有讲解
   */
  async checkExplanationStatus(knowledgePointIds: string[]): Promise<Record<string, boolean>> {
    const response = await request.post('/api/v1/explanations/check-status', { knowledge_point_ids: knowledgePointIds })
    return response.data
  },

  /**
   * AI优化/补充讲解内容
   * @param knowledgePointId 知识点ID
   * @param mode 优化模式：enhance(补充增强)/rewrite(重写)/expand(扩展)
   */
  async aiOptimize(knowledgePointId: string, mode: 'enhance' | 'rewrite' | 'expand' = 'enhance'): Promise<AIOptimizeResult> {
    const response = await request.post('/api/v1/explanations/ai-optimize', {
      knowledge_point_id: knowledgePointId,
      mode
    })
    return response.data
  },
}

export interface AIOptimizeResult {
  knowledge_point_id: string
  knowledge_point_name: string
  explanation: Explanation | null
  success: boolean
  message: string | null
  changes: Record<string, any> | null
}
