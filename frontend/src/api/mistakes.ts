/**
 * Mistakes API for student mistake records
 */
import request from '../utils/request'

export interface MistakeRecord {
  id: string
  question_id: string
  question_type: string | null
  question_content: Record<string, unknown> | null
  wrong_answer: string | null
  correct_answer: string | null
  confidence?: string | null  // 作答时自信度: sure/unsure/unknown
  entry_reason?: string  // 入本原因: wrong=答错, lucky_guess=蒙对
  mastery_level: number
  review_count: number
  correct_count: number
  first_wrong_at: string | null
  last_review_at: string | null
  notes: string | null
  is_mastered: boolean
  created_at: string
}

export interface MistakeListResponse {
  items: MistakeRecord[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface MistakeStatistics {
  total: number
  mastered: number
  not_mastered: number
  by_mastery: Record<string, number>
  by_subject: Record<string, number>
}

export interface SimilarQuestion {
  id: string
  subject: string
  question_type: string
  difficulty: number
  content: Record<string, unknown>
}

/**
 * Get student's mistake records
 */
export async function getMistakes(params?: {
  subject?: string
  mastery_level?: number
  page?: number
  page_size?: number
}): Promise<MistakeListResponse> {
  const response = await request.get('/api/v1/mistakes', { params })
  return response.data
}

/**
 * Get mistake statistics
 */
export async function getMistakeStatistics(): Promise<MistakeStatistics> {
  const response = await request.get('/api/v1/mistakes/statistics')
  return response.data
}

/**
 * Get mistake by ID
 */
export async function getMistake(mistakeId: string): Promise<MistakeRecord> {
  const response = await request.get(`/api/v1/mistakes/${mistakeId}`)
  return response.data
}

/**
 * Update mistake notes
 */
export async function updateMistake(mistakeId: string, notes: string): Promise<MistakeRecord> {
  const response = await request.patch(`/api/v1/mistakes/${mistakeId}`, { notes })
  return response.data
}

/**
 * Submit a review for a mistake
 */
export async function submitReview(mistakeId: string, isCorrect: boolean): Promise<MistakeRecord> {
  const response = await request.post(`/api/v1/mistakes/${mistakeId}/review`, { is_correct: isCorrect })
  return response.data
}

/**
 * Delete a mistake record
 */
export async function deleteMistake(mistakeId: string): Promise<void> {
  await request.delete(`/api/v1/mistakes/${mistakeId}`)
}

/**
 * Get similar questions for a mistake
 */
export async function getSimilarQuestions(mistakeId: string, limit?: number): Promise<SimilarQuestion[]> {
  const response = await request.get(`/api/v1/mistakes/${mistakeId}/similar`, { params: { limit } })
  return response.data
}
