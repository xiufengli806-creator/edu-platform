import { ref } from 'vue'
import type { Router } from 'vue-router'

/**
 * 应用内访问栈
 *
 * 背景：全局返回此前只按 parentRouteMap 静态映射算父级，用户从哪个页面进来
 * 并不会被记住（例如从「知识讲解详情」进入练习，返回却跳回乐园首页）。
 *
 * 机制：router.afterEach 维护一条 fullPath 栈；返回时优先跳栈内真实来源，
 * 来源不可用（栈深不足/被重定向污染）时由调用方回退 getParentRoute。
 * 后退导航成功后把被退掉的页面截出栈，避免「返回→再返回」弹回刚离开的页面。
 */
const stack = ref<string[]>([])

/** 在 router/index.ts 中挂载一次即可 */
export function initNavStack(router: Router): void {
  router.afterEach((to, from, failure) => {
    // 被守卫取消/重复的导航没有真正切换页面，不改变栈。
    // 否则「取消离开」也会把未到达的目标页压进栈，导致下一次返回退化成
    // 跳到当前页的重复导航而被静默吞掉（F14 实测：二次点返回无弹窗）。
    if (failure) return
    // 冷启动或进入登录页：重建栈，避免带出上一账号/上一页的过期来源
    if (to.path === '/login' || !from.matched.length) {
      stack.value = [to.fullPath]
      return
    }
    const s = stack.value
    const last = s[s.length - 1]
    if (to.fullPath === last) return
    // 命中「返回真实来源」导航：弹出当前页，栈顶即为到达页
    if (s.length >= 2 && to.fullPath === s[s.length - 2]) {
      s.pop()
      return
    }
    s.push(to.fullPath)
    // 控制栈深，长会话下防止无界增长
    if (s.length > 50) s.shift()
  })
}

/**
 * 尝试返回真实来源：返回 true 表示已发起导航；
 * 栈不足或异常时返回 false，调用方继续用 parentRouteMap 兜底。
 */
export function backToOrigin(router: Router): boolean {
  const s = stack.value
  if (s.length < 2) return false
  const target = s[s.length - 2]
  if (!target || target === s[s.length - 1]) return false
  router.push(target).catch(() => {
    /* 被路由守卫取消（如未完成确认弹窗）：栈保持不变 */
  })
  return true
}
