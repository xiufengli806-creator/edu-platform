import request from '@/utils/request'

// 门户统计数据
export interface PortalStats {
  user_count?: number
  class_count?: number
  question_count?: number
  knowledge_count?: number
  textbook_count?: number
  today_active?: number
  pending_submissions?: number
  assignment_count?: number
  pending_assignments?: number
  completed_submissions?: number
  bound_students?: number
}

// 活动记录
export interface Activity {
  type: string
  title: string
  description: string
  time: string | null
}

// 获取门户统计数据
export async function getPortalStats(): Promise<PortalStats> {
  const response = await request.get('/api/v1/portal/stats')
  return response.data
}

// 获取最近活动
export async function getRecentActivities(): Promise<Activity[]> {
  const response = await request.get('/api/v1/portal/activities')
  return response.data
}

export interface DailyLearningDay {
  date: string
  words: number
  characters: number
  math_questions: number
  math_correct: number
}

export interface DailyLearningStudent {
  id: string
  name: string
  days: DailyLearningDay[]
}

export async function getDailyLearning(): Promise<DailyLearningStudent[]> {
  const response = await request.get<{ students: DailyLearningStudent[] }>('/api/v1/analytics/daily-learning')
  return response.data.students
}
