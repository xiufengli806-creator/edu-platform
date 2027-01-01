import request from '@/utils/request'

// ============ 课文角色扮演（Phase 3D） ============

// 难度三档：照读（显示英文）/ 半脱稿（只给中文）/ 脱稿（无提示）
export type RoleplayDifficulty = 'read' | 'hint' | 'blind'
// 单词评测状态
export type WordStatus = 'correct' | 'wrong' | 'missing'

export interface RoleplayRole {
  id: string
  name: string
  is_narrator?: boolean
}

export interface RoleplayLine {
  role: string
  en: string
  zh: string
  target_words?: string[]
}

export interface RoleplayText {
  id: string
  title: string
  unit: string | null
  level: string | null
  role_count: number
  line_count: number
  roles: RoleplayRole[]
  last_score: number | null
}

export interface WordResult {
  word: string
  status: WordStatus
  recognized_as?: string
}

export interface LineResult {
  line_index: number
  asr_text: string
  word_results: WordResult[]
  score: number
  retry: boolean
  feedback: string
}

export interface ReviewLine {
  line_index: number
  role: string
  en: string
  zh: string
  asr_text: string
  word_results: WordResult[]
  score: number | null
  recording_file: string | null
  attempts: number
}

export interface ReviewData {
  session_id: string
  title: string
  role_id: string
  difficulty: RoleplayDifficulty
  total_score: number | null
  wrong_words: { word: string; line_index: number }[]
  completed_at: string | null
  lines: ReviewLine[]
  roles: RoleplayRole[]
}

// 课文列表
export async function getRoleplayTexts(level?: string) {
  const response = await request.get('/api/v1/roleplay/texts', { params: level ? { level } : {} })
  return response.data as { texts: RoleplayText[] }
}

// 开始会话（返回完整对话脚本）
export async function startRoleplay(params: {
  text_id: string
  role_id: string
  difficulty: RoleplayDifficulty
}) {
  const response = await request.post('/api/v1/roleplay/start', params)
  return response.data as {
    session_id: string
    title: string
    roles: RoleplayRole[]
    lines: RoleplayLine[]
    role_id: string
    difficulty: RoleplayDifficulty
  }
}

// 提交一句录音（ASR 识别 + 单词级评测）
export async function submitRoleplayLine(sessionId: string, lineIndex: number, wav: Blob) {
  const form = new FormData()
  form.append('line_index', String(lineIndex))
  form.append('audio', wav, `line_${lineIndex}.wav`)
  const response = await request.post(`/api/v1/roleplay/session/${sessionId}/line`, form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 60000,
  })
  return response.data as LineResult
}

// 某句标准发音（系统角色台词/对比播放），返回可直接播放的 Blob URL
export async function fetchLineTTS(sessionId: string, lineIndex: number): Promise<string> {
  const response = await request.get(`/api/v1/roleplay/session/${sessionId}/tts/${lineIndex}`, {
    responseType: 'blob',
    timeout: 30000,
  })
  return URL.createObjectURL(response.data as Blob)
}

// 完成会话（总分 + 错词回流词卡）
export async function finishRoleplay(sessionId: string) {
  const response = await request.post(`/api/v1/roleplay/session/${sessionId}/finish`)
  return response.data as {
    total_score: number
    wrong_words: { word: string; line_index: number }[]
    sentence_count: number
  }
}

// 复盘数据
export async function getRoleplayReview(sessionId: string) {
  const response = await request.get(`/api/v1/roleplay/session/${sessionId}/review`)
  return response.data as ReviewData
}

// 孩子当时的录音回放（带鉴权取回，返回 Blob URL）
export async function fetchRecording(filePath: string): Promise<string> {
  const response = await request.get(`/api/v1/roleplay/recordings/${filePath}`, {
    responseType: 'blob',
    timeout: 30000,
  })
  return URL.createObjectURL(response.data as Blob)
}
