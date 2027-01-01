import { computed, watch } from 'vue'
import { useAuthStore } from '@/store/auth'
import { resolveUiMode, type UiMode } from '@/styles/tokens'

/**
 * 按角色切换 document.documentElement[data-ui]
 * console = 管理/教师；learn = 学生/家长
 */
export function useUiMode() {
  const authStore = useAuthStore()

  const mode = computed<UiMode>(() => resolveUiMode(authStore.user?.role))

  function apply(next: UiMode) {
    document.documentElement.dataset.ui = next
  }

  watch(
    mode,
    (next) => apply(next),
    { immediate: true },
  )

  return { mode }
}
