/**
 * 拍照批改作业 API
 */
import request from '@/utils/request'

// ============ Types ============

export interface OcrQuestionResult {
  question_id: string
  order_num: number
  answer: string
  confidence: number
  raw_text: string
  question_type: string
  is_correct?: number
  correct_answer?: string
  score?: number
  max_score?: number
}

export interface SubmissionDetail {
  id: string
  assignment_id: string
  status: string
  total_score: number
  photo_urls: string[] | null
  ocr_result: OcrQuestionResult[] | null
  ocr_confidence: number | null
  is_photo_submission: number
  confirmed_answers: Record<string, string> | null
  grading_result: any[] | null
  assignment_title: string
  student_name: string
  max_score: number
  questions: any[]
}

export interface ClassReport {
  assignment_id: string
  title: string
  total_students: number
  submitted_count: number
  graded_count: number
  submission_rate: number
  average_score: number
  max_score: number
  min_score: number
  score_distribution: { range: string; count: number }[]
  top_wrong_questions: {
    question_id: string
    order_num: number
    content: string
    wrong_count: number
    wrong_rate: number
    question_type: string
  }[]
}

// ============ API ============

export const homeworkApi = {
  /** 生成作业单 PDF */
  async generateSheet(assignmentId: string): Promise<{ pdf_url: string; sheet_id: string }> {
    const response = await request.post(`/api/v1/assignments/${assignmentId}/generate-sheet`)
    return response.data
  },

  /** 下载作业单 PDF */
  async downloadSheet(assignmentId: string): Promise<Blob> {
    const response = await request.get(`/api/v1/assignments/${assignmentId}/download-sheet`, {
      responseType: 'blob',
    })
    return response.data
  },

  /** 上传照片 */
  async uploadPhotos(submissionId: string, files: File[]): Promise<{ photo_urls: string[] }> {
    const formData = new FormData()
    files.forEach((file) => {
      formData.append('photos', file)
    })
    const response = await request.post(`/api/v1/submissions/${submissionId}/upload-photos`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return response.data
  },

  /** 执行 OCR 识别 */
  async recognizeOcr(submissionId: string): Promise<{ ocr_result: OcrQuestionResult[]; ocr_confidence: number }> {
    const response = await request.post(`/api/v1/submissions/${submissionId}/ocr-recognize`)
    return response.data
  },

  /** 确认 OCR 结果并提交批改 */
  async ocrSubmit(
    submissionId: string,
    confirmedAnswers: Record<string, string>
  ): Promise<SubmissionDetail> {
    const response = await request.post(`/api/v1/submissions/${submissionId}/ocr-submit`, {
      confirmed_answers: confirmedAnswers,
    })
    return response.data
  },

  /** 获取拍照提交详情 */
  async getPhotoSubmission(submissionId: string): Promise<SubmissionDetail> {
    const response = await request.get(`/api/v1/submissions/${submissionId}`)
    return response.data
  },

  /** 获取班级报告 */
  async getClassReport(assignmentId: string): Promise<ClassReport> {
    const response = await request.get(`/api/v1/assignments/${assignmentId}/class-report`)
    return response.data
  },

  /** 扫码绑定作业（通过二维码数据获取 assignment_id） */
  async bindByQrCode(qrData: string): Promise<{ assignment_id: string; submission_id: string }> {
    const response = await request.post('/api/v1/submissions/bind-by-qr', { qr_data: qrData })
    return response.data
  },
}
