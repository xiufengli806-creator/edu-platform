import request from '@/utils/request'

// ============ 英语听力练习 ============

export interface ListeningNode {
  id: string
  code: string
  name: string
  parent: string
  description: string
  available_count: number
}

export interface ListeningLevel {
  level: number            // 1 基础 / 2 进阶 / 3 挑战
  name: string
  description: string
  available_count: number
}

export interface ListeningTree {
  types: ListeningNode[]
  skills: ListeningNode[]
  levels: ListeningLevel[]
}

export interface ListeningQuestion {
  q_index: number
  question_id: string
  question_type: 'choice' | 'judgment' | 'fill_blank' | string
  text: string
  options?: Record<string, string>
  images?: string[]
  sub_type?: string
  // 提交后回填
  student_answer?: string
  correct?: string
  explanation?: string
  is_correct?: number
}

export interface ListeningGroup {
  group_index: number
  group_id: string | null
  audio_text: string
  audio_plays: number
  is_dialogue?: boolean
  questions: ListeningQuestion[]
}

export interface ListeningSessionCreated {
  session_id: string
  total_count: number
  group_count: number
  items: ListeningGroup[]
}

export interface ListeningSessionDetail {
  session_id: string
  status: string
  total_count: number
  correct_count: number
  accuracy: number
  duration_seconds: number
  items: ListeningGroup[]
}

export interface ListeningSubmitResult {
  session_id: string
  total_count: number
  correct_count: number
  accuracy: number
  duration_seconds: number
  items: ListeningGroup[]
}

export interface ListeningCheckResult {
  question_id: string
  is_correct: number      // 1 正确 / 0 错误
  correct: string         // 正确答案（选项字母 / 判断 / 填空文本）
  explanation: string     // 解析（答错时展示"为什么错"）
}

export interface ListeningHistoryItem {
  session_id: string
  total_count: number
  correct_count: number
  accuracy: number
  duration_seconds: number
  created_at: string
}

/** 听力知识点树（题型轴 + 能力轴） */
export async function getListeningTree() {
  const res = await request.get('/api/v1/listening/tree')
  return res.data as ListeningTree
}

/** 创建听力会话（kpIds 与 level 均为空 = 综合·全部难度，从整库随机抽题） */
export async function createListeningSession(
  kpIds: string[],
  maxGroups = 4,
  level: number | null = null,
) {
  const res = await request.post('/api/v1/listening/sessions', {
    kp_ids: kpIds,
    max_groups: maxGroups,
    level,
  })
  return res.data as ListeningSessionCreated
}

/** 获取会话（练习页用：不含判分字段；结果页可读取下方扩展字段） */
export async function getListeningSession(sessionId: string) {
  const res = await request.get(`/api/v1/listening/sessions/${sessionId}`)
  return res.data as ListeningSessionDetail
}

/** 提交判分 */
export async function submitListeningSession(
  sessionId: string,
  answers: Array<{ question_id: string; student_answer: string }>,
  durationSeconds: number,
) {
  const res = await request.post(`/api/v1/listening/sessions/${sessionId}/submit`, {
    answers,
    duration_seconds: durationSeconds,
  })
  return res.data as ListeningSubmitResult
}

/** 单题即时判分（练习流：提交一题→返回正误+正确答案+解析） */
export async function checkListeningAnswer(
  sessionId: string,
  questionId: string,
  studentAnswer: string,
) {
  const res = await request.post(`/api/v1/listening/sessions/${sessionId}/check`, {
    question_id: questionId,
    student_answer: studentAnswer,
  })
  return res.data as ListeningCheckResult
}

/** 历史记录 */
export async function getListeningHistory(limit = 10) {
  const res = await request.get('/api/v1/listening/history', { params: { limit } })
  return res.data as { sessions: ListeningHistoryItem[] }
}
