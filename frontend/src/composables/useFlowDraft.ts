import { useAuthStore } from '@/store/auth'

/**
 * F14：未完成答题流程的本地草稿（口算天天练 / 语法闯关共用）。
 *
 * 只存在本机、按用户隔离；完整提交或用户明确「重新开始」后清除。
 * 统计口径：未完成离开不算成绩，草稿只为下次续答——
 * 「完成全部题目才计入统计」这一点由各页面在离开确认里说明。
 */

export interface FlowDraft<T> {
  savedAt: number
  data: T
}

const PREFIX = 'edu-flow-draft:'

function draftKey(flow: string): string {
  const uid = useAuthStore().user?.id || 'anonymous'
  return `${PREFIX}${flow}:${uid}`
}

export function saveFlowDraft<T>(flow: string, data: T): void {
  try {
    localStorage.setItem(draftKey(flow), JSON.stringify({ savedAt: Date.now(), data }))
  } catch {
    // 存储被禁用/写满时不影响正常作答，只是失去续答能力
  }
}

export function loadFlowDraft<T>(flow: string): FlowDraft<T> | null {
  try {
    const raw = localStorage.getItem(draftKey(flow))
    if (!raw) return null
    const parsed = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object' || !parsed.data) return null
    return parsed as FlowDraft<T>
  } catch {
    return null
  }
}

export function clearFlowDraft(flow: string): void {
  try {
    localStorage.removeItem(draftKey(flow))
  } catch {
    // 忽略
  }
}

/** 草稿时间转「刚刚 / x 分钟前 / x 小时前」，用于续答弹窗说明 */
export function formatDraftAge(savedAt: number): string {
  const minutes = Math.floor((Date.now() - savedAt) / 60000)
  if (minutes < 1) return '刚刚'
  if (minutes < 60) return `${minutes} 分钟前`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} 小时前`
  return `${Math.floor(hours / 24)} 天前`
}