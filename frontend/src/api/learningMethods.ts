import request from '@/utils/request'

interface SourceSpace {
  id: string
  name: string
  source_type: string
}

export interface LearningMethod {
  id: string
  problem: string
  subject: string
  scenario: string
  steps: string[]
  case: string
  follow_up: string
  space: SourceSpace
  work: { id: string; title: string; url: string; review_status: string }
  clip: { start_seconds: number; end_seconds: number }
  evidence_kind: 'personal_experience'
  person: { id: string; name: string; identity_status: string }
  applicability?: {
    checkpoint_types?: string[]
    verification_status?: string
    stop_condition?: string
  }
}

export async function getLearningMethods(
  q: string,
  spaceId: string,
  signal: AbortSignal,
  checkpointType = '',
) {
  const { data } = await request.get<{ spaces: SourceSpace[]; items: LearningMethod[] }>(
    '/api/v1/learning-methods',
    {
      params: { q, space_id: spaceId, checkpoint_type: checkpointType || undefined },
      signal,
      silentErrors: [403, 500],
    },
  )
  return data
}

export interface MethodPerson {
  id: string
  name: string
  identity_status: string
  summary: string
  methods: LearningMethod[]
}

export interface MethodAnswer {
  status: 'answered' | 'clarify'
  items: LearningMethod[]
  options: { id: string; label: string }[]
}

export async function getMethodPeople(signal: AbortSignal) {
  const { data } = await request.get<MethodPerson[]>('/api/v1/learning-methods/people', { signal })
  return data
}

export async function askLearningMethod(question: string, problemId: string, signal: AbortSignal) {
  const { data } = await request.post<MethodAnswer>(
    '/api/v1/learning-methods/ask', { question, problem_id: problemId }, { signal },
  )
  return data
}

export interface InterviewProfileSummary {
  intake_status?: InterviewIntakeStatus | null
  id: string
  name: string
  summary: string
}

export interface InterviewSource {
  work_id: string
  start: number
  end: number
}

export interface InterviewEntry {
  id: string
  title: string
  body: string
  subject: string | null
  insight?: string
  sources: InterviewSource[]
}

type InterviewIntakeStatus = 'named_pending' | 'identity_pending'

export interface InterviewProfile {
  intake_status?: InterviewIntakeStatus
  id: string
  name: string
  background: string[]
  portrait: { label: string; text: string }[]
  entries: InterviewEntry[]
}

export interface InterviewExcerpt extends InterviewSource {
  title: string
  original_url: string
  segments: { start: number; end: number; text: string }[]
}

const profilesPath = '/api/v1/learning-methods/interview-profiles'

export async function getInterviewProfiles(signal: AbortSignal) {
  const { data } = await request.get<InterviewProfileSummary[]>(profilesPath, { signal })
  return data
}

export async function getInterviewProfile(id: string, signal: AbortSignal) {
  const { data } = await request.get<InterviewProfile>(`${profilesPath}/${encodeURIComponent(id)}`, { signal })
  return data
}

export async function getInterviewExcerpt(id: string, entry: string, index: number, signal: AbortSignal) {
  const path = `${profilesPath}/${encodeURIComponent(id)}/entries/${encodeURIComponent(entry)}/sources/${index}`
  const { data } = await request.get<InterviewExcerpt>(path, { signal })
  return data
}

export async function getInterviewAudio(workId: string, signal: AbortSignal) {
  const { data } = await request.get<Blob>(
    `/api/v1/learning-methods/interview-audio/${encodeURIComponent(workId)}.mp3`,
    { responseType: 'blob', signal },
  )
  return data
}
