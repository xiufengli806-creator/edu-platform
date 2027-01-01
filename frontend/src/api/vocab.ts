import request from '@/utils/request'

// ============ 背单词（PU 级别词汇记忆） ============

export interface VocabLevel {
  level: string
  word_count: number
  unit_count: number
  practiced: number
  mastered: number
}

export interface VocabWord {
  word: string
  phonetic: string | null
  meaning: string
  example: string | null
  /** 首个短语「英文｜中文」，遮罩揭示后的扩展展示用 */
  phrase?: string | null
  unit: string
  knowledge_point_id: string
  item_index: number
  status: 'new' | 'learning' | 'mastered'
  streak: number
  next_review: string | null
}

export interface VocabSubmitResult {
  word: string
  correct: boolean
  streak: number
  mastery_level: string
  next_review: string | null
}

export interface VocabProgress {
  pu_level: string
  total_words: number
  mastered: number
  learning: number
  unknown: number
  due_review: number
  units: { unit: string; total: number; mastered: number; learning: number }[]
}

/** 获取可用 PU 级别列表 */
export async function getVocabLevels(): Promise<{ levels: VocabLevel[] }> {
  const res = await request.get('/api/v1/vocab/levels')
  return res.data
}

/** 获取指定 PU 级别的单词列表 */
export async function getVocabWords(
  puLevel: string,
  mode: 'all' | 'review' | 'new' = 'all',
  batchSize = 30
): Promise<{
  words: VocabWord[]
  total: number
  new_count: number
  learning_count: number
  mastered_count: number
  pu_level: string
}> {
  const res = await request.get(`/api/v1/vocab/words/${puLevel}`, {
    params: { mode, batch_size: batchSize },
  })
  return res.data
}

/** 提交单词答题结果 */
export async function submitVocabAnswer(params: {
  word: string
  meaning: string
  direction: 'en2zh' | 'zh2en'
  correct: boolean
  pu_level: string
  unit: string
}): Promise<VocabSubmitResult> {
  const res = await request.post('/api/v1/vocab/submit', params)
  return res.data
}

/** 直接标记/取消标记单词已掌握（不走答题 streak，供词表页“掌握✓”使用） */
export async function markVocabMastered(params: {
  word: string
  pu_level: string
  mastered: boolean
  knowledge_point_id?: string
  item_index?: number
}): Promise<{ word: string; mastery_level: string; status: 'mastered' | 'learning' | 'new' }> {
  const res = await request.post('/api/v1/vocab/mark-mastered', params)
  return res.data
}

/** 获取 PU 级别学习进度 */
export async function getVocabProgress(puLevel: string): Promise<VocabProgress> {
  const res = await request.get(`/api/v1/vocab/progress/${puLevel}`)
  return res.data
}

// ============ 每日计划 ============

export interface VocabPlan {
  has_plan: boolean
  pu_level: string
  daily_words?: number
  total_words?: number
  completed_words?: number
  total_days?: number
  completed_days?: number
  current_day?: number
  started_at?: string
}

export interface TodayWords {
  pu_level: string
  daily_words: number
  words: VocabWord[]
  offset: number
  today_count: number
  remaining: number
  total_words: number
  completed_words: number
  is_finished: boolean
}

/** 获取每日计划 */
export async function getVocabPlan(puLevel: string): Promise<VocabPlan> {
  const res = await request.get(`/api/v1/vocab/plan/${puLevel}`)
  return res.data
}

/** 创建/更新每日计划 */
export async function createVocabPlan(params: {
  pu_level: string
  daily_words: number
}): Promise<VocabPlan> {
  const res = await request.post('/api/v1/vocab/plan', params)
  return res.data
}

/** 获取今天的单词任务 */
export async function getTodayWords(puLevel: string): Promise<TodayWords> {
  const res = await request.get(`/api/v1/vocab/today/${puLevel}`)
  return res.data
}

/** 标记今天任务完成 */
export async function completeTodayTask(puLevel: string): Promise<{
  completed_words: number
  total_words: number
  completed_days: number
  total_days: number
  is_all_done: boolean
}> {
  const res = await request.post(`/api/v1/vocab/today/${puLevel}/complete`)
  return res.data
}

// ============ 选择题选项 ============

export interface MCOptionsResult {
  word: string
  correct: string
  options: string[]
  answer_index: number
}

/** 获取选择题选项（1正确 + N干扰） */
export async function getMCOptions(
  puLevel: string,
  word: string,
  count = 3
): Promise<MCOptionsResult> {
  const res = await request.get(`/api/v1/vocab/mc-options/${puLevel}`, {
    params: { word, count },
  })
  return res.data
}

// ============ 学习统计 ============

export interface DailyStat {
  date: string
  new_words: number
  correct: number
  wrong: number
  accuracy: number
}

export interface RecentWrong {
  word: string
  meaning: string
  wrong_count: number
}

export interface VocabStats {
  pu_level: string
  total_words: number
  mastered: number
  learning: number
  unknown: number
  daily_stats: DailyStat[]
  recent_wrong: RecentWrong[]
}

/** 获取学习统计 */
export async function getVocabStats(puLevel: string): Promise<VocabStats> {
  const res = await request.get(`/api/v1/vocab/stats/${puLevel}`)
  return res.data
}

// ============ 单词学习详情 ============

export interface PhonicsData {
  syllables: string[]
  syllable_display: string
  syllable_type?: string  // 闭音节/开音节/魔法E/元音组合/辅音组合等
  decode_steps: { letters: string; sound: string; hint: string }[]
  rules: { rule: string; explain: string; examples: string[] }[]
}

export interface WordDetail {
  text: string
  phonetic: string | null
  meaning: string
  example: string | null
  phonics: PhonicsData | null
  pos_info: { pos: string; meaning: string; example: string }[] | null
  phrases: { phrase: string; meaning: string; example: string }[] | null
  sentences: { en: string; zh: string }[] | null
  /** 词族串联：后端出口已把内容契约的 {core, members, note} 转成本口径 */
  word_family: {
    pattern: string | null
    family_words: { word: string; meaning: string }[]
    rhyme_sentence: string | null
  } | null
  /** 易混辨析：契约的 difference / PU 的 explain 都归一到 compare，trick 可能缺 */
  confusion_pairs: { confuse_with: string; compare: string; trick?: string | null }[] | null
  word_parts: {
    prefix: string | null
    root: string | null
    suffix: string | null
    explain: string | null
  } | null
  memory_tip: string | null
}

/** 获取单个单词学习详情（normalized 词书按 entry_id 取，字段与 PU 一致） */
export async function getWordDetail(
  word: string,
  sourceId: string | null,
  source: 'pu' | 'book' | 'normalized' = 'pu',
  entryId?: string | null
): Promise<WordDetail> {
  const res = await request.get('/api/v1/vocab/word-detail', {
    params: { word, source, source_id: sourceId, entry_id: entryId ?? undefined },
  })
  return res.data
}

/** 批量获取单词学习详情 */
export async function getWordsBatchDetail(
  words: string[],
  sourceId: string,
  source: 'pu' | 'book' = 'pu'
): Promise<{ words: WordDetail[] }> {
  const res = await request.post('/api/v1/vocab/words-batch-detail', {
    words,
    source,
    source_id: sourceId,
  })
  return res.data
}
