import request from '@/utils/request'
import type { PinyinQuizQuestion } from './pinyinQuiz'

export interface PinyinLessonProgress {
  current_item: number
  completed: boolean
  best_score: number
  attempt_count: number
}

export interface PinyinOverview {
  lessons: Record<string, PinyinLessonProgress>
  completed_lesson_ids: string[]
  best_score: number
  pending_mistakes: number
  due_reviews: number
  reading_attempt_count: number
  reading_best_score: number
  weak_areas: Array<{ lesson_id: string; mistakes: number }>
  growth: PinyinGrowth
}

export interface PinyinLessonItem {
  symbol: string
  example: string
  examplePinyin: string
  cue: string
  tip: string
  kind: 'initial' | 'final' | 'tone' | 'rule' | 'whole' | 'syllable'
}

export interface PinyinLesson {
  id: string
  order: number
  title: string
  kicker: string
  description: string
  preview: string
  color: string
  items: PinyinLessonItem[]
}

export interface ConfusionGroup {
  id: string
  title: string
  symbols: string[]
  tip: string
  examples: [string, string][]
}

export interface PinyinGrowth {
  streak_days: number
  today_points: number
  total_points: number
  tasks: Array<{ id: string; label: string; current: number; target: number }>
  badges: Array<{ id: string; name: string; icon: string }>
}

export interface PinyinAttemptAnswer {
  character: string
  correct_pinyin: string
  selected_pinyin?: string
  correct: boolean
}

export interface PinyinMistakeQuestion extends PinyinQuizQuestion {
  mistake_id: string
  mistake_count: number
}

export interface PinyinCheckItem {
  key: string
  label: string
  tip: string
}

export interface ReadingEvaluation {
  id: string
  /** 目标内容识别匹配度 */
  score: number
  score_label: string
  passed: boolean
  feedback: string
  recognized_text: string
  best_score: number
  check_items: PinyinCheckItem[]
  scoring_note: string
}

export const pinyinLearningApi = {
  async getCatalog(): Promise<{ version: number; lessons: PinyinLesson[]; confusion_groups: ConfusionGroup[] }> {
    const response = await request.get('/api/v1/pinyin/catalog')
    return response.data
  },

  async getOverview(): Promise<PinyinOverview> {
    const response = await request.get('/api/v1/pinyin/overview')
    return response.data
  },

  async updateProgress(lessonId: string, data: { current_item: number; completed: boolean; best_score?: number }) {
    const response = await request.put(`/api/v1/pinyin/progress/${lessonId}`, data)
    return response.data
  },

  async submitQuiz(data: { lesson_id?: string; mode: 'lesson' | 'practice' | 'mistakes' | 'confusion' | 'daily'; answers: PinyinAttemptAnswer[] }) {
    const response = await request.post('/api/v1/pinyin/quiz-attempts', data)
    return response.data
  },

  async getMistakes(limit = 10): Promise<{ questions: PinyinMistakeQuestion[]; total: number }> {
    const response = await request.get('/api/v1/pinyin/mistakes', { params: { limit } })
    return response.data
  },

  async getConfusionPractice(groupId?: string): Promise<{ questions: PinyinQuizQuestion[]; total: number; groups: ConfusionGroup[] }> {
    const response = await request.get('/api/v1/pinyin/confusion-practice', { params: { group_id: groupId } })
    return response.data
  },

  async submitReading(data: { lesson_id: string; item_symbol: string; target_text: string; recognized_text: string }): Promise<ReadingEvaluation> {
    const response = await request.post('/api/v1/pinyin/reading-attempts', data)
    return response.data
  },
}
