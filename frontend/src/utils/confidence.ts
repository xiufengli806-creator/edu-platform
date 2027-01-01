/**
 * 把握度四级（学习发展框架定稿 §8.5）
 * sure=确定 / hesitant=犹豫 / unsure=没底 / unknown=不会
 * 旧数据三级 unsure 仍可读，展示为「没底」。
 */

export type ConfidenceLevel = 'sure' | 'hesitant' | 'unsure' | 'unknown'

export const CONFIDENCE_LEVELS: ConfidenceLevel[] = [
  'sure',
  'hesitant',
  'unsure',
  'unknown',
]

export const CONFIDENCE_LABELS: Record<ConfidenceLevel, string> = {
  sure: '确定',
  hesitant: '犹豫',
  unsure: '没底',
  unknown: '不会',
}

/** 限时回查优先级：不会 → 没底 → 犹豫 → 确定 */
export const CONFIDENCE_REVIEW_ORDER: ConfidenceLevel[] = [
  'unknown',
  'unsure',
  'hesitant',
  'sure',
]

export function confidenceLabel(level: string | null | undefined): string {
  if (!level) return ''
  return CONFIDENCE_LABELS[level as ConfidenceLevel] || level
}

export function isUnstableConfidence(level: string | null | undefined): boolean {
  return level === 'hesitant' || level === 'unsure' || level === 'unknown'
}
