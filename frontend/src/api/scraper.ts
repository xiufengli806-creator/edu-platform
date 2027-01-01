/**
 * Scraper API
 * Web crawling and content parsing endpoints
 */
import request from '@/utils/request'

// ============ Types ============

export type TaskType = 'question' | 'knowledge'
export type ScraperType = 'http' | 'mcp'
export type TaskStatus = 'pending' | 'running' | 'completed' | 'failed'
export type ResultStatus = 'pending' | 'reviewed' | 'approved' | 'rejected'

export interface ScrapeTask {
  id: string
  task_type: TaskType
  target_url: string
  source_site: string | null
  scraper_type: ScraperType
  status: TaskStatus
  config: Record<string, unknown> | null
  result_count: number
  error_message: string | null
  created_by: string | null
  created_at: string
  completed_at: string | null
}

export interface ScrapeTaskListResponse {
  items: ScrapeTask[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface ScrapeTaskCreate {
  task_type: TaskType
  target_url: string
  source_site?: string
  scraper_type?: ScraperType
  config?: Record<string, unknown>
}

export interface ScrapeResult {
  id: string
  task_id: string
  source_url: string | null
  raw_content: string | null
  parsed_data: Record<string, unknown> | null
  target_type: string | null
  target_id: string | null
  ai_confidence: number | null
  status: ResultStatus
  review_note: string | null
  reviewed_by: string | null
  reviewed_at: string | null
  created_at: string
}

export interface ScrapeResultListResponse {
  items: ScrapeResult[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface ScrapeResultReview {
  approved: boolean
  review_note?: string
}

export interface ScraperSite {
  id: string
  name: string
  domain: string
  site_type: string | null
  scraper_type: ScraperType
  config: Record<string, unknown> | null
  headers: Record<string, string> | null
  enabled: boolean
  description: string | null
  last_scraped_at: string | null
  created_at: string
  updated_at: string
}

export interface ScraperSiteCreate {
  name: string
  domain: string
  site_type?: string
  scraper_type?: ScraperType
  config?: Record<string, unknown>
  headers?: Record<string, string>
  cookies?: Record<string, string>
  enabled?: boolean
  description?: string
}

export interface ScraperSiteUpdate {
  name?: string
  site_type?: string
  scraper_type?: ScraperType
  config?: Record<string, unknown>
  headers?: Record<string, string>
  cookies?: Record<string, string>
  enabled?: boolean
  description?: string
}

export interface ScrapePreviewResponse {
  url: string
  title: string | null
  content_preview: string
  suggested_type: string | null
  suggested_selectors: Record<string, string> | null
}

// ============ Task API ============

export const scraperApi = {
  // Tasks
  getTasks: (params?: {
    page?: number
    page_size?: number
    task_type?: string
    status?: string
    source_site?: string
  }) => request.get<ScrapeTaskListResponse>('/api/v1/scraper/tasks', { params }),

  getTask: (taskId: string) =>
    request.get<ScrapeTask>(`/api/v1/scraper/tasks/${taskId}`),

  createTask: (data: ScrapeTaskCreate) =>
    request.post<ScrapeTask>('/api/v1/scraper/tasks', data),

  runTask: (taskId: string) =>
    request.post<ScrapeTask>(`/api/v1/scraper/tasks/${taskId}/run`),

  deleteTask: (taskId: string) =>
    request.delete(`/api/v1/scraper/tasks/${taskId}`),

  // Results
  getResults: (params?: {
    page?: number
    page_size?: number
    task_id?: string
    status?: string
    target_type?: string
  }) => request.get<ScrapeResultListResponse>('/api/v1/scraper/results', { params }),

  getResult: (resultId: string) =>
    request.get<ScrapeResult>(`/api/v1/scraper/results/${resultId}`),

  approveResult: (resultId: string) =>
    request.post<ScrapeResult>(`/api/v1/scraper/results/${resultId}/approve`),

  rejectResult: (resultId: string, data: ScrapeResultReview) =>
    request.post<ScrapeResult>(`/api/v1/scraper/results/${resultId}/reject`, data),

  // Sites
  getSites: (enabled?: boolean) =>
    request.get<ScraperSite[]>('/api/v1/scraper/sites', { params: { enabled } }),

  createSite: (data: ScraperSiteCreate) =>
    request.post<ScraperSite>('/api/v1/scraper/sites', data),

  updateSite: (siteId: string, data: ScraperSiteUpdate) =>
    request.patch<ScraperSite>(`/api/v1/scraper/sites/${siteId}`, data),

  deleteSite: (siteId: string) =>
    request.delete(`/api/v1/scraper/sites/${siteId}`),

  // Preview
  previewUrl: (url: string) =>
    request.post<ScrapePreviewResponse>('/api/v1/scraper/preview', null, { params: { url } }),
}

export default scraperApi
