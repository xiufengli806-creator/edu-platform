/**
 * 记事本 API（通用记事本，移植自 editbook，去掉共享协作）
 * 后端：/api/v1/notes
 */
import request from '@/utils/request'

// ============ 类型 ============

export interface NoteListItem {
  id: string
  title: string
  summary: string
  word_count: number
  version: number
  category: string // '' = 未分类
  pinned: boolean
  owner_name: string
  attachment_count: number
  created_at: string
  updated_at: string
}

export interface NoteDetail {
  id: string
  title: string
  content_html: string
  content_delta: unknown | null // Quill Delta 对象
  content_text: string
  word_count: number
  version: number
  owner_id: string
  owner_name: string
  is_deleted: boolean
  category: string
  pinned: boolean
  attachment_count: number
  created_at: string
  updated_at: string
}

export interface NoteListResult {
  items: NoteListItem[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface SavedMeta {
  version: number
  updated_at: string
}

export interface AttachmentResult {
  id: string
  kind: string
  url: string
  original_name: string
  size: number
}

export interface NotePayload {
  title?: string | null
  content_html?: string
  content_delta?: unknown | null
  content_text?: string
  category?: string | null
}

// ============ 接口封装 ============

export async function listNotes(params: {
  keyword?: string
  sort?: 'updated_at' | 'created_at' | 'title'
  page?: number
  page_size?: number
}): Promise<NoteListResult> {
  const response = await request.get('/api/v1/notes', { params })
  return response.data as NoteListResult
}

export async function listTrash(params: {
  keyword?: string
  page?: number
  page_size?: number
}): Promise<NoteListResult> {
  const response = await request.get('/api/v1/notes/trash', { params })
  return response.data as NoteListResult
}

export async function getNote(id: string, includeDeleted = false): Promise<NoteDetail> {
  const response = await request.get(`/api/v1/notes/${id}`, { params: { include_deleted: includeDeleted } })
  return response.data as NoteDetail
}

export async function createNote(payload: NotePayload): Promise<NoteDetail> {
  const response = await request.post('/api/v1/notes', payload)
  return response.data as NoteDetail
}

/**
 * 自动保存 / 手动保存：body 必须带 base_version（乐观锁）
 * 版本冲突时后端返回 409，error.response.data.detail 内含最新内容
 */
export async function autosaveNote(
  id: string,
  payload: NotePayload & { base_version: number }
): Promise<SavedMeta> {
  const response = await request.post(`/api/v1/notes/${id}/autosave`, payload)
  return response.data as SavedMeta
}

export async function updateNote(
  id: string,
  payload: NotePayload & { base_version: number }
): Promise<NoteDetail> {
  const response = await request.put(`/api/v1/notes/${id}`, payload)
  return response.data as NoteDetail
}

export async function updateTitle(
  id: string,
  title: string,
  baseVersion: number
): Promise<SavedMeta> {
  const response = await request.patch(`/api/v1/notes/${id}/title`, { title, base_version: baseVersion })
  return response.data as SavedMeta
}

/** 改分类/置顶（轻量接口，不碰正文与版本；category 传空串 = 清空回未分类） */
export async function patchNoteMeta(
  id: string,
  meta: { category?: string; pinned?: boolean }
): Promise<{ category: string; pinned: boolean }> {
  const response = await request.patch(`/api/v1/notes/${id}/meta`, meta)
  return response.data as { category: string; pinned: boolean }
}

export async function deleteNote(id: string, permanent = false): Promise<void> {
  await request.delete(`/api/v1/notes/${id}`, { params: { permanent } })
}

export async function restoreNote(id: string): Promise<void> {
  await request.post(`/api/v1/notes/${id}/restore`)
}

/** 上传图片/音频/文档，kind: image/audio/document */
export async function uploadAttachment(
  file: File,
  kind: 'image' | 'audio' | 'document',
  noteId?: string
): Promise<AttachmentResult> {
  const form = new FormData()
  form.append('file', file)
  form.append('kind', kind)
  if (noteId) form.append('note_id', noteId)
  const response = await request.post('/api/v1/notes/attachments/upload', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 60000,
  })
  return response.data as AttachmentResult
}
