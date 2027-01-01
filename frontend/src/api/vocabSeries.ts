/**
 * 词书 API —— 背单词「选词书」交互（词书清单由后端目录表驱动，不固定本数）
 *
 * 本 → 册 → 词条：
 *   《PowerUP》  册 = PU0~PU4      source_type = powerup_legacy
 *   《场景词书》 册 = 各场景        source_type = scene_legacy
 *   《小学/初中/…》册 = 内容侧分册  source_type = normalized
 * 每日计划挂在「本」上，整本一条词序，偏移量跨册接力；
 * 逐词掌握记录：legacy 按下标定位，normalized 按稳定的 entry_id。
 */
import request from '@/utils/request'

/**
 * 取接口报错的真实文案：后端把 HTTPException 统一包成 {success:false, error:{code,message}}，
 * 响应体里没有 detail，跨册提交/空词书这类提示只能从 error.message 读。
 */
export function seriesError(e: any, fallback = '操作失败'): string {
  const data = e?.response?.data
  return data?.error?.message || data?.detail || fallback
}

/** 词条/册的来源：决定用哪个定位字段、走哪张记录表 */
export type SeriesSourceType = 'pu' | 'book' | 'normalized'

/** 词书的数据源（目录行 source_type，与后端适配器一一对应） */
export type SeriesDataSource = 'powerup_legacy' | 'scene_legacy' | 'normalized'

export interface SeriesCard {
  key: string
  name: string
  emoji: string
  description: string
  cover_theme: string          // 封面主题令牌：green/blue/amber/purple/pink/indigo/teal/rose/slate
  content_version: string | null
  source_type: SeriesDataSource
  has_content: boolean         // false = 词书已登记但还没有词条
  chapter_count: number
  word_count: number
  mastered: number
  learning: number
  new: number
  has_plan: boolean
  daily_words: number | null
  completed_words: number
  total_days: number
  current_day: number
  is_finished: boolean
  last_chapter_id: string | null
  last_chapter_name: string
}

export interface SeriesChapter {
  id: string
  name: string
  emoji: string
  category: string | null
  difficulty: number | null
  source_type: SeriesSourceType
  word_count: number
  unit_count: number
  global_offset: number
  mastered: number
  learning: number
  new: number
}

/** 词性义项（词表右栏中文） */
export interface SeriesSense {
  pos: string
  meaning: string
}

/** 短语拆分：左栏 en / 右栏 zh */
export interface SeriesPhrasePart {
  en: string
  zh: string
}

/** 统一词条结构：自带定位字段，掌握/答题接口按它分派到对应记录表 */
export interface SeriesWord {
  word: string
  type: string            // word / phrase / sentence
  phonetic: string | null
  meaning: string
  example: string | null
  /** 兼容字段：常为「英文｜中文」；词表左右分栏优先用 phrases */
  phrase: string | null
  /** normalized：词性义项 */
  senses?: SeriesSense[] | null
  /** normalized：短语 en/zh 拆分 */
  phrases?: SeriesPhrasePart[] | null
  unit: string
  source_type: SeriesSourceType
  source_id: string       // word-detail 的 source_id：PU 级别、场景词书 ID 或分册 code
  chapter_id: string
  entry_id?: string | null   // normalized 源的稳定主键（legacy 为 null）
  knowledge_point_id: string | null
  item_index: number | null
  word_index: number | null
  global_index: number
  status: 'new' | 'learning' | 'mastered'
  streak: number
  next_review: string | null
}

export interface SeriesPlan {
  has_plan: boolean
  series: string
  daily_words?: number
  total_words?: number
  completed_words?: number
  total_days?: number
  completed_days?: number
  current_day?: number
  last_chapter_id?: string | null
  started_at?: string
}

export interface SeriesToday {
  series: string
  series_name: string
  content_version?: string | null
  daily_words: number
  offset: number
  words: SeriesWord[]
  today_count: number
  total_words: number
  completed_words: number
  remaining: number
  chapters: { id: string; name: string; emoji: string }[]
  is_finished: boolean
  /** 本批中有逐词学习记录的个数（F05：打卡按它推进，不是按批次大小） */
  learned_count?: number
}

/** 书内页用的词书元信息（来自目录行） */
export interface SeriesMeta {
  key: string
  name: string
  emoji: string
  cover_theme?: string
  content_version?: string | null
  source_type?: SeriesDataSource
  source_name?: string | null
}

/** 书架：目录里已发布的词书 */
export async function getSeriesList(): Promise<{ series: SeriesCard[] }> {
  const res = await request.get('/api/v1/vocab/series')
  return res.data
}

/** 书内的册列表（顺带返回整本计划，书内页一次往返就能同时拿到两者） */
export async function getSeriesChapters(key: string): Promise<{
  series: SeriesMeta
  chapters: SeriesChapter[]
  plan?: SeriesPlan
}> {
  const res = await request.get(`/api/v1/vocab/series/${key}/chapters`)
  return res.data
}

/** 某一册的词表（不传分页 = 全量；大词书按 page/page_size 逐页取） */
export async function getSeriesWords(
  key: string,
  chapter: string,
  mode: 'all' | 'review' | 'new' = 'all',
  pageParams?: { page: number; pageSize: number }
): Promise<{
  series: string
  chapter_id: string
  chapter_name: string
  source_type: SeriesSourceType
  source_id: string
  words: SeriesWord[]
  total: number
  mastered: number
  learning: number
  new: number
  page?: number
  page_size?: number
}> {
  const res = await request.get(`/api/v1/vocab/series/${key}/words`, {
    params: {
      chapter,
      mode,
      page: pageParams?.page,
      page_size: pageParams?.pageSize,
    },
  })
  return res.data
}

/** 获取/设置挂在本上的计划 */
export async function getSeriesPlan(key: string): Promise<SeriesPlan> {
  const res = await request.get(`/api/v1/vocab/series/${key}/plan`)
  return res.data
}

export async function createSeriesPlan(key: string, dailyWords: number): Promise<SeriesPlan> {
  const res = await request.post(`/api/v1/vocab/series/${key}/plan`, { daily_words: dailyWords })
  return res.data
}

/** 今日任务（整本词序上的一批，自动跨册） */
export async function getSeriesToday(key: string): Promise<SeriesToday> {
  const res = await request.get(`/api/v1/vocab/series/${key}/today`)
  return res.data
}

/** 学完 N 个词后推进排期（低层接口，不校验逐词完成度） */
export async function advanceSeries(key: string, count: number): Promise<{
  completed_words: number
  total_words: number
  remaining: number
  current_day: number
  total_days: number
  is_finished: boolean
  last_chapter_id: string | null
}> {
  const res = await request.post(`/api/v1/vocab/series/${key}/advance`, { count })
  return res.data
}

/** 今日任务打卡：服务端按逐词实际学习记录推进，skipUnlearned 是明确的“跳过本批” */
export async function advanceSeriesToday(key: string, skipUnlearned = false): Promise<{
  completed_words: number
  total_words: number
  remaining: number
  current_day: number
  total_days: number
  is_finished: boolean
  last_chapter_id: string | null
  advanced: number
  batch_size: number
  learned_count: number
  unlearned_count: number
  first_unlearned_index: number
  skipped: number
  mode: 'learned_only' | 'skip_batch'
}> {
  const res = await request.post(`/api/v1/vocab/series/${key}/advance-today`, { skip_unlearned: skipUnlearned })
  return res.data
}

/** 词表页的「掌握✓」 */
export async function seriesMarkMastered(params: {
  series: string
  chapterId: string
  word: string
  mastered: boolean
  entryId?: string | null
  knowledgePointId?: string | null
  itemIndex?: number | null
  wordIndex?: number | null
}): Promise<{ word: string; status: 'new' | 'learning' | 'mastered'; mastery_level: string }> {
  const res = await request.post(`/api/v1/vocab/series/${params.series}/mark-mastered`, {
    chapter_id: params.chapterId,
    word: params.word,
    mastered: params.mastered,
    entry_id: params.entryId ?? null,
    knowledge_point_id: params.knowledgePointId ?? null,
    item_index: params.itemIndex ?? null,
    word_index: params.wordIndex ?? null,
  })
  return res.data
}

/** 答题入库（选/拼/写） */
export async function seriesSubmitAnswer(params: {
  series: string
  word: SeriesWord
  correct: boolean
}): Promise<{
  correct: boolean
  streak: number
  mastery_level: string
  status: 'new' | 'learning' | 'mastered'
  next_review: string | null
}> {
  const res = await request.post(`/api/v1/vocab/series/${params.series}/submit`, {
    chapter_id: params.word.chapter_id,
    word: params.word.word,
    meaning: params.word.meaning,
    correct: params.correct,
    entry_id: params.word.entry_id ?? null,
    knowledge_point_id: params.word.knowledge_point_id,
    item_index: params.word.item_index,
    word_index: params.word.word_index,
  })
  return res.data
}

/** 选择题选项 */
export async function getSeriesMCOptions(
  key: string,
  chapter: string,
  word: string,
  count = 3
): Promise<{ word: string; correct: string; options: string[]; answer_index: number }> {
  const res = await request.get(`/api/v1/vocab/series/${key}/mc-options`, {
    params: { chapter, word, count },
  })
  return res.data
}

export const KET_CORE_BOOKS = ['ket-core-1', 'ket-core-2', 'ket-core-3']

export function usesKetDailyGroups(key?: string): boolean {
  return key === 'ket-frequency' || (key !== undefined && KET_CORE_BOOKS.includes(key))
}

export interface MistakeWord {
  id: string
  en: string
  prompt: string
  phonetic?: string | null
  senses?: { pos?: string; meaning?: string }[]
  phrases?: { en?: string; zh?: string }[]
  examples?: { en?: string; zh?: string }[]
}

export interface MistakeState {
  pending?: Record<string, MistakeWord>
  mistakes?: Record<string, {
    word: MistakeWord
    added_on: string | null
    correct_days: string[]
    mastered_on?: string
  }>
  mistake_events?: { day: string; word_id: string; kind: 'add' | 'correct' | 'incorrect' | 'mastered' }[]
}

export async function getSeriesMistakes(key: string): Promise<MistakeState> {
  const response = await request.get(`/api/v1/vocab/series/${encodeURIComponent(key)}/dictation-state`)
  return response.data.state ?? {}
}

export async function updateSeriesMistake(key: string, wordId: string, action: 'add' | 'correct' | 'incorrect'): Promise<MistakeState> {
  const response = await request.post(`/api/v1/vocab/series/${encodeURIComponent(key)}/mistakes`, { word_id: wordId, action })
  return response.data
}
