import { onMounted, onUnmounted } from 'vue'
import { useRouter, type Router } from 'vue-router'
import { ElMessage } from 'element-plus'
import { isNativeApp } from './useDevice'
import { useAuthStore } from '@/store/auth'
import { getTabs } from '@/config/mobileNav'
import { consumePageBack } from './usePageBack'
import { backToOrigin } from './useNavStack'
import { goToParentPage } from './useHierarchyBack'

/**
 * Android 系统返回键 / 触屏手势返回的全局处理（仅原生 App 环境生效，Web 端零影响）
 *
 * 与页面上那枚「返回上一级」箭头的分工：
 * - 本处理器（物理键/手势）：退回「真实的上一个动作」——优先回访问栈里的来源页，
 *   用户从哪来就回哪，符合系统返回手势的直觉；
 * - 顶栏/桌面端箭头（MobileLayout / MainLayout goBack）：按目录层级退到上一层。
 *
 * 优先级：
 *   1. 有弹窗/抽屉打开 -> 关闭最上层弹层（派发 Escape，复用 Element Plus 的 ESC 关闭机制）
 *   2. 非 Tab 根页面   -> 页面逐级后退 / 真实来源页 / 来源不可用时目录上一层
 *   3. Tab 根页面非首页 -> 回到首页
 *   4. 首页/登录页     -> 3 秒内按两次退出 App
 */

const EXIT_CONFIRM_INTERVAL = 3000
let lastBackTime = 0

/** 首页与登录页：返回键在这些页面上触发"双击退出" */
const EXIT_PAGES = ['/portal', '/dashboard', '/login']

/** 是否有可见的 Element Plus 遮罩层（dialog / drawer / message-box 共用 .el-overlay） */
function hasVisibleOverlay(): boolean {
  const overlays = document.querySelectorAll<HTMLElement>('.el-overlay')
  return Array.from(overlays).some((el) => el.style.display !== 'none')
}

/** 派发 Escape 按键，交给 Element Plus 关闭最上层弹层 */
function dispatchEscape() {
  document.dispatchEvent(
    new KeyboardEvent('keydown', { key: 'Escape', code: 'Escape', bubbles: true })
  )
}

async function handleBackButton(router: Router) {
  // 1. 弹层优先：只关弹层，不动页面
  if (hasVisibleOverlay()) {
    dispatchEscape()
    return
  }

  const authStore = useAuthStore()
  const path = router.currentRoute.value.path
  const tabRoots = getTabs(authStore.user?.role).map((t) => t.path)
  const homePath = tabRoots[0] ?? '/portal'

  // 2. 非 Tab 根页面：物理返回键 / 手势返回 = 真实的上一个动作
  if (!tabRoots.includes(path) && !EXIT_PAGES.includes(path)) {
    // 2a. 钻取页（语法/情景对话知识树）自己知道上一层，先让它的逐级后退接管
    if (consumePageBack()) return
    // 2b. 真实进入来源（访问栈）：用户从哪来就回哪
    if (backToOrigin(router)) return
    // 2c. 来源不可用（冷启动、栈不足）才按目录的上一层兜底
    if (goToParentPage(router, homePath)) return
    router.push(homePath)
    return
  }

  // 3. Tab 根页面但不是首页：回首页
  if (!EXIT_PAGES.includes(path)) {
    router.push(homePath)
    return
  }

  // 4. 首页/登录页：双击退出
  const now = Date.now()
  if (now - lastBackTime < EXIT_CONFIRM_INTERVAL) {
    const { App } = await import('@capacitor/app')
    App.exitApp()
  } else {
    lastBackTime = now
    ElMessage({ message: '再按一次退出应用', duration: 2000, grouping: true })
  }
}

/**
 * 在 App.vue 挂载一次即可。
 * 注册监听后 Capacitor 不再执行默认返回行为，由本处理器全权接管。
 */
export function useBackButton() {
  const router = useRouter()
  let removeListener: (() => void) | null = null

  onMounted(async () => {
    if (!isNativeApp()) return
    try {
      const { App } = await import('@capacitor/app')
      const handle = await App.addListener('backButton', () => {
        handleBackButton(router)
      })
      removeListener = () => handle.remove()
    } catch (e) {
      console.warn('backButton listener init failed:', e)
    }
  })

  onUnmounted(() => {
    removeListener?.()
    removeListener = null
  })
}
