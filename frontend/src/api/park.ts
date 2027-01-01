/**
 * 知识乐园 API（通用 学→练→闯 框架）
 */
import request from '@/utils/request'

export interface ParkDomainItem {
  id: string
  code: string
  name: string
  icon?: string
  description?: string
  unit_count: number
  level_count: number
  learned_count: number
  total_stars: number
  passed_levels: number
}

export interface ParkUnitListItem {
  id: string
  group_name?: string
  title: string
  subtitle?: string
  sort_order: number
  word_count: number
  finished: boolean
  quiz_done: boolean
}

export interface ParkSection {
  type: string  // intro/background/original/translation/insight/fun_fact/table/knowledge
  title: string
  content: string
}

export interface ParkUnitDetail {
  id: string
  domain_code?: string
  domain_name?: string
  group_name?: string
  title: string
  subtitle?: string
  sections: ParkSection[]
  word_count: number
  question_count: number
  finished: boolean
  quiz_done: boolean
}

export interface ParkQuestion {
  id: string
  question_type: 'choice' | 'judgment' | 'fill_blank'
  content: {
    text: string
    options?: string[]
    word_bank?: string[]
  }
  difficulty?: number
}

export interface QuizDetailItem {
  question_id: string
  question_text: string
  question_type: string
  options?: string[]
  word_bank?: string[]
  student_answer: string
  correct_answer: string
  analysis?: string
  is_correct: number
}

export interface ParkLevelItem {
  id: string
  level_no: number
  title: string
  question_count: number
  pass_rate: number
  unit_titles: string[]
  unlocked: boolean
  best_stars: number
  passed: boolean
}

export interface LevelStartResponse {
  session_id: string
  level_title: string
  questions: ParkQuestion[]
}

export interface LevelSubmitResult {
  session_id: string
  level_id: string
  level_title?: string
  total_count: number
  correct_count: number
  accuracy: number
  stars: number
  passed: boolean
  details: QuizDetailItem[]
}

export const parkApi = {
  /** 知识域列表（含进度） */
  getParks() {
    return request.get<ParkDomainItem[]>('/api/v1/parks').then(r => r.data)
  },
  /** 域内内容单元列表 */
  getUnits(code: string) {
    return request.get<{ domain: ParkDomainItem; units: ParkUnitListItem[] }>(`/api/v1/parks/${code}/units`).then(r => r.data)
  },
  /** 内容单元详情 */
  getUnit(unitId: string) {
    return request.get<ParkUnitDetail>(`/api/v1/parks/units/${unitId}`).then(r => r.data)
  },
  /** 上报单元学习完成 */
  updateUnitProgress(unitId: string, finished = true) {
    return request.post(`/api/v1/parks/units/${unitId}/progress`, { finished }).then(r => r.data)
  },
  /** 获取/生成单元练习题 */
  createUnitQuiz(unitId: string, questionCount = 5) {
    return request.post<{ unit_id: string; unit_title: string; questions: ParkQuestion[] }>(
      `/api/v1/parks/units/${unitId}/quiz`, { question_count: questionCount }
    ).then(r => r.data)
  },
  /** 提交单元练习 */
  submitUnitQuiz(unitId: string, answers: { question_id: string; answer: string }[]) {
    return request.post<{ unit_id: string; total_count: number; correct_count: number; accuracy: number; details: QuizDetailItem[] }>(
      `/api/v1/parks/units/${unitId}/quiz/submit`, { answers }
    ).then(r => r.data)
  },
  /** 关卡列表 */
  getLevels(code: string) {
    return request.get<{ domain_code: string; levels: ParkLevelItem[] }>(`/api/v1/parks/${code}/levels`).then(r => r.data)
  },
  /** 开启闯关 */
  startLevel(levelId: string) {
    return request.post<LevelStartResponse>(`/api/v1/parks/levels/${levelId}/start`).then(r => r.data)
  },
  /** 提交闯关 */
  submitLevel(sessionId: string, answers: { question_id: string; answer: string }[]) {
    return request.post<LevelSubmitResult>(`/api/v1/parks/level-sessions/${sessionId}/submit`, { answers }).then(r => r.data)
  },
  /** 查询闯关结果 */
  getLevelResult(sessionId: string) {
    return request.get<LevelSubmitResult>(`/api/v1/parks/level-sessions/${sessionId}`).then(r => r.data)
  },
}
