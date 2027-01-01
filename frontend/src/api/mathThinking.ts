import request from '@/utils/request'
import type { ThinkingProgressState } from '@/types/mathThinking'
import type { ThinkingCardCourse } from '@/types/mathThinkingCards'
import type { MathThinkingStudyCourse } from '@/types/mathThinkingStudy'

export interface ThinkingProgressResponse extends ThinkingProgressState {
  syncedAt: string
}

export async function getMathThinkingProgress(): Promise<ThinkingProgressResponse> {
  const response = await request.get('/api/v1/math-thinking/progress', { silentErrors: true })
  return response.data
}

export async function syncMathThinkingProgress(
  progress: ThinkingProgressState,
): Promise<ThinkingProgressResponse> {
  const response = await request.put('/api/v1/math-thinking/progress', progress, { silentErrors: true })
  return response.data
}

export interface ThinkingCardCourseVersion {
  id: string
  courseId: string
  version: number
  status: 'draft' | 'published' | 'archived'
  content: ThinkingCardCourse
  updatedAt: string
  publishedAt: string | null
}

export async function getPublishedThinkingCardCourses(): Promise<ThinkingCardCourseVersion[]> {
  const response = await request.get('/api/v1/math-thinking/card-courses', { silentErrors: true })
  return response.data
}

export async function getThinkingCardCourseVersions(): Promise<ThinkingCardCourseVersion[]> {
  const response = await request.get('/api/v1/math-thinking/card-courses/admin')
  return response.data
}

export async function saveThinkingCardCourseDraft(content: ThinkingCardCourse): Promise<ThinkingCardCourseVersion> {
  const response = await request.post('/api/v1/math-thinking/card-courses/drafts', { content })
  return response.data
}

export async function publishThinkingCardCourse(courseId: string): Promise<ThinkingCardCourseVersion> {
  const response = await request.post(`/api/v1/math-thinking/card-courses/${courseId}/publish`)
  return response.data
}

export async function rollbackThinkingCardCourse(courseId: string, version: number): Promise<ThinkingCardCourseVersion> {
  const response = await request.post(`/api/v1/math-thinking/card-courses/${courseId}/rollback/${version}`)
  return response.data
}

export interface ThinkingStudyCourseVersion {
  id: string
  courseId: string
  version: number
  status: 'draft' | 'published' | 'archived'
  content: MathThinkingStudyCourse
  updatedAt: string
  publishedAt: string | null
}

export async function getPublishedThinkingStudyCourses(): Promise<ThinkingStudyCourseVersion[]> {
  const response = await request.get('/api/v1/math-thinking/card-courses', { silentErrors: true })
  return response.data
}

export async function getThinkingStudyCourseVersions(): Promise<ThinkingStudyCourseVersion[]> {
  const response = await request.get('/api/v1/math-thinking/card-courses/admin')
  return response.data
}

export async function saveThinkingStudyCourseDraft(content: MathThinkingStudyCourse): Promise<ThinkingStudyCourseVersion> {
  const response = await request.post('/api/v1/math-thinking/card-courses/drafts', { content })
  return response.data
}

export async function publishThinkingStudyCourse(courseId: string): Promise<ThinkingStudyCourseVersion> {
  const response = await request.post(`/api/v1/math-thinking/card-courses/${courseId}/publish`)
  return response.data
}

export async function rollbackThinkingStudyCourse(courseId: string, version: number): Promise<ThinkingStudyCourseVersion> {
  const response = await request.post(`/api/v1/math-thinking/card-courses/${courseId}/rollback/${version}`)
  return response.data
}

