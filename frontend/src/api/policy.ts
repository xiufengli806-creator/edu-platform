import request from '@/utils/request'

export interface RegionInfo {
  region_id: string
  name_zh: string
  priority: string
  status: string
  notes?: string
}

export interface ExamProfileSummary {
  profile_id: string
  region_id: string
  year_id: string
  exam_type_id: string
  status: string
  score_scheme?: { total?: number; unit?: string; notes?: string }
  subject_scheme?: { label_zh?: string; notes?: string }
  verification_status?: string
}

function unwrap<T>(response: { data: T }): T {
  return response.data
}

export async function listRegions() {
  const response = await request.get('/api/v1/policy/regions')
  return unwrap(response) as {
    default_region_id: string
    regions: RegionInfo[]
    academic_years: { year_id: string; label_zh: string }[]
    exam_types: { exam_type_id: string; label_zh: string }[]
  }
}

export async function getMyRegion() {
  const response = await request.get('/api/v1/policy/me/region')
  return unwrap(response) as {
    region_id: string
    year_id: string
    region: RegionInfo | null
    resolved_zhongkao: ExamProfileSummary | null
    resolved_gaokao: ExamProfileSummary | null
  }
}

export async function setMyRegion(region_id: string, year_id?: string) {
  const response = await request.patch('/api/v1/policy/me/region', { region_id, year_id })
  return unwrap(response) as {
    region_id: string
    year_id: string
    region: RegionInfo | null
  }
}

export async function getNationalPrinciples() {
  const response = await request.get('/api/v1/policy/national-principles')
  return unwrap(response) as {
    principles: { id: string; label_zh: string; summary: string }[]
    product_constraints?: string[]
  }
}

export async function listScopeBindings(params?: {
  profile_id?: string
  scope_tag?: string
  mapping_status?: string
}) {
  const response = await request.get('/api/v1/policy/scope-bindings', { params })
  return unwrap(response) as {
    items: {
      binding_id: string
      knowledge_point_id: string
      knowledge_point_code?: string
      knowledge_point_name?: string
      scope_tag: string
      mapping_status: string
    }[]
  }
}
