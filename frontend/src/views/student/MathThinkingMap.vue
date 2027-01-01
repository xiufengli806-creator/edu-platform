<template>
  <div class="thinking-page thinking-map" data-subject="math">
    <ThinkingBrandBar back @back="router.push('/student/math/thinking')" />

    <section class="thinking-map__intro thinking-reveal">
      <span class="thinking-eyebrow">一年级 · 上学期</span>
      <h1>沿着思维小路<br>发现数学</h1>
      <p>6 个主题，18 次小探索。不赶路，把每一步走明白。</p>
      <div class="thinking-map__progress">
        <strong>{{ completedCount }}<small>/ 18 关</small></strong>
        <div><i :style="{ width: `${Math.max(6, completedCount / 18 * 100)}%` }"></i></div>
      </div>
    </section>

    <section class="thinking-trail" aria-label="一年级上学期课程地图">
      <svg class="thinking-trail__line" viewBox="0 0 600 980" preserveAspectRatio="none" aria-hidden="true">
        <path d="M160 45 C430 105 425 245 245 300 C65 355 100 510 355 565 C560 610 475 765 225 815 C120 836 135 925 315 960" />
      </svg>

      <article
        v-for="(theme, index) in thinkingThemes"
        :key="theme.id"
        class="thinking-node"
        :class="[`thinking-node--${index + 1}`, { 'is-locked': !theme.available }]"
      >
        <button type="button" :disabled="!theme.available" :aria-label="`${theme.title}，${theme.available ? '可以学习' : '尚未开放'}`" @click="openTheme(theme.id)">
          <span v-if="theme.available && themeProgress(theme.id) >= theme.lessonIds.length">✓</span>
          <span v-else-if="theme.available">{{ themeProgress(theme.id) ? '••' : theme.order }}</span>
          <el-icon v-else><Lock /></el-icon>
        </button>
        <div>
          <small>主题 {{ String(theme.order).padStart(2, '0') }}</small>
          <h2>{{ theme.title }}</h2>
          <p>{{ theme.subtitle }}</p>
          <b v-if="theme.available">{{ themeProgress(theme.id) }}/{{ theme.lessonIds.length }} 关</b>
          <b v-else>循序解锁</b>
          <div v-if="theme.available" class="thinking-stage-list" :aria-label="`${theme.title}的三个关卡`">
            <button
              v-for="item in themeLessons(theme.id)"
              :key="item.id"
              type="button"
              :disabled="!isLessonUnlocked(item.id)"
              :class="{
                'is-complete': state.completedLessonIds.includes(item.id),
                'is-current': nextLesson.id === item.id && !state.completedLessonIds.includes(item.id),
              }"
              :aria-label="`第 ${item.order} 关，${item.title}${isLessonUnlocked(item.id) ? '' : '，未解锁'}`"
              @click.stop="openLesson(item.id)"
            >
              <span>{{ state.completedLessonIds.includes(item.id) ? '✓' : item.order }}</span>
              <small>{{ item.title }}</small>
            </button>
          </div>
        </div>
      </article>
    </section>

    <button type="button" class="thinking-map__continue" @click="primaryAction">
      <span><small>{{ themeCompleted ? '18 关已完成' : `下一关 · 第 ${nextLesson.order} 关` }}</small>{{ themeCompleted ? '查看学习报告' : nextLesson.title }}</span>
      <el-icon><ArrowRight /></el-icon>
    </button>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight, Lock } from '@element-plus/icons-vue'
import ThinkingBrandBar from '@/components/math-thinking/ThinkingBrandBar.vue'
import { thinkingLessons, thinkingThemes } from '@/config/mathThinking'
import { useMathThinkingProgress } from '@/composables/useMathThinkingProgress'

const router = useRouter()
const { state, completedCount, nextLesson, isLessonUnlocked } = useMathThinkingProgress()
const themeCompleted = computed(() => completedCount.value >= thinkingLessons.length)

function startNext() {
  router.push(`/student/math/thinking/lesson/${nextLesson.value.id}`)
}

function primaryAction() {
  if (themeCompleted.value) router.push('/student/math/thinking/report')
  else startNext()
}

function openLesson(lessonId: string) {
  if (isLessonUnlocked(lessonId)) router.push(`/student/math/thinking/lesson/${lessonId}`)
}

function openTheme(themeId: string) {
  const lessons = themeLessons(themeId)
  const target = lessons.find((item) => !state.value.completedLessonIds.includes(item.id)) ?? lessons[0]
  if (target) openLesson(target.id)
}

function themeLessons(themeId: string) {
  return thinkingLessons.filter((item) => item.themeId === themeId)
}

function themeProgress(themeId: string) {
  return themeLessons(themeId).filter((item) => state.value.completedLessonIds.includes(item.id)).length
}
</script>

<style scoped>
.thinking-map { min-height: 1750px; padding-bottom: 110px; }
/* overflow 只约束装饰层：::after 的圆环 right:-60px 会把内容区顶宽（审计 F11） */
.thinking-map__intro { position: relative; padding: 25px 8px 10px; overflow: hidden; }
.thinking-map__intro::after { position: absolute; width: 150px; height: 150px; right: -60px; top: 0; border: 1px solid rgba(56,70,168,.13); border-radius: 50%; content: ''; }
.thinking-map__intro h1 { margin: 9px 0; font-size: clamp(31px, 6vw, 44px); line-height: 1.18; }
.thinking-map__intro p { max-width: 450px; color: #77798a; font-size: 12px; }
.thinking-map__progress { display: flex; align-items: center; gap: 14px; margin-top: 18px; }
.thinking-map__progress strong { color: #3846a8; font-size: 24px; }
.thinking-map__progress small { margin-left: 3px; color: #77798a; font-size: 10px; font-weight: 500; }
.thinking-map__progress > div { height: 6px; flex: 1; overflow: hidden; border-radius: 99px; background: #ece3d4; }
.thinking-map__progress i { display: block; height: 100%; border-radius: inherit; background: #f07855; }

.thinking-trail { position: relative; height: 1450px; max-width: 650px; margin: 14px auto 0; }
.thinking-trail__line { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
.thinking-trail__line path { fill: none; stroke: rgba(56,70,168,.2); stroke-width: 4; stroke-dasharray: 10 11; stroke-linecap: round; }
.thinking-node { position: absolute; display: flex; align-items: center; gap: 13px; }
.thinking-node > button { display: grid; width: 70px; height: 70px; flex: 0 0 auto; place-items: center; border: 7px solid rgba(255,255,255,.85); border-radius: 50% 50% 50% 19px; color: white; background: #f07855; box-shadow: 0 8px 0 rgba(240,120,85,.16); font: 800 20px var(--font-family-display); cursor: pointer; transform: rotate(-5deg); }
.thinking-node > div { min-width: 135px; padding: 12px 14px; border: 1px solid rgba(32,36,60,.06); border-radius: 17px 17px 17px 5px; background: rgba(255,255,255,.82); box-shadow: 0 7px 20px rgba(55,52,82,.06); }
.thinking-node small { color: #7fb99b; font-size: 8px; font-weight: 800; letter-spacing: .08em; }
.thinking-node h2 { margin: 3px 0 1px; font-size: 16px; }
.thinking-node p { margin: 0 0 5px; color: #77798a; font-size: 10px; }
.thinking-node b { color: #77798a; font-size: 9px; }
.thinking-stage-list { display: flex; gap: 5px; margin-top: 10px; padding-top: 9px; border-top: 1px dashed rgba(56,70,168,.18); }
.thinking-stage-list button { display: flex; min-width: 0; flex: 1; flex-direction: column; align-items: center; gap: 3px; padding: 5px 3px; border: 1px solid rgba(56,70,168,.12); border-radius: 9px; color: #77798a; background: #f7f2e9; cursor: pointer; }
.thinking-stage-list button > span { display: grid; width: 20px; height: 20px; place-items: center; border-radius: 50%; color: white; background: #a9abb5; font-size: 10px; font-weight: 800; }
.thinking-stage-list button > small { max-width: 54px; overflow: hidden; color: inherit; font-size: 7px; letter-spacing: 0; text-overflow: ellipsis; white-space: nowrap; }
.thinking-stage-list button.is-complete { color: #4e876d; background: rgba(127,185,155,.12); }.thinking-stage-list button.is-complete > span { background: #7fb99b; }
.thinking-stage-list button.is-current { border-color: rgba(240,120,85,.38); color: #c95f42; background: rgba(240,120,85,.09); }.thinking-stage-list button.is-current > span { background: #f07855; box-shadow: 0 0 0 3px rgba(240,120,85,.13); }
.thinking-stage-list button:disabled { cursor: not-allowed; opacity: .45; }
.thinking-node.is-locked { filter: grayscale(.7); opacity: .62; }
.thinking-node.is-locked > button { background: #9da0ad; cursor: not-allowed; }
.thinking-node:not(.is-locked) { z-index: 3; }
.thinking-node--1 { z-index: 2; left: 8%; top: 1%; }
.thinking-node:not(.is-locked) > div { min-width: 220px; }
.thinking-node--2 { right: 4%; top: 16%; }
.thinking-node--3 { left: 11%; top: 32%; }
.thinking-node--4 { right: 7%; top: 48%; }
.thinking-node--5 { left: 4%; top: 65%; }
.thinking-node--6 { right: 10%; top: 85%; }
.thinking-node--2 > button, .thinking-node--5 > button { background: #3846a8; }
.thinking-node--3 > button, .thinking-node--6 > button { background: #7fb99b; }

.thinking-map__continue { position: sticky; z-index: 5; bottom: 12px; display: flex; width: min(500px, calc(100% - 16px)); min-height: 62px; align-items: center; justify-content: space-between; margin: -70px auto 0; padding: 10px 18px; border: 0; border-radius: 19px 19px 19px 7px; color: white; background: #3846a8; box-shadow: 0 14px 35px rgba(40,51,127,.3); font-weight: 800; cursor: pointer; }
.thinking-map__continue span, .thinking-map__continue small { display: block; text-align: left; }
.thinking-map__continue small { margin-bottom: 2px; color: #ffca66; font-size: 9px; }

@media (max-width: 520px) {
  .thinking-map { min-height: 1740px; }
  .thinking-trail { height: 1450px; }
  .thinking-node { gap: 7px; }
  .thinking-node > button { width: 61px; height: 61px; }
  .thinking-node > div { min-width: 118px; padding: 10px; }
  .thinking-node:not(.is-locked) > div { min-width: 220px; }
  .thinking-node--1, .thinking-node--3, .thinking-node--5 { left: 0; }
  .thinking-node--2, .thinking-node--4, .thinking-node--6 { right: 0; }
  .thinking-node--3 { top: 32%; }
}
</style>
