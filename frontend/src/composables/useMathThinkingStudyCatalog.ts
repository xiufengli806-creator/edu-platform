import { ref } from 'vue'
import { getPublishedThinkingStudyCourses } from '@/api/mathThinking'
import { mathThinkingStudyCourses } from '@/config/mathThinkingStudyCourses'
import type { MathThinkingStudyCourse } from '@/types/mathThinkingStudy'

const courses = ref<MathThinkingStudyCourse[]>(mathThinkingStudyCourses.map((course) => structuredClone(course)))
let loaded = false
let loading: Promise<void> | null = null

export function useMathThinkingStudyCatalog() {
  async function loadPublishedCourses(force = false) {
    if (loaded && !force) return
    if (loading) return loading
    loading = (async () => {
      try {
        const versions = await getPublishedThinkingStudyCourses()
        const merged = new Map(courses.value.map((course) => [course.id, course]))
        versions
          .filter((item) => item.content?.format === 'study-v1')
          .forEach((item) => merged.set(item.courseId, item.content))
        courses.value = [...merged.values()]
        loaded = true
      } catch {
        // 离线时继续使用随应用发布的课程模板。
      } finally {
        loading = null
      }
    })()
    return loading
  }

  function getCourse(id: string) {
    try {
      const preview = sessionStorage.getItem(`math-thinking-study-preview:${id}`)
      if (preview) return JSON.parse(preview) as MathThinkingStudyCourse
    } catch {
      // 预览数据损坏时回退到已发布课程。
    }
    return courses.value.find((course) => course.id === id)
  }

  void loadPublishedCourses()
  return { courses, getCourse, loadPublishedCourses }
}
