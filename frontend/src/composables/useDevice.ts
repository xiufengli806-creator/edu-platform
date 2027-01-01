import { ref, computed, onMounted, onUnmounted } from 'vue'

/**
 * 移动端断点（px）：视口宽度小于等于该值时视为移动端
 */
export const MOBILE_BREAKPOINT = 768

/**
 * 平板/窄桌面断点（px）：769–1024 为平板档（P1-6 三档布局），
 * 优先折叠侧栏与紧凑内边距；> 1024 为完整桌面档
 */
export const TABLET_BREAKPOINT = 1024

// 模块级单例状态，避免多组件重复监听 resize
const viewportWidth = ref(typeof window !== 'undefined' ? window.innerWidth : 1024)
let listenerCount = 0

function handleResize() {
  viewportWidth.value = window.innerWidth
}

/**
 * 是否运行在 Capacitor 原生容器内（Android/iOS App）
 */
export function isNativeApp(): boolean {
  const cap = (window as any).Capacitor
  return !!(cap && typeof cap.isNativePlatform === 'function' && cap.isNativePlatform())
}

/**
 * 设备检测 composable
 * - isMobile: 视口宽度 <= 768px 或运行在原生 App 容器内
 * - isNative: 是否原生 App 环境
 */
export function useDevice() {
  onMounted(() => {
    if (listenerCount === 0) {
      window.addEventListener('resize', handleResize)
    }
    listenerCount++
    handleResize()
  })

  onUnmounted(() => {
    listenerCount--
    if (listenerCount <= 0) {
      listenerCount = 0
      window.removeEventListener('resize', handleResize)
    }
  })

  const isNative = computed(() => isNativeApp())
  const isMobile = computed(() => isNative.value || viewportWidth.value <= MOBILE_BREAKPOINT)
  // 平板/窄桌面档：非移动且宽度 <= 1024（原生 App 始终走移动布局，不属此档）
  const isTablet = computed(() => !isMobile.value && viewportWidth.value <= TABLET_BREAKPOINT)

  return {
    viewportWidth,
    isMobile,
    isTablet,
    isNative,
  }
}
