import request from '@/utils/request'
import type { PracticeEntry } from '@/utils/practiceEntry'

export type CheckpointType = 'concept' | 'link' | 'fluency' | 'transfer'

export interface Checkpoint {
  id: string
  student_id: string
  knowledge_point_id?: string | null
  subject?: string | null
  checkpoint_type: string
  statement: string
  scope_tag?: string | null
  in_exam_scope?: number
  status: string
  source?: string | null
  source_ref?: string | null
  region_id?: string | null
  profile_id?: string | null
  created_at?: string | null
  closed_at?: string | null
  practice_entry?: PracticeEntry | null
  retest_entry?: PracticeEntry | null
}

export interface LearningLoopRow {
  id: string
  checkpoint_id: string
  student_id: string
  status: string
  method_id?: string | null
  method_label?: string | null
  practice_session_id?: string | null
  retest_session_id?: string | null
  next_action?: string | null
  outcome_note?: string | null
  created_at?: string | null
  finished_at?: string | null
}

export interface CheckpointCreateBody {
  statement: string
  knowledge_point_id?: string
  subject?: string
  checkpoint_type?: CheckpointType
  source?: string
  source_ref?: string
  method_id?: string
  method_label?: string
}

export interface LoopUpdateBody {
  status?: string
  method_id?: string
  method_label?: string
  practice_session_id?: string
  retest_session_id?: string
  next_action?: 'continue' | 'switch_checkpoint' | 'reduce'
  outcome_note?: string
  close_checkpoint?: boolean
}

function unwrap<T>(response: { data: T }): T {
  return response.data
}

export async function listCheckpoints(status?: string) {
  const response = await request.get('/api/v1/learning-loops/checkpoints', {
    params: { status },
  })
  return unwrap(response) as { items: Checkpoint[] }
}

export async function createCheckpoint(body: CheckpointCreateBody) {
  const response = await request.post('/api/v1/learning-loops/checkpoints', body)
  return unwrap(response) as { checkpoint: Checkpoint; loop: LearningLoopRow }
}

export async function getCheckpoint(id: string) {
  const response = await request.get(`/api/v1/learning-loops/checkpoints/${id}`)
  return unwrap(response) as { checkpoint: Checkpoint; loops: LearningLoopRow[] }
}

export async function updateLoop(loopId: string, body: LoopUpdateBody) {
  const response = await request.patch(`/api/v1/learning-loops/loops/${loopId}`, body)
  return unwrap(response) as { loop: LearningLoopRow; checkpoint: Checkpoint | null }
}

export async function startLoopFromMistake(mistakeId: string, body: CheckpointCreateBody) {
  const response = await request.post(`/api/v1/learning-loops/from-mistake/${mistakeId}`, body)
  return unwrap(response) as { checkpoint: Checkpoint; loop: LearningLoopRow }
}

export async function getPracticeEntry(params: {
  subject?: string
  knowledge_point_id?: string
  purpose?: 'practice' | 'retest'
}) {
  const response = await request.get('/api/v1/learning-loops/practice-entry', { params })
  return unwrap(response) as { subject: string | null; entry: PracticeEntry }
}
