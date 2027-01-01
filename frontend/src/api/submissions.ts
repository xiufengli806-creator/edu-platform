/**
 * Submissions API for student assignment submissions
 */
import request from '../utils/request'

export interface EssayRevision {
  feedback?: string
  text: string
  submitted_at: string
}

export interface AnswerSubmit {
  essay_revision?: EssayRevision
  question_id: string
  answer: string | string[] | Record<string, unknown>
  confidence?: string | null  // 把握度: sure/hesitant/unsure/unknown（确定/犹豫/没底/不会）
}

export interface Submission {
  id: string
  assignment_id: string
  student_id: string
  status: string
  total_score: number
  attempt: number
  answers: AnswerSubmit[]
  grading_result: GradingResult[]
  started_at: string | null
  submitted_at: string | null
  graded_at: string | null
  time_spent: number
  teacher_comment: string | null
  created_at: string
  updated_at: string
}

export interface GradingResult {
  question_id: string
  score: number
  max_score: number
  is_correct: number
  feedback: string | null
  confidence?: string | null
}

export interface QuestionWithAnswer {
  oral_recording_enabled?: boolean
  artifact_attachment_enabled?: boolean
  id: string
  order_num: number
  question_type: string
  content: Record<string, unknown>
  max_score: number
  student_answer: string | null
  correct_answer: Record<string, unknown>
  score?: number
  is_correct?: number
  feedback?: string
  confidence?: string | null
}

export interface SubmissionDetail extends Submission {
  assignment_title: string
  student_name: string
  max_score: number
  exam_title: string
  exam_subject: string | null
  exam_duration: number | null
  questions: QuestionWithAnswer[]
}

export interface StudentAssignmentSummary {
  assignment_id: string
  assignment_title: string
  status: string
  submission_id: string | null
  score: number | null
  max_score: number | null
  submitted_at: string | null
  due_time: string | null
  is_late: boolean
}

/**
 * Get student's assignments with submission status
 */
export async function getMyAssignments(): Promise<StudentAssignmentSummary[]> {
  const response = await request.get('/api/v1/submissions/my-assignments')
  return response.data
}

/**
 * Start a new submission for an assignment
 */
export async function startSubmission(assignmentId: string): Promise<Submission> {
  const response = await request.post(`/api/v1/submissions/start/${assignmentId}`)
  return response.data
}

/**
 * Get submission details
 */
export async function getSubmission(submissionId: string): Promise<SubmissionDetail> {
  const response = await request.get(`/api/v1/submissions/${submissionId}`)
  return response.data
}

/**
 * Save answers without submitting
 */
export async function saveAnswers(submissionId: string, answers: AnswerSubmit[]): Promise<Submission> {
  const response = await request.post(`/api/v1/submissions/${submissionId}/save`, { answers })
  return response.data
}

/**
 * Submit the assignment for grading
 */
export async function submitAssignment(submissionId: string, answers: AnswerSubmit[]): Promise<SubmissionDetail> {
  const response = await request.post(`/api/v1/submissions/${submissionId}/submit`, { answers })
  return response.data
}

// ============ AI认知诊断 ============

export interface DiagnosisContent {
  reading_guide?: string
  solution_ideas?: string
  knowledge_points?: string[]
  standard_process?: string
  cognitive_diagnosis?: string
  suggestions?: string
  add_to_mistakes?: boolean
}

export interface DiagnosisResponse {
  exists: boolean
  content: DiagnosisContent | null
  cached?: boolean
  confidence?: string | null
  is_correct?: number
}

/**
 * 获取已缓存的AI认知诊断报告
 */
export async function getDiagnosis(submissionId: string, questionId: string): Promise<DiagnosisResponse> {
  const response = await request.get(`/api/v1/submissions/${submissionId}/questions/${questionId}/diagnosis`)
  return response.data
}

/**
 * 按需生成AI认知诊断报告（有缓存直接返回缓存）
 */
export async function generateDiagnosis(submissionId: string, questionId: string): Promise<DiagnosisResponse> {
  const response = await request.post(`/api/v1/submissions/${submissionId}/questions/${questionId}/diagnosis`)
  return response.data
}


export interface EssayReview {
  oral_recording_enabled?: boolean
  artifact_attachment_enabled?: boolean
  criteria: { id: string; label: string; look_for: string }[]
  id: string
  student_name: string
  answer: string
  feedback: string | null
  revision: EssayRevision | null
}

export async function listEssayReviews(assignmentId: string): Promise<EssayReview[]> {
  return (await request.get(`/api/v1/submissions/essay-reviews/${assignmentId}`)).data
}

export async function saveEssayFeedback(id: string, excerpt: string, comment: string, revision = false): Promise<{ teacher_comment: string }> {
  return (await request.post(`/api/v1/submissions/${id}/essay-feedback`, { excerpt, comment, revision })).data
}

export async function submitEssayRevision(id: string, text: string, feedback: string): Promise<EssayRevision> {
  return (await request.post(`/api/v1/submissions/${id}/essay-revision`, { text, feedback })).data
}

export async function uploadOralRecording(id: string, blob: Blob, revision = false) {
  const form = new FormData()
  form.append('file', blob, 'recording.wav')
  await request.post(`/api/v1/submissions/${id}/oral-recording`, form, {
    params: { revision },
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}

export async function getOralRecording(id: string, revision = false): Promise<Blob> {
  return (await request.get(`/api/v1/submissions/${id}/oral-recording`, {
    params: { revision },
    responseType: 'blob',
  })).data
}

export async function uploadSubmissionArtifact(id: string, file: File, revision = false) {
  const form = new FormData()
  form.append('file', file)
  await request.post(`/api/v1/submissions/${id}/artifact`, form, {
    params: { revision },
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}

export async function getSubmissionArtifact(id: string, revision = false): Promise<Blob> {
  return (await request.get(`/api/v1/submissions/${id}/artifact`, {
    params: { revision },
    responseType: 'blob',
  })).data
}
