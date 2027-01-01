import request from '@/utils/request'

// ============ 交互词卡（Phase 3B） ============

// 掌握等级四档
export type CardLevel = 'instant' | 'hint1' | 'hint2plus' | 'unknown'
// 语义宽判结论
export type JudgeVerdict = 'correct' | 'close' | 'wrong'

// 单张词卡
export interface WordCard {
  knowledge_point_id: string
  knowledge_point_name: string
  unit: string | null
  item_index: number
  word: string
  phonetic: string | null
  meaning: string
  example: string | null
  is_review: boolean
  mastery_level: CardLevel | null
  learn_count: number
}

// 学习包
export interface WordCardPack {
  knowledge_point_id: string
  name: string
  total: number
  learned: number
  due: number
  sample_words: string[]
}

export interface PackUnit {
  unit: string
  packs: WordCardPack[]
}

// 今日概览
export interface TodayOverview {
  due_count: number
  learned_total: number
  sample_words: string[]
}

// 学习包列表
export async function getWordCardPacks() {
  const response = await request.get('/api/v1/wordcards/packs')
  return response.data as { units: PackUnit[] }
}

// 今日待复习概览
export async function getTodayOverview() {
  const response = await request.get('/api/v1/wordcards/today')
  return response.data as TodayOverview
}

// 领取一轮卡片（learn=学指定包 / review=今日复习）
export async function getCardQueue(params: {
  knowledge_point_id?: string
  mode: 'learn' | 'review'
  round_size?: number
}) {
  const response = await request.post('/api/v1/wordcards/queue', params)
  return response.data as { cards: WordCard[]; mode: string; pack_name?: string }
}

// 中文口答语义宽判
export async function judgeMeaning(params: {
  word: string
  meaning: string
  example?: string | null
  child_answer: string
}) {
  const response = await request.post('/api/v1/wordcards/judge', params, { timeout: 40000 })
  return response.data as { verdict: JudgeVerdict; feedback: string }
}

// 提交单卡结果
export async function submitCard(params: {
  knowledge_point_id: string
  item_index: number
  word: string
  level: CardLevel
  hints_used: number
}) {
  const response = await request.post('/api/v1/wordcards/submit', params)
  return response.data as {
    level: CardLevel
    level_label: string
    requeue: boolean
    next_review_at: string
    streak: number
  }
}

// ============ 数字人自由问答（Phase 3C） ============

// 对话轮次（前端维护历史，随请求传递）
export interface AskTurn {
  role: 'child' | 'teacher'
  content: string
}

// 向数字人小老师提问
export async function askTeacher(params: {
  word: string
  meaning: string
  example?: string | null
  knowledge_point_id?: string | null
  question: string
  history?: AskTurn[]
}) {
  const response = await request.post('/api/v1/wordcards/ask', params, { timeout: 45000 })
  return response.data as { answer: string; suggestions: string[] }
}
