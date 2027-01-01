import request from '@/utils/request'

// ============ 英语随手练（Phase 3A） ============

// 掌握状态四态
export type MasteryStatus = 'mastered' | 'false_mastery' | 'fuzzy' | 'blank'
// 自信度
export type Confidence = 'sure' | 'unsure' | 'unknown'
// 复盘信号
export type ReviewSignal = 'normal' | 'lucky_guess' | 'confident_wrong'

// 薄弱知识点（回流卡片）
export interface WeakPoint {
  knowledge_point_id: string
  name: string
  dimension: string
  dimension_label: string
  unit: string | null
  status: MasteryStatus
  status_label: string
  total_count: number
  correct_count: number
}

// 会话简要信息
export interface SessionBrief {
  id: string
  status: 'in_progress' | 'submitted' | 'reviewed'
  total_count: number
  correct_count: number
  knowledge_point_names: string[]
  created_at: string | null
}

// 可选知识点
export interface PracticeKnowledgePoint {
  id: string
  name: string
  unit: string | null
  level: string | null
  dimension: string
  dimension_label: string
  question_count?: number
}

export interface LevelGroup {
  level: string
  level_label: string
  points: PracticeKnowledgePoint[]
}

// 兼容旧名
export type DimensionGroup = LevelGroup

// 英语乐园首页数据
export interface PracticeOverview {
  weak_points: WeakPoint[]
  pending_review: SessionBrief[]
  recent_sessions: SessionBrief[]
  knowledge_points: DimensionGroup[]
  recommended: string[]
}

// 练习题目（答题阶段，不含答案）
export interface PracticeQuestion {
  id: string
  question_type: 'choice' | 'judgment' | 'fill_blank'
  content: {
    text: string
    options?: string[]
    word_bank?: string[]
    sub_type?: string
  }
  difficulty: number
}

// 发起练习返回
export interface SessionCreated {
  session_id: string
  knowledge_points: Array<{ id: string; name: string }>
  questions: PracticeQuestion[]
}

// 复盘页单题（四要素）
export interface ReviewItem extends PracticeQuestion {
  answer: { correct: string }
  analysis: string | null
  student_answer: string | null
  is_correct: number
  confidence: Confidence | null
  signal: ReviewSignal
  has_diagnosis: boolean
  knowledge_points: Array<{
    id: string
    name: string
    status: MasteryStatus
    status_label: string
  }>
}

// 复盘页数据
export interface ReviewData {
  session_id: string
  status: string
  total_count: number
  correct_count: number
  lucky_guess_count: number
  confident_wrong_count: number
  items: ReviewItem[]
}

// AI错因诊断内容
export interface DiagnosisContent {
  reading_guide?: string
  solution_ideas?: string
  knowledge_points?: string[]
  standard_process?: string
  cognitive_diagnosis?: string
  suggestions?: string
}

// 英语乐园首页数据
// lite=true 时后端跳过 knowledge_points 大数组（含 content_items，可达数百 KB），
// 仅供首页角标/横幅/最近练习快速渲染；手动练习选单页需传 false 取完整数据
export async function getPracticeOverview(lite = false) {
  const response = await request.get('/api/v1/practice/overview', { params: lite ? { lite: 1 } : {} })
  return response.data as PracticeOverview
}

// 发起随手练（题库不足时后端会调AI补题，耗时较长）
export async function createPracticeSession(knowledgePointIds: string[], questionCount = 5) {
  const response = await request.post(
    '/api/v1/practice/sessions',
    { knowledge_point_ids: knowledgePointIds, question_count: questionCount },
    { timeout: 120000 }
  )
  return response.data as SessionCreated
}

// 获取会话与题目（刷新续答）
export async function getPracticeSession(sessionId: string) {
  const response = await request.get(`/api/v1/practice/sessions/${sessionId}`)
  return response.data as SessionCreated & { status: string }
}

// 提交答案
export async function submitPracticeSession(
  sessionId: string,
  answers: Array<{ question_id: string; answer: string; confidence: Confidence | null }>
) {
  const response = await request.post(`/api/v1/practice/sessions/${sessionId}/submit`, { answers })
  return response.data as { session_id: string; total_count: number; correct_count: number }
}

// 复盘数据
export async function getPracticeReview(sessionId: string) {
  const response = await request.get(`/api/v1/practice/sessions/${sessionId}/review`)
  return response.data as ReviewData
}

// 单题AI错因诊断（结果会缓存）
export async function getQuestionDiagnosis(sessionId: string, questionId: string) {
  const response = await request.post(
    `/api/v1/practice/sessions/${sessionId}/questions/${questionId}/diagnosis`,
    {},
    { timeout: 120000 }
  )
  return response.data as { cached: boolean; content: DiagnosisContent }
}

// 完成复盘
export async function finishPracticeReview(sessionId: string) {
  const response = await request.post(`/api/v1/practice/sessions/${sessionId}/finish-review`)
  return response.data as { session_id: string; status: string }
}

// ============ 练习档案统计 ============

export interface DailyStat {
  date: string
  count: number
  correct: number
  accuracy: number
}

export interface WeakTop5Item {
  id: string
  name: string
  unit: string | null
  dimension: string
  dimension_label: string
  total_count: number
  correct_count: number
  accuracy: number
  status: string
  status_label: string
}

export interface UnitProgress {
  unit: string
  total: number
  mastered: number
  learning: number
  unstarted: number
}

export interface PracticeStatsSummary {
  total_sessions: number
  total_questions: number
  total_correct: number
  overall_accuracy: number
  daily_stats: DailyStat[]
  weak_top5: WeakTop5Item[]
  unit_progress: UnitProgress[]
}

export async function getPracticeStats() {
  const response = await request.get('/api/v1/practice/stats-summary')
  return response.data as PracticeStatsSummary
}
