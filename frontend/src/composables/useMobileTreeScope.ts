import { computed, ref, watch, type ComputedRef } from 'vue'
import { useDevice } from './useDevice'

interface CatalogTopic { code: string; name: string }
interface CatalogCategory extends CatalogTopic { children: CatalogTopic[] }
interface CatalogBoard extends CatalogTopic { children: CatalogCategory[] }

/** 只收敛移动目录的展示范围；原始树与跨分类选择保持不变。 */
export function useMobileTreeScope<T extends CatalogBoard>(boards: ComputedRef<T[]>, initialBoard = '') {
  const { isMobile } = useDevice()
  const boardCode = ref(initialBoard)
  const categoryCode = ref('')
  const page = ref(1)
  const board = computed(() => boards.value.find(b => b.code === boardCode.value) || boards.value[0])
  const category = computed(() => board.value?.children.find(c => c.code === categoryCode.value) || board.value?.children[0])
  const total = computed(() => category.value?.children.length || 0)
  const visibleBoards = computed(() => {
    if (!isMobile.value) return boards.value
    if (!board.value || !category.value) return []
    return [{ ...board.value, children: [{ ...category.value, children: category.value.children.slice((page.value - 1) * 6, page.value * 6) }] }]
  })
  watch(boardCode, () => { categoryCode.value = ''; page.value = 1 })
  watch(categoryCode, () => { page.value = 1 })
  return { isMobile, boardCode, categoryCode, page, board, category, total, visibleBoards }
}
