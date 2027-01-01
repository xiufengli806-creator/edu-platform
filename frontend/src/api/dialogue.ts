import request from '@/utils/request'

// ============ Types（情景对话模块，复用后端 grammar_topics 载体）============

export interface SceneNode {
  code: string
  name: string
  name_en?: string
  level: number
  description?: string
  status?: string
  status_label?: string
  practice_count?: number
}

export interface BoardSummary {
  code: string
  name: string
  name_en?: string
  icon: string
  description?: string
  total_count: number
  mastered_count: number
  children: SceneNode[]
}

export interface TreeResponse {
  boards: BoardSummary[]
  total_scenes: number
  total_mastered: number
}

export interface SceneDetail {
  code: string
  name: string
  name_en?: string
  board: string
  board_label: string
  level: number
  parent_code?: string
  description?: string
  sections?: Array<{ type: string; title: string; content: string }>
  status: string
  practice_count: number
  correct_count: number
}

export interface DialogueProgress {
  total_scenes: number
  mastered: number
  learning: number
  not_started: number
  total_practice: number
  total_correct: number
  accuracy: number
}

export interface ChallengeQuestion {
  id: string
  question_type: string
  content: {
    text: string
    options?: Record<string, string>
    answer?: string
    explanation?: string
    sub_type?: string
    domain?: string
    dialogue_topic_codes?: string[]
    audio_text?: string
  }
  difficulty: number
  scene_code?: string
  scene_name?: string
}

export interface ChallengeStartResponse {
  session_id: string
  questions: ChallengeQuestion[]
  total_count: number
  scene_names: string[]
}

export interface ChallengeResult {
  session_id: string
  total_count: number
  correct_count: number
  accuracy: number
  passed: boolean
  stars: number
  details: Array<{
    question_id: string
    student_answer: string
    correct_answer: string
    is_correct: number
    explanation: string
  }>
}

// ============ API Calls ============

/** 获取情景对话场景树（含学习进度） */
export async function getDialogueTree(): Promise<TreeResponse> {
  const res = await request.get('/api/v1/dialogue/tree')
  return res.data
}

/** 获取场景详情（四维讲解） */
export async function getSceneDetail(code: string): Promise<SceneDetail> {
  const res = await request.get(`/api/v1/dialogue/scenes/${code}`)
  return res.data
}

/** 获取学习进度统计 */
export async function getDialogueProgress(): Promise<DialogueProgress> {
  const res = await request.get('/api/v1/dialogue/progress')
  return res.data
}

/** 开始对话闯关 */
export async function startDialogueChallenge(
  sceneCodes?: string[],
  questionCount = 8
): Promise<ChallengeStartResponse> {
  const res = await request.post('/api/v1/dialogue/challenge/start', {
    scene_codes: sceneCodes && sceneCodes.length ? sceneCodes : null,
    question_count: questionCount,
  })
  return res.data
}

/** 提交闯关答案 */
export async function submitDialogueChallenge(
  sessionId: string,
  answers: Array<{ question_id: string; answer: string }>
): Promise<ChallengeResult> {
  const res = await request.post('/api/v1/dialogue/challenge/submit', {
    session_id: sessionId,
    answers,
  })
  return res.data
}
