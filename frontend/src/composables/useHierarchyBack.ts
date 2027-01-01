import type { Router } from 'vue-router'
import { getParentRoute } from '@/config/mobileNav'

/**
 * 页面上那枚「返回」箭头的目标：导航目录的上一层
 *
 * 分工（与触屏/物理返回键区分开）：
 * - 物理返回键 / 手势返回（useBackButton）：回「真实的上一个动作」，即访问栈里的来源页；
 * - 页面箭头（MobileLayout / MainLayout 顶栏）：不管从哪进来，永远退到目录的上一层，
 *   这样同一层的返回位置是固定的，不会出现「同一个页面按箭头去向不同」。
 *
 * 上一层的算法：
 *   1. 精确映射 / 前缀规则（config/mobileNav）
 *   2. 没有映射的深层页（如 thinking/lesson/:id）：逐段截断 URL，取第一个真实存在的父路径
 *   3. 都不可用才回落到调用方给的首 Tab 首页
 *
 * 截断结果会用路由表校验，避免出现「push 到一个不存在的父路径」被 404 接住，
 * 或「父路径就是自己」导致原地打转、按了没反应。
 */

/** 路径是否命中真实路由（兜底 404 记录、根路径都不算） */
function routeExists(router: Router, path: string): boolean {
  if (!path || path === '/') return false
  const resolved = router.resolve(path)
  if (!resolved.matched.length) return false
  return !resolved.matched.some((record) => String(record.path).includes('pathMatch'))
}

/**
 * 计算当前页目录上的上一层路径。
 * 返回 null 表示已经无处可退（当前就在兜底首页），调用方自行决定双击退出等行为。
 */
export function resolveParentPage(router: Router, fallback = '/portal'): string | null {
  const current = router.currentRoute.value.path

  // 1. 显式映射 / 前缀规则（getParentRoute 未命中时返回传入的兜底串，这里传空串以便区分）
  const mapped = getParentRoute(current, '')
  if (mapped && mapped !== current && routeExists(router, mapped)) return mapped

  // 2. 逐段截断：/a/b/c → /a/b → /a，取第一个真实存在的路由
  let candidate = current.replace(/\/+$/, '')
  while (true) {
    const cut = candidate.lastIndexOf('/')
    if (cut <= 0) break
    candidate = candidate.slice(0, cut)
    if (candidate && candidate !== current && routeExists(router, candidate)) return candidate
  }

  // 3. 兜底首页
  if (fallback && fallback !== current && routeExists(router, fallback)) return fallback
  return null
}

/**
 * 统一的返回导航：回目录上一层。
 * 返回 true 表示已发起导航；false 表示无处可退。
 */
export function goToParentPage(router: Router, fallback = '/portal'): boolean {
  const target = resolveParentPage(router, fallback)
  if (!target) return false
  // 被路由守卫取消（如未完成确认弹窗）时静默：目标已是最上层目录，不会原地打转
  router.push(target).catch(() => {})
  return true
}
