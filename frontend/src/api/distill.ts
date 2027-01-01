/**
 * 知识蒸馏 API
 */
import request from '@/utils/request'

export interface DistillTask {
  id: string
  title: string
  source_type: 'single' | 'batch' | 'collection'
  source_urls: string[]
  target_module: 'grammar' | 'explanation' | 'reading' | 'vocab'
  status: 'pending' | 'fetching' | 'transcribing' | 'distilling' | 'review' | 'completed' | 'failed'
  progress: number
  total_videos: number
  completed_videos: number
  error_message?: string
  created_at: string
  completed_at?: string
}

export interface DistillResult {
  id: string
  task_id: string
  video_url?: string
  video_title?: string
  video_duration?: number
  raw_transcript?: string
  structured_content?: any[]
  target_code?: string
  target_name?: string
  review_status: 'pending' | 'approved' | 'rejected' | 'edited'
  review_note?: string
  created_at: string
}

export interface VideoInfo {
  title: string
  duration: number
  desc: string
  owner: string
  pages: Array<{ cid: number; title: string; duration: number }>
}

export const distillApi = {
  /** 获取任务列表 */
  getTasks(params?: { status?: string; target_module?: string }) {
    return request.get<DistillTask[]>('/api/v1/distill/tasks', { params })
  },

  /** 获取任务详情 */
  getTask(taskId: string) {
    return request.get<DistillTask>(`/api/v1/distill/tasks/${taskId}`)
  },

  /** 创建任务 */
  createTask(data: {
    title: string
    source_type: string
    source_urls: string[]
    target_module: string
    target_mapping?: Record<string, any>
    distill_prompt?: string
  }) {
    return request.post('/api/v1/distill/tasks', data)
  },

  /** 删除任务 */
  deleteTask(taskId: string) {
    return request.delete(`/api/v1/distill/tasks/${taskId}`)
  },

  /** 获取任务结果列表 */
  getResults(taskId: string, params?: { review_status?: string }) {
    return request.get<DistillResult[]>(`/api/v1/distill/tasks/${taskId}/results`, { params })
  },

  /** 审核结果 */
  reviewResult(resultId: string, data: {
    action: 'approve' | 'reject'
    note?: string
    edited_content?: any[]
  }) {
    return request.post(`/api/v1/distill/results/${resultId}/review`, data)
  },

  /** 批量通过 */
  batchApprove(taskId: string) {
    return request.post(`/api/v1/distill/tasks/${taskId}/batch-approve`)
  },

  /** 解析B站视频信息 */
  parseVideo(url: string) {
    return request.post<VideoInfo>('/api/v1/distill/parse-video', null, { params: { url } })
  },
}

export default distillApi
