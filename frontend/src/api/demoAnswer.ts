/**
 * Demo Answer Sheet API
 * For testing answer sheet recognition and scoring
 */
import request from '@/utils/request'

// ============ Types ============

export interface AnswerSheet {
  id: string
  exam_id: string
  student_id: string | null
  image_url: string
  ocr_provider: string
  ocr_confidence: number | null
  total_score: number
  total_questions: number
  correct_count: number
  wrong_count: number
  status: 'pending' | 'processing' | 'completed' | 'failed'
  error_message: string | null
  created_at: string
  processed_at: string | null
}

export interface AnswerSheetListResponse {
  items: AnswerSheet[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface AnswerItem {
  id: string
  question_number: number
  student_answer: string
  correct_answer: string
  is_correct: boolean
  score: number
  max_score: number
  ocr_confidence: number | null
}

export interface ScoringResult {
  answer_sheet_id: string
  total_score: number
  total_questions: number
  correct_count: number
  wrong_count: number
  accuracy: number
  items: AnswerItem[]
}

export interface ExamInfo {
  id: string
  title: string
  subject: string
  grade: number | null
  total_score: number
  question_count: number
}

export interface ExamListResponse {
  items: ExamInfo[]
  total: number
}

export interface OCRProvider {
  provider: string
  name: string
  available: boolean
  description: string
}

export interface OCRProviderListResponse {
  providers: OCRProvider[]
}

export interface OCRTestResult {
  success: boolean
  error?: string
  // paper类型
  content?: string
  width?: number
  height?: number
  element_count?: number
  elements?: any[]
  // structured类型
  question_count?: number
  questions?: any[]
  // oral类型
  answers?: any[]
  overall_confidence?: number
  // formula类型
  latex?: string
  confidence?: number
}

// ============ API Functions ============

export default {
  /**
   * Get available exams for demo
   */
  getExams: async (): Promise<ExamListResponse> => {
    const response = await request.get('/api/v1/demo/exams')
    return response.data
  },

  /**
   * Get OCR providers
   */
  getOCRProviders: async (): Promise<OCRProviderListResponse> => {
    const response = await request.get('/api/v1/demo/ocr-providers')
    return response.data
  },

  /**
   * Upload answer sheet image
   */
  uploadAnswerSheet: async (
    file: File,
    examId: string,
    ocrProvider: string = 'aliyun',
    studentId?: string
  ): Promise<AnswerSheet> => {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('exam_id', examId)
    formData.append('ocr_provider', ocrProvider)
    if (studentId) {
      formData.append('student_id', studentId)
    }
    const response = await request.post('/api/v1/demo/answer-sheets', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    })
    return response.data
  },

  /**
   * Recognize answer sheet (start OCR and scoring)
   */
  recognizeAnswerSheet: async (answerSheetId: string): Promise<AnswerSheet> => {
    const response = await request.post(`/api/v1/demo/answer-sheets/${answerSheetId}/recognize`)
    return response.data
  },

  /**
   * Get answer sheet detail
   */
  getAnswerSheet: async (answerSheetId: string): Promise<AnswerSheet> => {
    const response = await request.get(`/api/v1/demo/answer-sheets/${answerSheetId}`)
    return response.data
  },

  /**
   * Get scoring result
   */
  getScoringResult: async (answerSheetId: string): Promise<ScoringResult> => {
    const response = await request.get(`/api/v1/demo/answer-sheets/${answerSheetId}/result`)
    return response.data
  },

  /**
   * List answer sheets
   */
  getAnswerSheets: async (params?: {
    page?: number
    page_size?: number
    exam_id?: string
    status?: string
  }): Promise<AnswerSheetListResponse> => {
    const response = await request.get('/api/v1/demo/answer-sheets', { params })
    return response.data
  },

  /**
   * Delete answer sheet
   */
  deleteAnswerSheet: async (answerSheetId: string): Promise<void> => {
    await request.delete(`/api/v1/demo/answer-sheets/${answerSheetId}`)
  },

  /**
   * Test OCR directly
   * @param file Image file
   * @param apiType API type: paper/structured/oral/formula
   * @param ocrProvider OCR provider: aliyun/mock
   */
  testOCR: async (
    file: File,
    apiType: string = 'structured',
    ocrProvider: string = 'aliyun'
  ): Promise<OCRTestResult> => {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('api_type', apiType)
    formData.append('ocr_provider', ocrProvider)
    const response = await request.post('/api/v1/demo/ocr-test', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    })
    return response.data
  },
}
