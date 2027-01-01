import { ref, onScopeDispose } from 'vue'

/**
 * 横屏检测 composable（模块级单例，多处复用只挂一次监听）
 * - 用 matchMedia('(orientation: landscape)') 而非 resize 计算，旋转时实时回调
 * - 兼容仅支持 addListener 的旧内核（Safari < 14 / 老 WebView）
 * 布局本身仍由 CSS 媒体查询驱动，这里只提供「需要 JS 参与」的开关（如隐藏外壳 chrome、显示退出按钮）
 */
const isLandscape = ref(typeof window !== 'undefined' ? window.matchMedia('(orientation: landscape)').matches : false)
let listenerCount = 0

function handleChange(e: MediaQueryListEvent) {
  isLandscape.value = e.matches
}

export function useLandscape() {
  if (typeof window === 'undefined') return { isLandscape }

  const mq = window.matchMedia('(orientation: landscape)')
  if (listenerCount === 0) {
    isLandscape.value = mq.matches
    if (mq.addEventListener) mq.addEventListener('change', handleChange)
    else mq.addListener(handleChange)
  }
  listenerCount++

  onScopeDispose(() => {
    listenerCount--
    if (listenerCount <= 0) {
      listenerCount = 0
      if (mq.removeEventListener) mq.removeEventListener('change', handleChange)
      else mq.removeListener(handleChange)
    }
  })

  return { isLandscape }
}
