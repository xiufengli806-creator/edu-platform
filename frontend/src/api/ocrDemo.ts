/**
 * OCR Demo API
 * OCR功能测试Demo接口
 */
import request from '@/utils/request'

// ============ Types ============

export interface ImageRegion {
  region_type: string  // figure/image/geometry
  bbox: { x: number; y: number; width: number; height: number }
  description: string
}

export interface FormulaContent {
  latex: string
  bbox: { x: number; y: number; width: number; height: number } | null
  confidence: number
}

export interface OCRQuestionPreview {
  number: number
  question_text: string
  question_type: string  // choice/fill_blank/short_answer/geometry/calculation
  options: string[]
  answer: string
  bbox: { x: number; y: number; width: number; height: number } | null
  confidence: number
  formulas: FormulaContent[]
  image_regions: ImageRegion[]
  has_geometry: boolean
  // 层级结构
  part_number: number
  part_title: string
  sub_number: number
  sub_questions: OCRQuestionPreview[]
  // 子题选择状态（前端使用）
  selected?: boolean
}

export interface OCRPaperPart {
  part_number: number
  part_title: string
  questions: OCRQuestionPreview[]
}

export interface OCRPreviewResponse {
  success: boolean
  file_type: string  // image/pdf/word
  ocr_provider: string
  ocr_api: string
  question_count: number
  questions: OCRQuestionPreview[]
  parts: OCRPaperPart[]  // 层级结构
  image_preview: string | null  // base64
  overall_confidence: number
  raw_result: any
  error: string | null
  process_time_ms: number
}

export interface AnswerPreviewItem {
  question_number: number
  student_answer: string
  correct_answer: string
  is_correct: boolean | null
  confidence: number
  bbox: { x: number; y: number; width: number; height: number } | null
  raw_text: string
}

export interface AnswerPreviewResponse {
  success: boolean
  ocr_provider: string
  answer_count: number
  answers: AnswerPreviewItem[]
  overall_confidence: number
  correct_count: number
  wrong_count: number
  accuracy: number
  image_preview: string | null
  raw_result: any
  error: string | null
  process_time_ms: number
}

export interface OralAnswerItem {
  question_number: number
  title: string  // 题目内容
  result: string  // right/wrong/unknown
  is_correct: boolean
  confidence: number
  bbox: { x: number; y: number; width: number; height: number } | null
}

export interface OralCalculationResponse {
  success: boolean
  ocr_provider: string
  question_count: number
  correct_count: number
  wrong_count: number
  unknown_count: number
  accuracy: number
  answers: OralAnswerItem[]
  image_preview: string | null
  raw_result: any
  error: string | null
  process_time_ms: number
}

export interface FormulaPreviewResponse {
  success: boolean
  ocr_provider: string
  latex: string
  confidence: number
  image_preview: string | null
  raw_result: any
  error: string | null
  process_time_ms: number
}

export interface ComprehensivePreviewResponse {
  success: boolean
  file_type: string
  ocr_provider: string
  question_count: number
  questions: OCRQuestionPreview[]
  // 额外信息
  formula_count: number
  geometry_count: number
  image_region_count: number
  image_preview: string | null
  overall_confidence: number
  raw_result: any
  error: string | null
  process_time_ms: number
}

// 入库相关类型
export interface QuestionImportItem {
  number: number
  question_text: string
  question_type: string
  options: string[]
  answer: string
  analysis: string
  subject: string
  grade: number | null
  difficulty: number
  formulas: FormulaContent[]
  image_regions: ImageRegion[]
  has_geometry: boolean
  selected: boolean
  // 层级结构
  part_number: number
  part_title: string
  sub_number: number
  // 子题（用于层级显示）
  sub_questions?: QuestionImportItem[]
  // 知识点
  knowledge_point_ids?: number[]
}

export interface QuestionImportResult {
  number: number
  success: boolean
  question_id: string | null
  error: string | null
}

export interface QuestionImportResponse {
  success: boolean
  total: number
  imported: number
  failed: number
  results: QuestionImportResult[]
  error: string | null
}

// ============ API Functions ============

export default {
  /**
   * 试题录入预览（支持Word/PDF/图片）
   */
  previewQuestions: async (
    file: File,
    ocrProvider: string = 'aliyun',
    ocrApi: string = 'structured',
    page: number = 1
  ): Promise<OCRPreviewResponse> => {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('ocr_provider', ocrProvider)
    formData.append('ocr_api', ocrApi)
    formData.append('page', page.toString())
    
    const response = await request.post('/api/v1/ocr-demo/question-preview', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return response.data
  },

  /**
   * 作业批改预览（仅支持图片）
   */
  previewAnswers: async (
    file: File,
    correctAnswers: string[],
    ocrProvider: string = 'aliyun'
  ): Promise<AnswerPreviewResponse> => {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('ocr_provider', ocrProvider)
    formData.append('correct_answers', JSON.stringify(correctAnswers))
    
    const response = await request.post('/api/v1/ocr-demo/answer-preview', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return response.data
  },

  /**
   * 口算判题预览（仅支持图片）
   */
  previewOralCalculation: async (
    file: File,
    ocrProvider: string = 'aliyun'
  ): Promise<OralCalculationResponse> => {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('ocr_provider', ocrProvider)
    
    const response = await request.post('/api/v1/ocr-demo/oral-calculation-preview', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return response.data
  },

  /**
   * 公式识别预览（仅支持图片）
   */
  previewFormula: async (
    file: File,
    ocrProvider: string = 'aliyun'
  ): Promise<FormulaPreviewResponse> => {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('ocr_provider', ocrProvider)
    
    const response = await request.post('/api/v1/ocr-demo/formula-preview', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return response.data
  },

  /**
   * 综合识别预览（试题+公式+图形）
   */
  previewComprehensive: async (
    file: File,
    ocrProvider: string = 'aliyun',
    recognizeFormulas: boolean = true,
    page: number = 1
  ): Promise<ComprehensivePreviewResponse> => {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('ocr_provider', ocrProvider)
    formData.append('recognize_formulas', recognizeFormulas.toString())
    formData.append('page', page.toString())
    
    const response = await request.post('/api/v1/ocr-demo/comprehensive-preview', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return response.data
  },

  /**
   * 将OCR识别的试题入库
   */
  importQuestions: async (
    questions: QuestionImportItem[],
    source: string = 'ocr'
  ): Promise<QuestionImportResponse> => {
    const response = await request.post('/api/v1/ocr-demo/import-questions', {
      questions,
      source,
    })
    return response.data
  },
}
