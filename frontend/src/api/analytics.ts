/**
 * Analytics API for learning reports
 */
import request from '@/utils/request'

export interface LearningSummary {
  total_assignments: number
  average_score: number
  total_mistakes: number
  mastered_mistakes: number
  mastery_rate: number
}

export interface KnowledgeMastery {
  knowledge_point_id: string
  knowledge_point_name: string
  total_questions: number
  wrong_count: number
  mastered_count: number
  mastery_level: number
  mastery_rate: number
}

export interface ScoreTrend {
  week: string
  average_score: number
  assignment_count: number
}

export interface RecentSubmission {
  id: string
  assignment_id: string
  score: number
  submitted_at: string | null
}

export interface StudentReport {
  summary: LearningSummary
  knowledge_mastery: KnowledgeMastery[]
  score_trend: ScoreTrend[]
  recent_submissions: RecentSubmission[]
}

export interface StudentRanking {
  student_id: string
  student_name: string
  average_score: number
  submission_count: number
}

export interface ClassReport {
  class_info: {
    id: string
    name: string
  }
  summary: {
    total_students: number
    average_score: number
    total_submissions: number
    submission_rate: number
  }
  student_rankings: StudentRanking[]
}

export interface ChildInfo {
  student_id: string
  name: string
  username: string
  total_mistakes: number
  recent_submissions: number
}

export interface MistakeSummary {
  total: number
  mastered: number
  pending: number
  mastery_rate: number
}

/**
 * Get current student's learning report
 */
export async function getMyReport(
  startDate?: string,
  endDate?: string
): Promise<StudentReport> {
  const params = new URLSearchParams()
  if (startDate) params.append('start_date', startDate)
  if (endDate) params.append('end_date', endDate)
  
  const query = params.toString() ? `?${params.toString()}` : ''
  const response = await request.get(`/api/v1/analytics/reports/me${query}`)
  return response.data
}

/**
 * Get a specific student's report (teacher/parent only)
 */
export async function getStudentReport(
  studentId: string,
  startDate?: string,
  endDate?: string
): Promise<StudentReport> {
  const params = new URLSearchParams()
  if (startDate) params.append('start_date', startDate)
  if (endDate) params.append('end_date', endDate)
  
  const query = params.toString() ? `?${params.toString()}` : ''
  const response = await request.get(`/api/v1/analytics/reports/student/${studentId}${query}`)
  return response.data
}

/**
 * Get class report (teacher only)
 */
export async function getClassReport(
  classId: string,
  startDate?: string,
  endDate?: string
): Promise<ClassReport> {
  const params = new URLSearchParams()
  if (startDate) params.append('start_date', startDate)
  if (endDate) params.append('end_date', endDate)
  
  const query = params.toString() ? `?${params.toString()}` : ''
  const response = await request.get(`/api/v1/analytics/reports/class/${classId}${query}`)
  return response.data
}

/**
 * Get mistake summary for current student
 */
export async function getMistakeSummary(): Promise<MistakeSummary> {
  const response = await request.get('/api/v1/analytics/mistakes/summary')
  return response.data
}

/**
 * Get parent's children
 */
export async function getMyChildren(): Promise<{ children: ChildInfo[] }> {
  const response = await request.get('/api/v1/parent/children')
  return response.data
}

/**
 * Bind a student to parent
 */
export async function bindStudent(studentUsername: string): Promise<{
  success: boolean
  message: string
  student?: { student_id: string; name: string }
}> {
  const response = await request.post(`/api/v1/parent/bind?student_username=${encodeURIComponent(studentUsername)}`)
  return response.data
}

/**
 * Unbind a student from parent
 */
export async function unbindStudent(studentId: string): Promise<{
  success: boolean
  message: string
}> {
  const response = await request.delete(`/api/v1/parent/unbind/${studentId}`)
  return response.data
}

// Recommendation types (v2.0 假会优先)
export interface RecommendedQuestion {
  id: string
  question_type: string
  difficulty: number
  subject: string
  content: any
  reason: string
  reason_type: string       // false_mastery / fuzzy / blank_prerequisite / weak_area
  mastery_status: string    // false_mastery / fuzzy / blank_prerequisite
  priority_score: number    // 优先级分数
  knowledge_point_name: string
  // 兼容旧字段
  mastery_level?: number
  wrong_count?: number
}

export interface WeakKnowledgePoint {
  knowledge_point_id: string
  knowledge_point_name: string
  status: string            // false_mastery / fuzzy / blank_prerequisite
  priority_score: number
  reason: string
  // 兼容旧字段
  wrong_count?: number
  mastery_level?: number
}

export interface RecommendationResult {
  recommendations: RecommendedQuestion[]
  weak_knowledge_points: WeakKnowledgePoint[]
  total_recommended: number
  message?: string
  profile_id?: string | null
  open_checkpoint_kp_ids?: string[]
}

export interface PracticeQuestion {
  id: string
  question_type: string
  difficulty: number
  subject: string
  content: any
  knowledge_point: string
}

export interface PracticeSet {
  questions: PracticeQuestion[]
  total: number
  message?: string
}

/**
 * Get personalized practice recommendations
 */
export async function getRecommendations(
  limit: number = 10,
  minDifficulty?: number,
  maxDifficulty?: number
): Promise<RecommendationResult> {
  const params = new URLSearchParams()
  params.append('limit', limit.toString())
  if (minDifficulty !== undefined) params.append('min_difficulty', minDifficulty.toString())
  if (maxDifficulty !== undefined) params.append('max_difficulty', maxDifficulty.toString())
  
  const response = await request.get(`/api/v1/analytics/recommendations?${params.toString()}`)
  return response.data
}

/**
 * Get a practice set for specific or auto-selected knowledge points
 */
export async function getPracticeSet(
  count: number = 10,
  knowledgePointIds?: string[]
): Promise<PracticeSet> {
  const params = new URLSearchParams()
  params.append('count', count.toString())
  if (knowledgePointIds && knowledgePointIds.length > 0) {
    params.append('knowledge_point_ids', knowledgePointIds.join(','))
  }
  
  const response = await request.get(`/api/v1/analytics/practice-set?${params.toString()}`)
  return response.data
}

// ============ 知识点档案（认知画像） ============

export interface KpProfileItem {
  knowledge_point_id: string
  name: string
  subject: string
  dimension: string | null
  status: string  // mastered=真会, false_mastery=假会, fuzzy=模糊, blank=空白（展示层含时间衰减）
  decayed?: boolean  // 真会超过保鲜期降为模糊（"该复习了"）
  total_count: number
  correct_count: number
  wrong_count: number
  confident_wrong_count: number
  unsure_count: number
  unknown_count: number
  lucky_guess_count: number
  updated_at: string | null
}

export interface KpProfileListResponse {
  items: KpProfileItem[]
  status_counts: Record<string, number>
  total: number
}

export interface KpQuestionItem {
  question_id: string
  submission_id: string
  question_type: string
  text: string
  is_correct: number
  confidence: string | null
  score: number
  max_score: number
  answered_at: string | null
}

export interface KpProfileDetail {
  knowledge_point: {
    id: string
    name: string
    subject: string
    dimension: string | null
    description: string | null
  }
  mastery: {
    status: string
    total_count: number
    correct_count: number
    wrong_count: number
    confident_wrong_count: number
    unsure_count: number
    unknown_count: number
    lucky_guess_count: number
    recent_results: { correct: number; confidence: string | null; at: string }[]
    ai_advice: string | null
    updated_at: string | null
  } | null
  questions: KpQuestionItem[]
}

/**
 * 获取当前学生的知识点档案列表
 */
export async function getKpProfileList(subject?: string, status?: string): Promise<KpProfileListResponse> {
  const params = new URLSearchParams()
  if (subject) params.append('subject', subject)
  if (status) params.append('status', status)
  const query = params.toString() ? `?${params.toString()}` : ''
  const response = await request.get(`/api/v1/analytics/kp-profile${query}`)
  return response.data
}

/**
 * 获取单个知识点档案详情
 */
export async function getKpProfileDetail(kpId: string): Promise<KpProfileDetail> {
  const response = await request.get(`/api/v1/analytics/kp-profile/${kpId}`)
  return response.data
}

/**
 * 按需生成知识点AI学习建议
 */
export async function generateKpAdvice(kpId: string): Promise<{ advice: string; cached: boolean }> {
  const response = await request.post(`/api/v1/analytics/kp-profile/${kpId}/ai-advice`)
  return response.data
}

// ============ AI 诊断报告可见性（2C-3：家长/教师端） ============

export interface StudentDiagnosisItem {
  id: string
  submission_id: string
  question_id: string
  question_text: string
  subject: string | null
  confidence: string | null // sure/unsure/unknown; null=未标记
  is_correct: number // 0=错误, 1=正确, 2=部分正确
  content: {
    reading_guide?: string
    solution_ideas?: string
    knowledge_points?: string
    standard_process?: string
    cognitive_diagnosis?: string
    suggestions?: string
  } | null
  created_at: string | null
}

/**
 * 查看指定学生的 AI 认知诊断报告列表（超管任意/教师限同班/家长限绑定孩子）
 */
export async function getStudentDiagnoses(studentId: string, limit = 30): Promise<{ items: StudentDiagnosisItem[]; total: number }> {
  const response = await request.get(`/api/v1/analytics/diagnoses/student/${studentId}?limit=${limit}`)
  return response.data
}
