/**
 * Exams API
 */
import request from '@/utils/request'

// Types
export interface ExamQuestion {
  id: string
  exam_id: string
  question_id: string
  score: number
  order_num: number
}

export interface QuestionInExam {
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

export interface Exam {
  id: string
  title: string
  subject: string
  grade: number | null
  duration: number
  total_score: number
  status: 'draft' | 'published' | 'archived'
  description: string | null
  settings: Record<string, unknown> | null
  created_by: string
  created_at: string
  updated_at: string
  question_count: number
}

export interface ExamDetail extends Exam {
  questions: QuestionInExam[]
}

export interface ExamListResponse {
  items: Exam[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface ExamCreate {
  title: string
  subject: string
  grade?: number
  duration?: number
  total_score?: number
  description?: string
  settings?: Record<string, unknown>
  questions: {
    question_id: string
    score: number
    order_num?: number
  }[]
}

export interface ExamUpdate {
  title?: string
  subject?: string
  grade?: number
  duration?: number
  total_score?: number
  status?: string
  description?: string
  settings?: Record<string, unknown>
  questions?: {
    question_id: string
    score: number
    order_num?: number
  }[]
}

export interface AutoGenerateRequest {
  title: string
  subject: string
  grade?: number
  duration?: number
  choice_count?: number
  choice_score?: number
  fill_blank_count?: number
  fill_blank_score?: number
  short_answer_count?: number
  short_answer_score?: number
  easy_percent?: number
  medium_percent?: number
  hard_percent?: number
  knowledge_point_ids?: string[]
}

export interface ExamListParams {
  page?: number
  page_size?: number
  subject?: string
  grade?: number
  status?: string
}

// API
export const examsApi = {
  async getList(params: ExamListParams = {}): Promise<ExamListResponse> {
    const response = await request.get('/api/v1/exams', { params })
    return response.data
  },

  async getById(id: string): Promise<ExamDetail> {
    const response = await request.get(`/api/v1/exams/${id}`)
    return response.data
  },

  async create(data: ExamCreate): Promise<ExamDetail> {
    const response = await request.post('/api/v1/exams', data)
    return response.data
  },

  async update(id: string, data: ExamUpdate): Promise<ExamDetail> {
    const response = await request.patch(`/api/v1/exams/${id}`, data)
    return response.data
  },

  async delete(id: string): Promise<void> {
    await request.delete(`/api/v1/exams/${id}`)
  },

  async autoGenerate(data: AutoGenerateRequest): Promise<ExamDetail> {
    const response = await request.post('/api/v1/exams/auto-generate', data)
    return response.data
  },

  async addQuestion(examId: string, questionId: string, score: number = 10): Promise<ExamDetail> {
    const response = await request.post(`/api/v1/exams/${examId}/questions`, {
      question_id: questionId,
      score,
    })
    return response.data
  },

  async removeQuestion(examId: string, questionId: string): Promise<ExamDetail> {
    const response = await request.delete(`/api/v1/exams/${examId}/questions/${questionId}`)
    return response.data
  },

  async exportPdf(id: string): Promise<Blob> {
    const response = await request.get(`/api/v1/exams/${id}/export/pdf`, {
      responseType: 'blob',
    })
    return response.data
  },

  async exportWord(id: string): Promise<Blob> {
    const response = await request.get(`/api/v1/exams/${id}/export/word`, {
      responseType: 'blob',
    })
    return response.data
  },

  downloadPdf(exam: Exam): void {
    // Use axios request with authorization header
    request.get(`/api/v1/exams/${exam.id}/export/pdf`, {
      responseType: 'blob'
    })
    .then(response => {
      const url = window.URL.createObjectURL(response.data)
      const link = document.createElement('a')
      link.href = url
      link.download = `${exam.title}.pdf`
      link.click()
      window.URL.revokeObjectURL(url)
    })
    .catch(error => {
      console.error('PDF download failed:', error)
    })
  },

  downloadWord(exam: Exam): void {
    // Use axios request with authorization header
    request.get(`/api/v1/exams/${exam.id}/export/word`, {
      responseType: 'blob'
    })
    .then(response => {
      const url = window.URL.createObjectURL(response.data)
      const link = document.createElement('a')
      link.href = url
      link.download = `${exam.title}.docx`
      link.click()
      window.URL.revokeObjectURL(url)
    })
    .catch(error => {
      console.error('Word download failed:', error)
    })
  },
}
