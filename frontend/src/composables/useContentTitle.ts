import { ref, onBeforeUnmount, type ComputedRef, computed } from 'vue'

/**
 * 「页面自带主标题」感知
 *
 * 背景：桌面端全局顶栏与页内 PageHeader 经常重复显示同一标题（如「用户管理」），
 * 违反「任一页面只有一个视觉主标题」。
 *
 * 机制：PageHeader 挂载时自增计数；MainLayout 计数大于 0 时隐藏顶栏标题，
 * 只保留位置返回与账号操作。移动端顶栏是导航条形态，不消费该状态。
 */
const activeCount = ref(0)

/** PageHeader 在 setup 中调用一次 */
export function useContentTitle(): void {
  activeCount.value += 1
  onBeforeUnmount(() => {
    activeCount.value = Math.max(0, activeCount.value - 1)
  })
}

/** MainLayout 消费：当前页面是否已有内容级主标题 */
export const hasContentTitle: ComputedRef<boolean> = computed(() => activeCount.value > 0)
