/**
 * 拼音选择游戏 API
 */
import request from '@/utils/request'

export interface PinyinQuizQuestion {
  character_id?: string
  character: string
  correct_pinyin: string
  options: string[]
  answer_index: number
  words?: string[]
  example_sentence?: string | null
}

export interface PinyinQuizResponse {
  questions: PinyinQuizQuestion[]
  total: number
  cycle_scope?: string | null
}

export interface QuizAnswer {
  character_id?: string
  cycle_scope?: string
  character: string
  selected_index: number
  correct: boolean
}

export const pinyinQuizApi = {
  /**
   * 获取拼音选择游戏题目
   */
  async getQuestions(params: {
    grade?: number
    semester?: string
    unit?: string
    character_ids?: string
    count?: number
    track_cycle?: boolean
  } = {}): Promise<PinyinQuizResponse> {
    const response = await request.get('/api/v1/characters/pinyin-quiz', { params })
    return response.data
  },

  /**
   * 提交答案
   */
  async submitAnswers(answers: QuizAnswer[]) {
    const response = await request.post('/api/v1/characters/pinyin-quiz/submit', answers)
    return response.data
  },
}
