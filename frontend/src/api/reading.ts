/**
 * 阅读闯关 API
 */
import request from '@/utils/request'

export interface TocItem {
  title: string
  level: number
  anchor: string
}

export interface ReadingBookListItem {
  id: string
  title: string
  category: 'curriculum' | 'extra'
  subject: string
  book_format: 'md' | 'epub' | 'txt' | 'pdf'
  word_count: number
  toc?: TocItem[]
  mastery: number | null
  quiz_count: number
  question_count: number
  created_at: string
}

export interface ReadingBookDetail {
  id: string
  title: string
  category: string
  subject: string
  book_format: 'md' | 'epub' | 'txt' | 'pdf'
  word_count: number
  content_md?: string  // md/txt 格式才有原文
  toc?: TocItem[]
  mastery: number | null
  created_at: string
}

export interface ReadingQuestion {
  id: string
  question_type: 'choice' | 'judgment' | 'fill_blank'
  content: {
    text: string
    options?: string[]
    word_bank?: string[]
  }
  section_title?: string
}

export interface ReadingQuizCreateResponse {
  session_id: string
  book_id: string
  book_title: string
  questions: ReadingQuestion[]
}

export interface QuizDetailItem {
  question_id: string
  question_text: string
  question_type: string
  options?: string[]
  student_answer: string
  correct_answer: string
  analysis?: string
  section_title?: string
  is_correct: number
}

export interface SectionStat {
  total: number
  correct: number
  rate: number
}

export interface ReadingQuizResult {
  session_id: string
  total_count: number
  correct_count: number
  mastery: number
  mastery_level: string
  details: QuizDetailItem[]
  section_stats: Record<string, SectionStat>
}

export const readingApi = {
  /** 书库列表 */
  getBooks(params?: { category?: string; subject?: string }) {
    return request.get<ReadingBookListItem[]>('/api/v1/reading/books', { params }).then(r => r.data)
  },
  /** 书籍详情（md 原文） */
  getBook(bookId: string) {
    return request.get<ReadingBookDetail>(`/api/v1/reading/books/${bookId}`).then(r => r.data)
  },
  /** 创建闯关会话（题库优先，不足时 AI 补题） */
  createQuiz(bookId: string, data: { question_count?: number; section_title?: string }) {
    return request.post<ReadingQuizCreateResponse>(`/api/v1/reading/books/${bookId}/quiz`, data).then(r => r.data)
  },
  /** 提交闯关答案 */
  submitQuiz(sessionId: string, answers: { question_id: string; answer: string }[]) {
    return request.post<ReadingQuizResult>(`/api/v1/reading/quiz/${sessionId}/submit`, { answers }).then(r => r.data)
  },
  /** 查询闯关结果 */
  getQuizResult(sessionId: string) {
    return request.get<ReadingQuizResult>(`/api/v1/reading/quiz/${sessionId}`).then(r => r.data)
  },
  /** 书籍掌握度统计 */
  getBookStats(bookId: string) {
    return request.get(`/api/v1/reading/books/${bookId}/stats`).then(r => r.data)
  },
  /** 导出 EPUB（MD/TXT 格式书籍） */
  exportEpub(bookId: string) {
    return request.get(`/api/v1/reading/books/${bookId}/export-epub`, { responseType: 'blob' }).then(r => r.data)
  },
  /** 上传书籍（管理员，支持 md/txt/epub/pdf） */
  uploadBook(file: File, category: string = 'extra', subject: string = 'ZH') {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('category', category)
    formData.append('subject', subject)
    return request.post('/api/v1/reading/books/upload', formData).then(r => r.data)
  },
}
