import request from '@/utils/request'

export interface VideoDictationLesson {
  id: string
  title: string
  course_title: string
  cover_url: string | null
  sentence_count: number
}

export interface VideoDictationSentence {
  idx: number
  start_ms: number
  end_ms: number
  hint: string
  word_count: number
  word_lengths: number[]
}

export interface VideoDictationDetail {
  id: string
  title: string
  video_url: string
  crop_bottom_percent: number
  sentences: VideoDictationSentence[]
}

export interface VideoDictationReview {
  status: 'correct' | 'incorrect' | 'revealed'
  text: string
  translation: string
  words: Array<{
    word: string
    pos: string
    meaning: string
    phonetic: string
    answer: string
    correct: boolean | null
  }>
}

const base = '/api/v1/dictation/video/lessons'

export async function listVideoDictationLessons() {
  return (await request.get<VideoDictationLesson[]>(base)).data
}

export async function getVideoDictationLesson(id: string) {
  return (await request.get<VideoDictationDetail>(`${base}/${id}`)).data
}

export async function checkVideoDictationSentence(id: string, index: number, answers: string[], reveal: boolean) {
  return (await request.post<VideoDictationReview>(
    `${base}/${id}/sentences/${index}/check`, { answers, reveal },
  )).data
}
