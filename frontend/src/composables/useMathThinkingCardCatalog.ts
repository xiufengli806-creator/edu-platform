import { ref } from 'vue'
import { getPublishedThinkingCardCourses } from '@/api/mathThinking'
import { thinkingCardCourses } from '@/config/mathThinkingCards'
import type { ThinkingCardCourse } from '@/types/mathThinkingCards'

const courses = ref<ThinkingCardCourse[]>(thinkingCardCourses.map((course) => structuredClone(course)))
let loaded = false
let loading: Promise<void> | null = null

function mergePublished(published: ThinkingCardCourse[]) {
  const merged = new Map(courses.value.map((course) => [course.id, course]))
  published.forEach((course) => merged.set(course.id, course))
  courses.value = [...merged.values()]
}

export function useMathThinkingCardCatalog() {
  async function loadPublishedCourses(force = false) {
    if (loaded && !force) return
    if (loading) return loading
    loading = (async () => {
      try {
        const versions = await getPublishedThinkingCardCourses()
        mergePublished(versions.map((item) => item.content))
        loaded = true
      } catch {
        // 网络或服务不可用时继续使用随应用发布的六个基础主题。
      } finally {
        loading = null
      }
    })()
    return loading
  }

  function getCourse(id: string) {
    try {
      const preview = sessionStorage.getItem(`math-thinking-card-preview:${id}`)
      if (preview) return JSON.parse(preview) as ThinkingCardCourse
    } catch {
      // 预览数据损坏时忽略，继续使用已发布内容。
    }
    return courses.value.find((course) => course.id === id)
  }

  void loadPublishedCourses()

  return { courses, getCourse, loadPublishedCourses }
}
