/**
 * 试卷拍照识别与题库入库 API
 */
import request from '@/utils/request'

// ============ Types ============

export interface PaperSubmission {
  id: string
  student_id: string
  photo_urls: string[]
  subject: string | null
  grade: number | null
  title: string
  ocr_text: string | null
  ocr_structured: any
  ai_questions: AiQuestion[] | null
  ai_review_status: string
  reviewed_questions: ReviewedQuestion[] | null
  import_status: string
  reviewed_by_teacher: string | null
  created_at: string | null
  reviewed_at: string | null
  student_name: string | null
}

export interface AiQuestion {
  question_number: number
  question_text: string
  question_type: string
  options: string[]
  part_number: number
  part_title: string
  sub_number: number
  confidence: number
  ai_answer: string
  ai_analysis: string
  difficulty: number
  knowledge_points: string[]
  sub_questions?: any[]
}

export interface ReviewedQuestion {
  question_number: number
  question_text: string
  question_type: string
  options: string[]
  answer: string
  analysis: string
  difficulty: number
  knowledge_points: string[]
  import_to_bank: boolean
}

export interface PaperListResponse {
  items: PaperSubmission[]
  total: number
  page: number
  page_size: number
}

// ============ API ============

export const paperApi = {
  /** 学生上传试卷照片 */
  async uploadPaper(
    files: File[],
    title?: string,
    subject?: string,
    grade?: number,
  ): Promise<{ paper_submission_id: string; photo_urls: string[] }> {
    const formData = new FormData()
    files.forEach((file) => {
      formData.append('files', file)
    })
    if (title) formData.append('title', title)
    if (subject) formData.append('subject', subject)
    if (grade) formData.append('grade', String(grade))

    const response = await request.post('/api/v1/paper-submissions/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return response.data
  },

  /** 学生查看自己上传的试卷 */
  async getMyPapers(page = 1, pageSize = 10): Promise<PaperListResponse> {
    const response = await request.get('/api/v1/paper-submissions/my', {
      params: { page, page_size: pageSize },
    })
    return response.data
  },

  /** 老师查看所有试卷 */
  async getTeacherList(
    page = 1,
    pageSize = 10,
    status?: string,
    subject?: string,
  ): Promise<PaperListResponse> {
    const response = await request.get('/api/v1/paper-submissions/teacher-list', {
      params: { page, page_size: pageSize, status, subject },
    })
    return response.data
  },

  /** 触发 OCR + AI 处理 */
  async processPaper(paperId: string): Promise<{ question_count: number; status: string }> {
    const response = await request.post(`/api/v1/paper-submissions/${paperId}/process`)
    return response.data
  },

  /** 获取待校对内容 */
  async getReviewData(paperId: string): Promise<PaperSubmission & { questions: AiQuestion[] }> {
    const response = await request.get(`/api/v1/paper-submissions/${paperId}/review`)
    return response.data
  },

  /** 老师确认入库 */
  async importPaper(paperId: string, reviewedQuestions: ReviewedQuestion[]): Promise<{ import_result: any }> {
    const response = await request.post(`/api/v1/paper-submissions/${paperId}/import`, {
      reviewed_questions: reviewedQuestions,
    })
    return response.data
  },
}
