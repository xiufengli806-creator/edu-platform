/**
 * Assignments API
 */
import request from '@/utils/request'

// Types
export interface Assignment {
  id: string
  title: string
  description: string | null
  exam_id: string
  class_id: string
  created_by: string
  publish_time: string | null
  due_time: string | null
  status: 'draft' | 'published' | 'closed'
  total_score: number
  passing_score: number
  allow_late_submission: number
  max_attempts: number
  student_count: number
  submitted_count: number
  graded_count: number
  created_at: string
  updated_at: string
  exam_title: string | null
  class_name: string | null
}

export interface AssignmentDetail extends Assignment {
  exam: {
    id: string
    title: string
    subject: string
    grade: number | null
    duration: number
    total_score: number
    questions: QuestionInAssignment[]
  } | null
  class_info: {
    id: string
    name: string
    grade: number
  } | null
}

export interface QuestionInAssignment {
  id: string
  subject: string
  question_type: string
  difficulty: number
  content: {
    text: string
    options?: string[]
    images?: string[]
  }
  score: number
  order_num: number
}

export interface AssignmentListResponse {
  items: Assignment[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface AssignmentCreate {
  title: string
  description?: string
  exam_id: string
  class_id: string
  publish_time?: string
  due_time?: string
  passing_score?: number
  allow_late_submission?: number
  max_attempts?: number
  settings?: Record<string, unknown>
}

export interface AssignmentUpdate {
  title?: string
  description?: string
  publish_time?: string
  due_time?: string
  passing_score?: number
  allow_late_submission?: number
  max_attempts?: number
  settings?: Record<string, unknown>
}

export interface AssignmentListParams {
  page?: number
  page_size?: number
  status?: string
  class_id?: string
}

export interface AssignmentStatistics {
  assignment_id: string
  title: string
  total_students: number
  submitted_count: number
  graded_count: number
  not_submitted_count: number
  submission_rate: number
  status: string
}

export interface StudentSubmissionStatus {
  id: string
  name: string
  student_number: string
  status: 'not_submitted' | 'submitted' | 'graded'
  score: number | null
  submitted_at: string | null
}

export interface StudentListResponse {
  items: StudentSubmissionStatus[]
  total: number
}

// API
export const assignmentsApi = {
  async getList(params: AssignmentListParams = {}): Promise<AssignmentListResponse> {
    const response = await request.get('/api/v1/assignments', { params })
    return response.data
  },

  async getById(id: string): Promise<AssignmentDetail> {
    const response = await request.get(`/api/v1/assignments/${id}`)
    return response.data
  },

  async create(data: AssignmentCreate): Promise<AssignmentDetail> {
    const response = await request.post('/api/v1/assignments', data)
    return response.data
  },

  async update(id: string, data: AssignmentUpdate): Promise<AssignmentDetail> {
    const response = await request.patch(`/api/v1/assignments/${id}`, data)
    return response.data
  },

  async delete(id: string): Promise<void> {
    await request.delete(`/api/v1/assignments/${id}`)
  },

  async publish(id: string): Promise<Assignment> {
    const response = await request.post(`/api/v1/assignments/${id}/publish`)
    return response.data
  },

  async close(id: string): Promise<Assignment> {
    const response = await request.post(`/api/v1/assignments/${id}/close`)
    return response.data
  },

  async getStatistics(id: string): Promise<AssignmentStatistics> {
    const response = await request.get(`/api/v1/assignments/${id}/statistics`)
    return response.data
  },

  async getStudents(id: string): Promise<StudentListResponse> {
    const response = await request.get(`/api/v1/assignments/${id}/students`)
    return response.data
  },
}
