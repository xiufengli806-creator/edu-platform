/**
 * 视频跟读 API
 */
import request from '@/utils/request'

export type EpisodeStatus = 'new' | 'learning' | 'done'

export interface VideoCourseItem {
  id: string
  title: string
  series: string
  category: string
  status: string
  description: string | null
  cover_url: string | null
  episode_count: number
  /** 该课程包含的季数（单季系列为 1） */
  season_count?: number
  done_count: number
  learning_count: number
}

export interface VideoEpisodeItem {
  id: string
  /** 季号（单季系列恒为 1） */
  season: number
  episode_no: number
  title: string
  duration_ms: number
  sentence_count: number
  status: EpisodeStatus
  last_sentence_idx: number
  /** 每集封面（由视频同名 jpg 推导，缺失为 null → 前端回退集序占位） */
  thumbnail_url?: string | null
}

export interface VideoSentence {
  idx: number
  start_ms: number
  end_ms: number
  en: string
  zh: string
}

export interface SentenceState {
  listened?: boolean
  best_score?: number
}

export interface VideoEpisodeDetail {
  id: string
  course_id: string
  course_title: string
  season: number
  episode_no: number
  title: string
  duration_ms: number
  video_url: string
  video_url_fallback?: string
  status: EpisodeStatus
  last_sentence_idx: number
  sentence_states: Record<string, SentenceState>
  sentences: VideoSentence[]
}

export interface WordResult {
  word: string
  status: 'correct' | 'wrong' | 'missing'
  recognized_as?: string
}

export interface ReadalongResult {
  idx: number
  asr_text: string
  word_results: WordResult[]
  score: number
  best_score: number
  status: EpisodeStatus
  feedback: string
}

// API 基址（供 <video>/<img> 直接引用）
export const API_BASE = import.meta.env.VITE_API_BASE_URL || ''

export function absUrl(path: string | null): string {
  if (!path) return ''
  if (/^https?:\/\//.test(path)) return path
  return API_BASE + path
}

export async function getVideoCourses() {
  const res = await request.get('/api/v1/video/courses')
  return res.data as { courses: VideoCourseItem[] }
}

export async function getCourseEpisodes(
  courseId: string,
  filter: 'all' | 'done' | 'learning' | 'new' = 'all',
  season?: number,
) {
  const res = await request.get(`/api/v1/video/courses/${courseId}/episodes`, {
    params: { filter, ...(season ? { season } : {}) },
  })
  return res.data as {
    course: { id: string; title: string; series: string }
    seasons: { season: number; episode_count: number }[]
    episodes: VideoEpisodeItem[]
  }
}

export async function getEpisode(episodeId: string) {
  const res = await request.get(`/api/v1/video/episodes/${episodeId}`)
  return res.data as VideoEpisodeDetail
}

export async function saveEpisodeProgress(episodeId: string, payload: { last_sentence_idx: number; listened_indices: number[] }) {
  const res = await request.post(`/api/v1/video/episodes/${episodeId}/progress`, payload, { silentErrors: true } as any)
  return res.data as { last_sentence_idx: number; status: EpisodeStatus }
}

export async function submitReadalong(episodeId: string, idx: number, wav: Blob): Promise<ReadalongResult> {
  const form = new FormData()
  form.append('audio', wav, `s_${idx}.wav`)
  const res = await request.post(`/api/v1/video/episodes/${episodeId}/sentences/${idx}/readalong`, form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 60000,
  })
  return res.data as ReadalongResult
}
