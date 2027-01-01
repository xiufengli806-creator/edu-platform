import request from '@/utils/request'

// ============ Types ============

export interface TopicNode {
  code: string
  name: string
  name_en?: string
  level: number
  description?: string
  children: TopicNode[]
  status?: string
  status_label?: string
  practice_count?: number
}

export interface BoardSummary {
  code: string
  name: string
  name_en?: string
  icon: string
  description?: string
  total_count: number
  mastered_count: number
  children: TopicNode[]
}

export interface TreeResponse {
  boards: BoardSummary[]
  total_topics: number
  total_mastered: number
}

export interface TopicDetail {
  code: string
  name: string
  name_en?: string
  board: string
  board_label: string
  level: number
  parent_code?: string
  description?: string
  sections?: Array<{ type: string; title: string; content: string }>
  explanation_generated: boolean
  status: string
  practice_count: number
  correct_count: number
}

export interface GrammarProgress {
  total_topics: number
  mastered: number
  learning: number
  not_started: number
  /** 考到过（累计答题量 > 0）的知识点个数 */
  topics_practiced?: number
  total_practice: number
  total_correct: number
  accuracy: number
}

export interface ChallengeQuestion {
  id: string
  question_type: string
  content: {
    text: string
    options?: Record<string, string>
    answer?: string
    explanation?: string
  }
  difficulty: number
  topic_code?: string
  topic_name?: string
}

export interface ChallengeStartResponse {
  session_id: string
  questions: ChallengeQuestion[]
  total_count: number
  topic_names: string[]
}

export interface ChallengeResult {
  session_id: string
  total_count: number
  correct_count: number
  accuracy: number
  passed: boolean
  stars: number
  details: Array<{
    question_id: string
    student_answer: string
    correct_answer: string
    is_correct: number
    explanation: string
    topic_codes?: string[]
  }>
  /** 本场实际考到的知识点及其累计值（未考到的不在此列，也不会更新掌握度） */
  topics?: Array<{
    topic_code: string
    topic_name: string
    session_total: number
    session_correct: number
    practice_count: number
    correct_count: number
    status: string
  }>
}

// 样板校验题（source=sample_v2）：content 携带全部渲染所需字段
export interface SampleQuestion {
  id: string
  question_type: 'choice' | 'fill_blank' | 'judgment' | string
  difficulty: number
  grade?: number
  content: {
    text: string
    options?: Record<string, string>
    answer?: string
    explanation?: string
    sub_type?: string
    domain?: string
    grammar_topic_codes?: string[]
    images?: string[]
    // 听力字段
    audio_text?: string
    audio_plays?: number
    group_id?: string
  }
}

export interface SampleListResponse {
  total: number
  questions: SampleQuestion[]
}

// ============ API Calls ============

/** 获取语法知识树（含学习进度） */
export async function getGrammarTree(): Promise<TreeResponse> {
  const res = await request.get('/api/v1/grammar/tree')
  return res.data
}

/** 获取知识点详情 */
export async function getTopicDetail(code: string): Promise<TopicDetail> {
  const res = await request.get(`/api/v1/grammar/topics/${code}`)
  return res.data
}

/** 获取学习进度统计 */
export async function getGrammarProgress(): Promise<GrammarProgress> {
  const res = await request.get('/api/v1/grammar/progress')
  return res.data
}

/** 开始语法闯关 */
export async function startGrammarChallenge(
  topicCodes?: string[],
  questionCount = 8
): Promise<ChallengeStartResponse> {
  const res = await request.post('/api/v1/grammar/challenge/start', {
    topic_codes: topicCodes || null,
    question_count: questionCount,
  })
  return res.data
}

/** 提交闯关答案 */
export async function submitGrammarChallenge(
  sessionId: string,
  answers: Array<{ question_id: string; answer: string }>
): Promise<ChallengeResult> {
  const res = await request.post('/api/v1/grammar/challenge/submit', {
    session_id: sessionId,
    answers,
  })
  return res.data
}

/** 获取样板校验题（source=sample_v2，含听力 audio_text） */
export async function getGrammarSamples(): Promise<SampleListResponse> {
  const res = await request.get('/api/v1/grammar/samples')
  return res.data
}
