/**
 * Knowledge Graph API - 知识图谱
 */
import request from '@/utils/request'

// ============ 类型定义 ============

export interface GraphNode {
  id: string
  name: string
  subject: string
  level: string | null
  unit: string | null
  dimension: string | null
  category: string | null
  mastery_status?: string // 学生视图: mastered/false_mastery/fuzzy/blank/untested
  decayed?: boolean // 学生视图: 真会超过保鲜期降为模糊（"该复习了"）
  weak_level?: string // 教师视图: none/mild/severe
}

export interface GraphEdge {
  source: string
  target: string
  edge_type: 'prerequisite' | 'cooccurrence'
  weight: number
  source_col?: string | null // 'ai' / 'manual'
}

export interface LevelInfo {
  level: string
  count: number
}

export interface GraphResponse {
  needs_level_selection: boolean
  levels?: LevelInfo[]
  nodes?: GraphNode[]
  edges?: GraphEdge[]
  categories?: string[]
  status_counts?: Record<string, number>
  class_name?: string
  student_count?: number
  total?: number
  student_grade?: number | null // 学生个人图谱：用于低年级简化模式默认开关（2C-2）
}

export interface PrerequisiteSuggestion {
  kp_name: string
  prerequisite_name: string
  kp_id: string | null
  prerequisite_id: string | null
  matched: boolean
}

export interface AISuggestResponse {
  suggestions: PrerequisiteSuggestion[]
  total: number
  matched: number
  unmatched: number
}

export interface BulkConfirmResponse {
  created: number
  skipped: number
  errors: string[]
}

// ============ API 函数 ============

/**
 * 获取图谱基础结构（不带个人/班级着色）
 */
export async function getGraphStructure(subject: string, level?: string): Promise<GraphResponse> {
  const params = new URLSearchParams({ subject })
  if (level) params.append('level', level)
  const response = await request.get(`/api/v1/knowledge-graph?${params.toString()}`)
  return response.data
}

/**
 * 获取学生个人图谱（含掌握状态着色）
 */
export async function getMyGraph(subject: string, level?: string): Promise<GraphResponse> {
  const params = new URLSearchParams({ subject })
  if (level) params.append('level', level)
  const response = await request.get(`/api/v1/knowledge-graph/my?${params.toString()}`)
  return response.data
}

/**
 * 获取班级图谱（含薄弱度着色，教师用）
 */
export async function getClassGraph(classId: string, subject: string, level?: string): Promise<GraphResponse> {
  const params = new URLSearchParams({ subject })
  if (level) params.append('level', level)
  const response = await request.get(`/api/v1/knowledge-graph/class/${classId}?${params.toString()}`)
  return response.data
}

/**
 * AI 生成前置关系建议（不落库）
 */
export async function aiSuggestPrerequisites(subject: string, level?: string): Promise<AISuggestResponse> {
  const response = await request.post('/api/v1/knowledge-graph/prerequisites/ai-suggest', {
    subject,
    level: level || null,
  })
  return response.data
}

/**
 * 批量确认前置关系
 */
export async function bulkConfirmPrerequisites(
  pairs: { kp_id: string; prerequisite_kp_id: string }[]
): Promise<BulkConfirmResponse> {
  const response = await request.post('/api/v1/knowledge-graph/prerequisites/bulk-confirm', { pairs })
  return response.data
}
