<template>
  <div class="thinking-page thinking-home" data-subject="math">
    <ThinkingBrandBar />

    <section class="thinking-welcome thinking-reveal">
      <div>
        <span class="thinking-eyebrow">{{ dateLabel }}</span>
        <h1>{{ greeting }}，{{ displayName }}</h1>
        <p>今天只探索一个小问题。</p>
      </div>
      <div class="thinking-buddy" aria-hidden="true"><i></i><i></i><b>?</b></div>
    </section>

    <section class="thinking-focus thinking-reveal thinking-delay-1">
      <div class="thinking-focus__grid" aria-hidden="true"></div>
      <div class="thinking-focus__top">
        <span><i></i> 今日探索</span>
        <small>{{ semesterComplete ? '18 次探索已完成' : `约 ${nextLesson.minutes} 分钟` }}</small>
      </div>
      <div class="thinking-focus__body">
        <div v-if="semesterComplete" class="thinking-complete-symbol" aria-hidden="true">✓</div>
        <div v-else-if="nextLesson.kind === 'matching'" class="thinking-match-symbol" aria-hidden="true">
          <span>●</span><span>●</span><span>●</span><span class="is-ghost">●</span>
        </div>
        <div v-else-if="nextLesson.kind === 'composition'" class="thinking-compose-symbol" aria-hidden="true">
          <span>{{ nextLesson.totalCount }}</span><i>→</i><b>2 + ?</b>
        </div>
        <div v-else-if="nextLesson.kind === 'number-line'" class="thinking-line-symbol" aria-hidden="true">
          <i></i><span>{{ nextLesson.startPosition }}</span><b>→</b><span>{{ nextLesson.targetPosition }}</span>
        </div>
        <div v-else-if="nextLesson.kind === 'whole-part'" class="thinking-whole-symbol" aria-hidden="true">
          <strong>?</strong><span>{{ nextLesson.knownPart ?? nextLesson.wholeCount }}</span><span>{{ nextLesson.targetPart }}</span>
        </div>
        <div v-else-if="nextLesson.kind === 'balance'" class="thinking-balance-symbol" aria-hidden="true">
          <i></i><span>●●</span><b>=</b><span>?</span>
        </div>
        <div v-else class="thinking-sort-symbol" aria-hidden="true">
          <span>●</span><span>▲</span><i>→</i><b>●●</b><b>▲</b>
        </div>
        <div>
          <small>{{ semesterComplete ? '一年级 · 上学期' : `${nextThemeTitle} · 第 ${nextLesson.order} 关` }}</small>
          <h2>{{ semesterComplete ? '这段思维小路走完啦' : nextLesson.title }}</h2>
          <p>{{ semesterComplete ? '18 次探索、6 张主题方法卡，都已经收进成长册。' : nextLesson.question }}</p>
        </div>
      </div>
      <button type="button" class="thinking-primary" @click="startLesson">
        <span>{{ semesterComplete ? '查看完整课程地图' : completedCount ? '继续探索' : '开始探索' }}</span>
        <el-icon><ArrowRight /></el-icon>
      </button>
    </section>

    <section class="thinking-course-hub thinking-reveal thinking-delay-2">
      <header class="course-hub-head">
        <div class="course-hub-count"><strong>{{ studyCourses.length }}</strong><span>门方法课</span></div>
        <div>
          <span class="thinking-eyebrow">METHOD LIBRARY</span>
          <h2>按能力分组，找到今天要练的方法</h2>
          <p>所有课程都已开放，“建议先学”只是学习路线，不限制自由选择。</p>
        </div>
        <div class="course-hub-summary"><b>{{ completedStudyCount }}</b><span>已完成</span></div>
      </header>

      <div class="course-group-list">
        <article v-for="(group,index) in courseGroups" :key="group.id" class="course-group" :style="{ '--group-accent': group.color }">
          <header class="course-group-head">
            <div class="course-group-index"><span>{{ group.glyph }}</span><b>{{ String(index+1).padStart(2,'0') }}</b></div>
            <div><h3>{{ group.title }}</h3><p>{{ group.note }}</p></div>
            <small>{{ group.courses.length }} 门课</small>
          </header>

          <div class="course-tile-grid">
            <button
              v-for="(course,courseIndex) in group.courses"
              :key="course.id"
              type="button"
              class="course-tile"
              :class="`is-${courseStatus(course).key}`"
              @click="openCourse(course.id)"
            >
              <span class="course-tile-top"><i>{{ courseStatus(course).label }}</i><em>{{ String(courseIndex+1).padStart(2,'0') }}</em></span>
              <strong>{{ course.title }}</strong>
              <small>{{ course.subtitle }}</small>
              <span class="course-tile-meta"><i>{{ course.estimatedMinutes }} 分钟 · {{ course.questions.length }} 题</i><b>{{ courseProgress(course) }}%</b></span>
              <span class="course-tile-progress"><i :style="{ width: `${courseProgress(course)}%` }"></i></span>
            </button>
          </div>
        </article>
      </div>

      <footer class="course-hub-note"><span>∞</span><p><strong>不设锁，随时可选</strong>完成记录只用来帮你找到下一步，不会挡住任何课程。</p></footer>
    </section>

    <section class="thinking-section thinking-reveal thinking-delay-2">
      <div class="thinking-section__heading">
        <div>
          <span class="thinking-eyebrow">我的思维能量</span>
          <h2>每一种能力都在长大</h2>
        </div>
        <button type="button" @click="router.push('/student/math/thinking/map')">看地图</button>
      </div>
      <div class="thinking-ability-grid">
        <article v-for="(ability, key) in thinkingAbilities" :key="key" class="thinking-ability-card" :style="{ '--ability-color': ability.color }">
          <div class="thinking-ability-card__glyph">{{ ability.glyph }}</div>
          <strong>{{ ability.label }}</strong>
          <span>{{ ability.note }}</span>
          <div><i :style="{ width: `${Math.min(abilityScores[key], 100)}%` }"></i></div>
        </article>
      </div>
    </section>

    <section class="thinking-review-card thinking-reveal thinking-delay-3">
      <div class="thinking-review-card__stamp">{{ completedCount }}/{{ thinkingLessons.length }}</div>
      <div>
        <span class="thinking-eyebrow">学习记录</span>
        <h2>{{ completedCount ? '方法已经收进成长册' : '第一次探索从配一配开始' }}</h2>
        <p>{{ recordDescription }}</p>
      </div>
      <button type="button" @click="router.push('/student/math/thinking/report')">看学习报告</button>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight } from '@element-plus/icons-vue'
import ThinkingBrandBar from '@/components/math-thinking/ThinkingBrandBar.vue'
import { thinkingAbilities, thinkingLessons, thinkingThemes } from '@/config/mathThinking'
import { useMathThinkingProgress } from '@/composables/useMathThinkingProgress'
import { useMathThinkingStudyCatalog } from '@/composables/useMathThinkingStudyCatalog'
import { useAuthStore } from '@/store/auth'
import type { MathThinkingStudyCourse } from '@/types/mathThinkingStudy'

const router = useRouter()
const authStore = useAuthStore()
const { state: thinkingProgressState, completedCount, nextLesson, abilityScores, syncStatus } = useMathThinkingProgress()
const { courses: studyCourses } = useMathThinkingStudyCatalog()
const courseGroupDefinitions = [
  { id: 'quantity', title: '数量关系', note: '从整体与部分出发，逐步理解和、差与等量关系。', glyph: '∴', color: '#c65b43', courseIds: ['picture-equations', 'fill-numbers', 'compare-difference', 'sum-difference', 'move-to-equalize'] },
  { id: 'reasoning', title: '规律推理', note: '按顺序观察、列举和排除，让每一个结论都有根据。', glyph: '→', color: '#3f6681', courseIds: ['pattern', 'simple-enumeration', 'simple-logic', 'queue'] },
  { id: 'space', title: '图形与量感', note: '用分类、对齐、拼搭和计数，建立稳定的空间感觉。', glyph: '◇', color: '#2f7a68', courseIds: ['count-shapes', 'shape-puzzle', 'matchstick-intro', 'quantity-sense'] },
  { id: 'life', title: '生活应用', note: '把时间、钱币和日常情境变成看得懂的数量关系。', glyph: '○', color: '#a8782d', courseIds: ['age', 'time-money', 'word-problem-reading'] },
]

const courseGroups = computed(() => {
  const courseMap = new Map(studyCourses.value.map(course => [course.id, course]))
  const groups = courseGroupDefinitions.map(group => ({
    ...group,
    courses: group.courseIds.map(id => courseMap.get(id)).filter((item): item is MathThinkingStudyCourse => Boolean(item)),
  }))
  const groupedIds = new Set(courseGroupDefinitions.flatMap(group => group.courseIds))
  const otherCourses = studyCourses.value.filter(course => !groupedIds.has(course.id))
  if (otherCourses.length) groups.push({ id: 'other', title: '其他方法课', note: '新发布的课程会先收在这里。', glyph: '+', color: '#78658a', courseIds: [], courses: otherCourses })
  return groups.filter(group => group.courses.length)
})

const recommendedCourseId = computed(() => courseGroups.value
  .flatMap(group => group.courses)
  .find(course => !thinkingProgressState.value.cardCourseRecords[course.id]?.study?.completedAt)?.id ?? '')

const completedStudyCount = computed(() => studyCourses.value.filter(course => (
  Boolean(thinkingProgressState.value.cardCourseRecords[course.id]?.study?.completedAt)
)).length)

const displayName = computed(() => authStore.user?.real_name || authStore.user?.username || '同学')
const greeting = computed(() => new Date().getHours() < 12 ? '上午好' : new Date().getHours() < 18 ? '下午好' : '晚上好')
const dateLabel = computed(() => new Intl.DateTimeFormat('zh-CN', { month: 'long', day: 'numeric', weekday: 'long' }).format(new Date()))
const nextThemeTitle = computed(() => thinkingThemes.find((theme) => theme.id === nextLesson.value.themeId)?.title ?? '数学思维')
const semesterComplete = computed(() => completedCount.value >= thinkingLessons.length)
const recordDescription = computed(() => {
  if (!completedCount.value) return '完成关卡后，会留下你的方法卡和成长足迹。'
  if (syncStatus.value === 'synced') return `已完成 ${completedCount.value} 关，进度已同步到账号。`
  if (syncStatus.value === 'syncing') return `已完成 ${completedCount.value} 关，正在同步账号进度…`
  if (syncStatus.value === 'offline') return `已完成 ${completedCount.value} 关，当前离线，进度已安全保存在本机。`
  return `已完成 ${completedCount.value} 关，进度已保存在本机。`
})

function startLesson() {
  router.push(semesterComplete.value ? '/student/math/thinking/map' : `/student/math/thinking/lesson/${nextLesson.value.id}`)
}

function openCourse(courseId: string) {
  router.push(`/student/math/thinking/study-course/${courseId}`)
}

function courseProgress(course: MathThinkingStudyCourse) {
  const record = thinkingProgressState.value.cardCourseRecords[course.id]?.study
  if (!record) return 0
  const correctCount = course.questions.filter(question => record.practiceAttempts[question.id]?.correct).length
  const explanation = Math.min(record.explanationProgress / Math.max(course.explanation.length, 1), 1) * 25
  const example = Math.min(record.exampleProgress / Math.max(course.example.steps.length, 1), 1) * 25
  const practice = correctCount / Math.max(course.questions.length, 1) * 50
  return Math.round(explanation + example + practice)
}

function courseStatus(course: MathThinkingStudyCourse) {
  const record = thinkingProgressState.value.cardCourseRecords[course.id]?.study
  if (record?.completedAt) return { key: 'completed', label: '已完成' }
  if (record && courseProgress(course) > 0) return { key: 'continue', label: '继续学习' }
  if (course.id === recommendedCourseId.value) return { key: 'recommended', label: '建议先学' }
  return { key: 'open', label: '自由选择' }
}
</script>

<style scoped>
.thinking-home { padding-bottom: 28px; }

.thinking-welcome {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 24px 4px 18px;
}

.thinking-welcome h1 { margin: 6px 0 2px; font-size: clamp(25px, 5vw, 34px); }
.thinking-welcome p { margin: 0; color: #77798a; font-size: 13px; }

.thinking-buddy {
  position: relative;
  width: 66px;
  height: 66px;
  flex: 0 0 auto;
  border-radius: 50% 50% 50% 18px;
  background: #ffca66;
  box-shadow: 0 8px 0 rgba(217, 146, 39, .16);
  transform: rotate(5deg);
}

.thinking-buddy i { position: absolute; top: 25px; width: 5px; height: 8px; border-radius: 50%; background: #20243c; }
.thinking-buddy i:first-child { left: 20px; }
.thinking-buddy i:nth-child(2) { right: 20px; }
.thinking-buddy b { position: absolute; right: -7px; top: -13px; color: #3846a8; font: 700 23px var(--font-family-display); }

.thinking-focus {
  position: relative;
  overflow: hidden;
  padding: 20px;
  border-radius: 28px 28px 28px 9px;
  color: white;
  background: #3f4db4;
  box-shadow: 0 14px 0 rgba(56, 70, 168, .12);
}

.thinking-focus__grid { position: absolute; inset: 0; opacity: .12; background-image: linear-gradient(white 1px, transparent 1px), linear-gradient(90deg, white 1px, transparent 1px); background-size: 27px 27px; }
.thinking-focus__top, .thinking-focus__body, .thinking-primary { position: relative; }
.thinking-focus__top { display: flex; align-items: center; justify-content: space-between; font-size: 11px; }
.thinking-focus__top span { padding: 6px 10px; border-radius: 999px; background: rgba(255,255,255,.13); }
.thinking-focus__top i { display: inline-block; width: 7px; height: 7px; margin-right: 5px; border-radius: 50%; background: #ffca66; }
.thinking-focus__body { display: flex; align-items: center; gap: 18px; margin: 24px 0 20px; }
.thinking-focus__body small { opacity: .72; }
.thinking-focus__body h2 { margin: 4px 0 2px; font-size: 27px; color: white; }
.thinking-focus__body p { margin: 0; opacity: .82; font-size: 12px; }
.thinking-match-symbol { display: grid; grid-template-columns: repeat(2, 18px); gap: 8px; padding: 17px; border-radius: 22px 22px 22px 7px; background: rgba(255,255,255,.11); color: #ffca66; }
.thinking-match-symbol .is-ghost { color: transparent; border: 1px dashed rgba(255,255,255,.5); border-radius: 50%; }
.thinking-compose-symbol { display: flex; min-width: 108px; align-items: center; justify-content: center; gap: 7px; padding: 18px 12px; border-radius: 22px 22px 22px 7px; color: #ffca66; background: rgba(255,255,255,.11); }.thinking-compose-symbol span { font: 800 25px var(--font-family-display); }.thinking-compose-symbol i { color: rgba(255,255,255,.55); font-style: normal; }.thinking-compose-symbol b { font-size: 12px; white-space: nowrap; }
.thinking-line-symbol { position: relative; display: flex; min-width: 118px; align-items: center; justify-content: center; gap: 8px; padding: 20px 10px; border-radius: 22px 22px 22px 7px; color: #ffca66; background: rgba(255,255,255,.11); }.thinking-line-symbol::after { position: absolute; right: 17px; bottom: 15px; left: 17px; height: 2px; background: rgba(255,255,255,.3); content: ''; }.thinking-line-symbol i { position: absolute; width: 8px; height: 8px; left: 19px; bottom: 12px; border-radius: 50%; background: #ffca66; }.thinking-line-symbol span, .thinking-line-symbol b { position: relative; z-index: 1; font: 800 18px var(--font-family-display); }.thinking-line-symbol b { color: white; font-size: 12px; }
.thinking-whole-symbol { position: relative; display: grid; min-width: 108px; grid-template-columns: 1fr 1fr; gap: 9px 18px; place-items: center; padding: 12px 17px; border-radius: 22px 22px 22px 7px; color: #ffca66; background: rgba(255,255,255,.11); }.thinking-whole-symbol::before, .thinking-whole-symbol::after { position: absolute; top: 42px; width: 28px; height: 1px; background: rgba(255,255,255,.45); content: ''; }.thinking-whole-symbol::before { left: 28px; transform: rotate(-35deg); }.thinking-whole-symbol::after { right: 28px; transform: rotate(35deg); }.thinking-whole-symbol strong { grid-column: 1 / -1; font: 800 25px var(--font-family-display); }.thinking-whole-symbol span { position: relative; z-index: 1; display: grid; width: 28px; height: 28px; place-items: center; border-radius: 10px; background: rgba(255,255,255,.13); font-weight: 800; }
.thinking-balance-symbol { position: relative; display: flex; min-width: 112px; align-items: center; justify-content: space-between; gap: 7px; padding: 20px 13px 26px; border-radius: 22px 22px 22px 7px; color: #ffca66; background: rgba(255,255,255,.11); }.thinking-balance-symbol::after { position: absolute; right: 14px; bottom: 18px; left: 14px; height: 3px; border-radius: 99px; background: rgba(255,255,255,.5); content: ''; }.thinking-balance-symbol i { position: absolute; bottom: 8px; left: 50%; width: 4px; height: 12px; background: rgba(255,255,255,.55); }.thinking-balance-symbol span { font-size: 10px; font-weight: 800; }.thinking-balance-symbol b { display: grid; width: 25px; height: 25px; place-items: center; border-radius: 50%; color: white; background: rgba(255,255,255,.14); font-size: 13px; }
.thinking-sort-symbol { display: grid; min-width: 112px; grid-template-columns: 1fr 1fr 18px 1fr 1fr; align-items: center; gap: 4px; padding: 20px 10px; border-radius: 22px 22px 22px 7px; color: #ffca66; background: rgba(255,255,255,.11); }.thinking-sort-symbol span { font-size: 18px; }.thinking-sort-symbol span:nth-child(2) { color: #8ed0ad; }.thinking-sort-symbol i { color: white; font-style: normal; }.thinking-sort-symbol b { display: grid; min-height: 29px; place-items: center; border-radius: 9px; background: rgba(255,255,255,.13); font-size: 9px; }.thinking-sort-symbol b:last-child { color: #8ed0ad; }
.thinking-complete-symbol { display: grid; width: 82px; height: 82px; flex: 0 0 auto; place-items: center; border: 2px solid rgba(255,255,255,.42); border-radius: 50% 50% 50% 20px; color: #3846a8; background: #ffca66; box-shadow: 0 7px 0 rgba(31,39,102,.2); font-size: 38px; font-weight: 900; transform: rotate(-4deg); }
.thinking-primary { display: flex; width: 100%; min-height: 50px; align-items: center; justify-content: space-between; padding: 0 18px; border: 0; border-radius: 16px 16px 16px 5px; color: #20243c; background: #ffca66; box-shadow: inset 0 -4px 0 rgba(217,146,39,.18); font-weight: 800; cursor: pointer; }

.thinking-section { margin-top: 36px; }
.thinking-course-hub { position: relative; overflow: hidden; margin-top: 29px; border: 1px solid rgba(40,50,70,.11); border-radius: 27px 27px 27px 8px; background: #fdf9f0; box-shadow: 0 15px 38px rgba(55,52,82,.08); }
.thinking-course-hub::before { position: absolute; inset: 0; pointer-events: none; background-image: radial-gradient(rgba(43,55,68,.055) .7px, transparent .7px); background-size: 12px 12px; content: ''; }
.course-hub-head { position: relative; display: grid; grid-template-columns: 76px 1fr auto; align-items: center; gap: 18px; padding: 22px 24px; color: white; background: #202f3a; }
.course-hub-head::after { position: absolute; right: 105px; bottom: -8px; width: 92px; height: 16px; background: #d7a73d; content: ''; transform: rotate(-2deg); opacity: .88; }
.course-hub-head h2 { margin: 4px 0; color: white; font-size: 19px; }
.course-hub-head p { max-width: 570px; margin: 0; color: rgba(255,255,255,.62); font-size: 10px; }
.course-hub-count { display: grid; width: 68px; height: 68px; place-items: center; align-content: center; border: 1px solid rgba(255,255,255,.28); border-radius: 21px 21px 21px 6px; background: rgba(255,255,255,.06); }
.course-hub-count strong { color: #f1c45c; font: 900 28px var(--font-family-display); line-height: 1; }
.course-hub-count span,.course-hub-summary span { margin-top: 4px; color: rgba(255,255,255,.6); font-size: 8px; font-weight: 800; }
.course-hub-summary { display: grid; min-width: 78px; place-items: center; padding: 12px; border-left: 1px solid rgba(255,255,255,.18); }
.course-hub-summary b { color: #8ed0ad; font: 900 27px var(--font-family-display); }
.course-group-list { position: relative; display: grid; gap: 16px; padding: 22px; }
.course-group { overflow: hidden; border: 1px solid #ddd6ca; border-radius: 18px 18px 18px 5px; background: rgba(255,255,255,.74); }
.course-group-head { display: grid; grid-template-columns: 44px 1fr auto; align-items: center; gap: 12px; min-height: 66px; padding: 10px 15px; border-bottom: 1px solid #e4ddd2; background: color-mix(in srgb, var(--group-accent) 7%, #fffdf8); }
.course-group-index { position: relative; display: grid; width: 40px; height: 40px; place-items: center; border-radius: 13px 13px 13px 4px; color: white; background: var(--group-accent); }
.course-group-index span { font-size: 17px; font-weight: 900; }.course-group-index b { position: absolute; right: -5px; bottom: -5px; display: grid; width: 18px; height: 18px; place-items: center; border: 2px solid #fff; border-radius: 50%; color: var(--group-accent); background: #fff7e8; font-size: 7px; }
.course-group-head h3 { margin: 0; color: #26333b; font-size: 16px; }.course-group-head p { margin: 3px 0 0; color: #7c7a76; font-size: 9px; }.course-group-head>small { color: var(--group-accent); font-size: 8px; font-weight: 900; }
.course-tile-grid { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 9px; padding: 12px; }
.course-tile { position: relative; display: grid; min-width: 0; min-height: 132px; grid-template-rows: auto auto 1fr auto auto; gap: 6px; overflow: hidden; padding: 13px; border: 1px solid #e2dcd1; border-radius: 14px 14px 14px 4px; color: #28343c; background: #fffdfa; text-align: left; cursor: pointer; transition: transform .18s ease, border-color .18s ease, box-shadow .18s ease; }
.course-tile::after { position: absolute; right: -15px; bottom: -22px; width: 55px; height: 55px; border: 9px solid color-mix(in srgb, var(--group-accent) 9%, transparent); border-radius: 50%; content: ''; }
.course-tile:hover { border-color: color-mix(in srgb, var(--group-accent) 50%, #ddd6ca); box-shadow: 0 8px 18px rgba(40,48,56,.09); transform: translateY(-2px); }
.course-tile-top,.course-tile-meta { position: relative; z-index: 1; display: flex; align-items: center; justify-content: space-between; gap: 7px; }
.course-tile-top i { padding: 4px 7px; border-radius: 999px; color: #777; background: #f0ece4; font-size: 7px; font-style: normal; font-weight: 900; }.course-tile-top em { color: #b2aaa0; font: 800 9px Georgia,serif; font-style: normal; }
.course-tile>strong { position: relative; z-index: 1; color: #26333b; font-size: 14px; }.course-tile>small { position: relative; z-index: 1; overflow: hidden; color: #77766f; font-size: 9px; line-height: 1.55; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; }
.course-tile-meta { color: #918b82; font-size: 7px; }.course-tile-meta i { font-style: normal; }.course-tile-meta b { color: var(--group-accent); }
.course-tile-progress { position: relative; z-index: 1; height: 4px; overflow: hidden; border-radius: 99px; background: #ebe6de; }.course-tile-progress i { display: block; height: 100%; border-radius: inherit; background: var(--group-accent); transition: width .45s ease; }
.course-tile.is-recommended { border-color: color-mix(in srgb, var(--group-accent) 58%, white); background: color-mix(in srgb, var(--group-accent) 5%, #fffdfa); }.course-tile.is-recommended .course-tile-top i { color: white; background: var(--group-accent); }
.course-tile.is-continue .course-tile-top i { color: #7a5617; background: #f8e8bd; }.course-tile.is-completed { border-color: #bdd5c7; background: #f4faf6; }.course-tile.is-completed .course-tile-top i { color: white; background: #5d8c74; }.course-tile.is-completed .course-tile-progress i { background: #5d8c74; }
.course-hub-note { position: relative; display: flex; align-items: center; gap: 12px; margin: 0 22px 22px; padding: 13px 16px; border: 1px dashed #cfc6b8; border-radius: 14px 14px 14px 4px; background: rgba(255,255,255,.58); }.course-hub-note>span { display: grid; width: 34px; height: 34px; flex: 0 0 auto; place-items: center; border-radius: 50%; color: #3846a8; background: #ebeafd; font-size: 19px; font-weight: 900; }.course-hub-note p { margin: 0; color: #77756f; font-size: 9px; }.course-hub-note strong { display: block; margin-bottom: 2px; color: #303c44; font-size: 10px; }
.thinking-section__heading { display: flex; align-items: end; justify-content: space-between; margin-bottom: 14px; }
.thinking-section__heading h2 { margin-top: 4px; font-size: 20px; }
.thinking-section__heading button { min-height: var(--touch-target); padding: 0 10px; border: 0; color: #f07855; background: transparent; font-weight: 700; cursor: pointer; }
.thinking-ability-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
.thinking-ability-card { position: relative; overflow: hidden; min-height: 140px; padding: 16px; border: 1px solid rgba(32,36,60,.07); border-radius: 21px 21px 21px 7px; background: rgba(255,255,255,.82); box-shadow: 0 8px 22px rgba(55,52,82,.07); }
.thinking-ability-card::after { position: absolute; width: 58px; height: 58px; right: -25px; top: -24px; border-radius: 50%; background: color-mix(in srgb, var(--ability-color) 15%, transparent); content: ''; }
.thinking-ability-card__glyph { display: grid; width: 38px; height: 38px; place-items: center; margin-bottom: 15px; border-radius: 13px; color: var(--ability-color); background: color-mix(in srgb, var(--ability-color) 11%, white); font-weight: 800; }
.thinking-ability-card strong, .thinking-ability-card span { display: block; }
.thinking-ability-card strong { font-family: var(--font-family-display); font-size: 16px; }
.thinking-ability-card span { margin: 3px 0 13px; color: #77798a; font-size: 10px; }
.thinking-ability-card > div:last-child { height: 5px; overflow: hidden; border-radius: 99px; background: #ebe7df; }
.thinking-ability-card > div:last-child i { display: block; height: 100%; border-radius: inherit; background: var(--ability-color); transition: width .5s ease; }

.thinking-review-card { display: flex; align-items: center; gap: 18px; margin-top: 18px; padding: 18px; border: 1px dashed rgba(56,70,168,.25); border-radius: 22px 22px 22px 7px; background: rgba(255,255,255,.55); }
.thinking-review-card__stamp { display: grid; width: 62px; height: 62px; flex: 0 0 auto; place-items: center; border: 2px solid #f07855; border-radius: 50% 50% 50% 17px; color: #f07855; font: 700 18px var(--font-family-display); transform: rotate(-6deg); }
.thinking-review-card h2 { margin: 4px 0; font-size: 17px; }
.thinking-review-card p { margin: 0; color: #77798a; font-size: 11px; }
.thinking-review-card > button { min-height: var(--touch-target); flex: 0 0 auto; margin-left: auto; padding: 0 14px; border: 0; border-radius: 13px 13px 13px 4px; color: white; background: #3846a8; font-size: 10px; font-weight: 800; cursor: pointer; }

@media (max-width: 640px) {
  .course-hub-head { grid-template-columns: 58px 1fr; gap: 12px; padding: 17px 14px; }.course-hub-count { width: 54px; height: 54px; }.course-hub-count strong { font-size: 23px; }.course-hub-head h2 { font-size: 16px; }.course-hub-head p { font-size: 8px; }.course-hub-summary { display: none; }.course-group-list { gap: 12px; padding: 12px; }.course-group-head { grid-template-columns: 40px 1fr auto; padding: 9px 10px; }.course-group-head p { display: none; }.course-tile-grid { grid-template-columns: 1fr 1fr; gap: 7px; padding: 8px; }.course-tile { min-height: 128px; padding: 11px; }.course-tile>strong { font-size: 12px; }.course-tile>small { font-size: 8px; }.course-hub-note { margin: 0 12px 14px; }
  .thinking-ability-grid { grid-template-columns: repeat(2, 1fr); }
  .thinking-ability-card { min-height: 125px; }
  .thinking-review-card { flex-wrap: wrap; }
  .thinking-review-card > div:nth-child(2) { flex: 1; }
  .thinking-review-card > button { width: 100%; }
}
@media (max-width: 380px) { .course-tile-grid { grid-template-columns: 1fr; }.course-tile { min-height: 116px; } }
</style>
