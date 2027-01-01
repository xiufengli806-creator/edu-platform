import request from '@/utils/request'

// ============ 英语听写 ============

export interface DictationKPItem {
  id: string
  name: string
  unit: string | null
  level: string | null
  dimension: string
  dimension_label: string
  item_count: number
}

export interface DictationLevelGroup {
  level: string
  level_label: string
  points: DictationKPItem[]
}

export interface DictationPreviewItem {
  index: number
  text: string
  meaning: string
  phonetic: string
}

export interface DictationPracticeItem {
  index: number
  knowledge_point_id: string
  item_index: number
  // 单词模式
  word?: string
  phonetic?: string
  meaning?: string
  example?: string
  // 句子模式
  text?: string
  words?: Array<{
    word: string
    phonetic: string
    pos: string
    meaning_cn: string
    role: string
  }>
}

export interface DictationSessionCreated {
  session_id: string
  mode: string
  total_count: number
  knowledge_points: Array<{ id: string; name: string }>
  items: DictationPracticeItem[]
}

export interface DictationResult {
  session_id: string
  mode: string
  total_count: number
  correct_count: number
  accuracy: number
  duration_seconds: number
  items: Array<{
    index: number
    word?: string
    text?: string
    meaning?: string
    phonetic?: string
    student_answer: string
    is_correct: number
    word_results?: Array<{ word: string; student_answer: string; is_correct: number }>
    hint_used: boolean
  }>
  submitted_at?: string
}

export interface DictationStats {
  total_sessions: number
  total_items: number
  total_correct: number
  overall_accuracy: number
  word_stats: { sessions: number; items: number; correct: number; accuracy: number }
  sentence_stats: { sessions: number; items: number; correct: number; accuracy: number }
  recent_sessions: Array<{
    session_id: string
    mode: string
    total_count: number
    correct_count: number
    accuracy: number
    created_at: string
  }>
}

/** 获取可选知识点列表 */
export async function getDictationKnowledgePoints(level?: string, dimension?: string) {
  const params: Record<string, string> = {}
  if (level) params.level = level
  if (dimension) params.dimension = dimension
  const res = await request.get('/api/v1/dictation/knowledge-points', { params })
  return res.data as { levels: DictationLevelGroup[] }
}

/** 预览知识点内容 */
export async function previewKnowledgePoint(kpId: string) {
  const res = await request.get(`/api/v1/dictation/knowledge-points/${kpId}/preview`)
  return res.data as {
    id: string
    name: string
    unit: string | null
    level: string | null
    dimension: string
    items: DictationPreviewItem[]
  }
}

/** 创建听写会话 */
export async function createDictationSession(
  knowledgePointIds: string[],
  mode: 'word' | 'sentence',
  itemCount = 10
) {
  const res = await request.post('/api/v1/dictation/sessions', {
    knowledge_point_ids: knowledgePointIds,
    mode,
    item_count: itemCount,
  })
  return res.data as DictationSessionCreated
}

/** 获取会话详情 */
export async function getDictationSession(sessionId: string) {
  const res = await request.get(`/api/v1/dictation/sessions/${sessionId}`)
  return res.data
}

/** 提交听写答案 */
export async function submitDictation(
  sessionId: string,
  answers: Array<{ item_index: number; student_answer: string; hint_used: boolean }>,
  durationSeconds: number
) {
  const res = await request.post(`/api/v1/dictation/sessions/${sessionId}/submit`, {
    answers,
    duration_seconds: durationSeconds,
  })
  return res.data as {
    session_id: string
    total_count: number
    correct_count: number
    accuracy: number
    duration_seconds: number
  }
}

/** 获取听写结果 */
export async function getDictationResult(sessionId: string) {
  const res = await request.get(`/api/v1/dictation/sessions/${sessionId}/result`)
  return res.data as DictationResult
}

/** 听写统计 */
export async function getDictationStats() {
  const res = await request.get('/api/v1/dictation/stats')
  return res.data as DictationStats
}
