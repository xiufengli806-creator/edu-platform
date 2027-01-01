<template>
  <div class="thinking-page report-page" data-subject="math">
    <ThinkingBrandBar back @back="router.push('/student/math/thinking')" />

    <header class="report-hero thinking-reveal">
      <div class="report-hero__copy">
        <span class="thinking-eyebrow">一年级 · 上学期学习报告</span>
        <h1>{{ displayName }}的<br><em>思维成长册</em></h1>
        <p>记录方法与成长，不排名，也不和别人比较。</p>
      </div>
      <div class="report-seal" :class="{ 'is-complete': completedCount === thinkingLessons.length }">
        <strong>{{ completedCount }}</strong><span>/ {{ thinkingLessons.length }}</span><small>完成关卡</small>
      </div>
    </header>

    <nav class="report-audience" aria-label="报告阅读模式">
      <button type="button" :class="{ active: audience === 'child' }" @click="audience = 'child'">给孩子看</button>
      <button type="button" :class="{ active: audience === 'parent' }" @click="audience = 'parent'">给家长看</button>
    </nav>

    <main v-if="audience === 'child'" class="report-body thinking-reveal thinking-delay-1">
      <section class="report-summary-grid">
        <article><span>探索进度</span><strong>{{ completionRate }}%</strong><small>{{ completedCount }} 次探索留下了方法</small></article>
        <article><span>独立完成</span><strong>{{ independentCompleted }}</strong><small>没有借助提示，一次发现</small></article>
        <article><span>使用提示</span><strong>{{ totalHints }}</strong><small>会求助也是一种学习能力</small></article>
      </section>

      <section id="knowledge-cards" class="report-card knowledge-card-report">
        <div class="report-heading">
          <div><span class="thinking-eyebrow">8卡知识课</span><h2>我留下了哪些思考证据</h2></div>
          <small>{{ cardTopicsStarted }}/{{ cardCourseReports.length }} 个主题已开始</small>
        </div>
        <div v-if="cardTopicsStarted" class="card-course-list">
          <article v-for="item in cardCourseReports" :key="item.id" :class="{ muted: !item.started }" :style="{ '--course-color': item.color }">
            <header><div><span>{{ item.started ? item.status : '还未开始' }}</span><strong>{{ item.title }}</strong></div><b>{{ item.completedCards }}<small>/8卡</small></b></header>
            <div class="card-course-track"><i v-for="index in 8" :key="index" :class="{ done: index <= item.completedCards }"></i></div>
            <div class="evidence-chips"><span v-for="evidence in item.evidence" :key="evidence.label" :class="{ earned: evidence.earned }">{{ evidence.earned ? '✓' : '○' }} {{ evidence.label }}</span></div>
            <p>{{ item.childNote }}</p>
          </article>
        </div>
        <div v-else class="card-report-empty"><b>还没有8卡课程记录</b><p>从动手操作开始，系统会记录方法、讲题、纠错和表达证据。</p><button type="button" @click="router.push('/student/math/thinking/knowledge-course/compare')">去体验第一课</button></div>
      </section>

      <section class="report-card report-abilities">
        <div class="report-heading">
          <div><span class="thinking-eyebrow">思维能力</span><h2>每一种能力都在长大</h2></div>
          <small>根据已完成关卡记录</small>
        </div>
        <div class="ability-report-grid">
          <article v-for="ability in abilityReports" :key="ability.id" :style="{ '--report-color': ability.color }">
            <div><b>{{ ability.glyph }}</b><span>{{ ability.label }}</span></div>
            <strong>{{ ability.completed }}<small>/{{ ability.total }}</small></strong>
            <p>{{ ability.note }}</p>
            <div class="report-meter"><i :style="{ width: `${ability.percent}%` }"></i></div>
          </article>
        </div>
      </section>

      <section class="report-card report-path">
        <div class="report-heading"><div><span class="thinking-eyebrow">主题足迹</span><h2>六张方法卡</h2></div></div>
        <div class="theme-report-list">
          <article v-for="theme in themeReports" :key="theme.id">
            <div class="theme-report-list__number">{{ String(theme.order).padStart(2, '0') }}</div>
            <div><strong>{{ theme.title }}</strong><span>{{ theme.method }}</span></div>
            <div class="theme-report-list__dots"><i v-for="index in 3" :key="index" :class="{ done: index <= theme.completed }"></i></div>
            <b>{{ theme.completed }}/3</b>
          </article>
        </div>
      </section>

      <section class="report-note report-note--child">
        <span>写给 {{ displayName }}</span>
        <h2>{{ childHeadline }}</h2>
        <p>{{ childMessage }}</p>
        <button type="button" @click="router.push('/student/math/thinking/map')">回课程地图看看</button>
      </section>
    </main>

    <main v-else class="report-body report-parent thinking-reveal thinking-delay-1">
      <section class="parent-letter">
        <span class="thinking-eyebrow">家长反馈摘要</span>
        <h2>这阶段，孩子学到的不只是“算对”</h2>
        <p>{{ parentSummary }}</p>
        <div class="parent-letter__signature"><i></i><span>数学思维馆 · {{ reportDate }}</span></div>
      </section>

      <section class="parent-metrics">
        <article><span>完成主题</span><strong>{{ completedThemes }}<small>/6</small></strong></article>
        <article><span>作答尝试</span><strong>{{ totalAttempts }}</strong></article>
        <article><span>提示使用</span><strong>{{ totalHints }}</strong></article>
        <article><span>独立完成</span><strong>{{ independentCompleted }}</strong></article>
      </section>

      <section id="knowledge-cards-parent" class="report-card parent-card-diagnosis">
        <div class="report-heading"><div><span class="thinking-eyebrow">知识卡诊断</span><h2>从“完成课程”看到“会不会讲”</h2></div><small>基于真实交互自动生成</small></div>
        <div class="parent-card-overview">
          <article><span>已开始主题</span><strong>{{ cardTopicsStarted }}<small>/{{ cardCourseReports.length }}</small></strong></article>
          <article><span>收集证据</span><strong>{{ cardEvidenceTotal }}<small>/{{ cardCourseReports.length * 5 }}</small></strong></article>
          <article><span>能够复述</span><strong>{{ cardRetellPassed }}<small>/{{ cardCourseReports.length }}</small></strong></article>
        </div>
        <div v-if="cardTopicsStarted" class="parent-course-list">
          <article v-for="item in cardCourseReports.filter(course => course.started)" :key="item.id" :style="{ '--course-color': item.color }">
            <div class="parent-course-list__title"><i></i><div><strong>{{ item.title }}</strong><span>{{ item.status }} · 操作 {{ item.interactions }} 次</span></div><b>{{ item.evidenceCount }}/5 证据</b></div>
            <p>{{ item.parentNote }}</p>
            <small v-if="item.mistakes.length">观察到：{{ item.mistakes.join('；') }}</small>
            <small v-else>暂未记录典型错误；可继续用变式题确认方法是否稳定。</small>
          </article>
        </div>
        <div v-else class="card-report-empty"><b>暂无知识卡学习样本</b><p>孩子完成一次知识卡互动后，这里会出现主题级诊断。</p></div>
      </section>

      <section class="report-card parent-observation">
        <div class="report-heading"><div><span class="thinking-eyebrow">观察重点</span><h2>怎样理解这些数据</h2></div></div>
        <div class="observation-grid">
          <article>
            <b>看方法，不只看速度</b>
            <p>{{ methodObservation }}</p>
          </article>
          <article>
            <b>提示不是扣分项</b>
            <p>{{ hintObservation }}</p>
          </article>
          <article>
            <b>允许换一种表示</b>
            <p>如果口头说不清，可以请孩子用圆片、画图或手势重新表示关系。</p>
          </article>
        </div>
      </section>

      <section class="report-card home-practice">
        <div class="report-heading"><div><span class="thinking-eyebrow">家庭陪练建议</span><h2>一周做两三次，每次十分钟</h2></div></div>
        <ol>
          <li><b>问方法</b><span>把“答案是多少？”换成“你是怎么发现的？”</span></li>
          <li><b>用生活材料</b><span>整理餐具时分类，分水果时说整体与部分，收玩具后做简单记录。</span></li>
          <li><b>留一点等待时间</b><span>孩子卡住时先等 5 秒，再给一级提示，不直接说答案。</span></li>
        </ol>
      </section>

      <section class="parent-actions">
        <button type="button" @click="copyParentFeedback">{{ copied ? '已复制家长反馈' : '复制家长反馈' }}</button>
        <button type="button" @click="printReport">打印 / 保存报告</button>
      </section>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import ThinkingBrandBar from '@/components/math-thinking/ThinkingBrandBar.vue'
import { thinkingAbilities, thinkingLessons, thinkingThemes } from '@/config/mathThinking'
import { useMathThinkingCardCatalog } from '@/composables/useMathThinkingCardCatalog'
import { useMathThinkingProgress } from '@/composables/useMathThinkingProgress'
import { useAuthStore } from '@/store/auth'
import type { ThinkingAbility } from '@/types/mathThinking'

const router = useRouter()
const authStore = useAuthStore()
const { state, completedCount } = useMathThinkingProgress()
const { courses: thinkingCardCourses } = useMathThinkingCardCatalog()
const audience = ref<'child' | 'parent'>('child')
const copied = ref(false)

const displayName = computed(() => authStore.user?.real_name || authStore.user?.username || '同学')
const completionRate = computed(() => Math.round(completedCount.value / thinkingLessons.length * 100))
const totalAttempts = computed(() => thinkingLessons.reduce((sum, lesson) => sum + (state.value.attempts[lesson.id] ?? 0), 0))
const totalHints = computed(() => thinkingLessons.reduce((sum, lesson) => sum + (state.value.hintUses[lesson.id] ?? 0), 0))
const independentCompleted = computed(() => thinkingLessons.filter((lesson) => (
  state.value.completedLessonIds.includes(lesson.id)
  && (state.value.attempts[lesson.id] ?? 0) <= 1
  && (state.value.hintUses[lesson.id] ?? 0) === 0
)).length)
const completedThemes = computed(() => themeReports.value.filter((theme) => theme.completed === theme.total).length)
const reportDate = computed(() => new Intl.DateTimeFormat('zh-CN', { year: 'numeric', month: 'long', day: 'numeric' }).format(new Date()))
const evidenceLabels = ['会操作', '懂方法', '会讲题', '能纠错', '会表达']
const cardCourseReports = computed(() => thinkingCardCourses.value.map((course) => {
  const record = state.value.cardCourseRecords[course.id]
  const completedCards = record?.completedCardIds.length ?? 0
  const evidenceCount = record?.evidenceIds.length ?? 0
  const interactions = Object.values(record?.interactionCounts ?? {}).reduce((sum, count) => sum + count, 0)
  const mistakes = (record?.mistakeTags ?? []).map((tag) => {
    const [stage, choiceId] = tag.split(':')
    const source = stage === 'intro' ? course.intro : stage === 'diagnosis' ? course.diagnosis : course.retell
    const label = source.options.find((option) => option.id === choiceId)?.label ?? choiceId
    return stage === 'intro' ? `初始判断选择“${label}”` : stage === 'diagnosis' ? `诊断题选择“${label}”` : `复述时选择“${label}”`
  })
  const weakest = evidenceLabels.find((_, index) => !record?.evidenceIds.includes(['action', 'method', 'example', 'diagnosis', 'retell'][index]))
  return {
    id: course.id,
    title: course.title,
    color: course.colors.primary,
    started: Boolean(record),
    completedCards,
    evidenceCount,
    interactions,
    mistakes,
    retellPassed: Boolean(record?.retellPassed),
    evidence: evidenceLabels.map((label, index) => ({ label, earned: Boolean(record?.evidenceIds.includes(['action', 'method', 'example', 'diagnosis', 'retell'][index])) })),
    status: completedCards === 8 ? '完成完整闭环' : completedCards >= 5 ? '正在巩固' : '开始探索',
    childNote: record?.retellPassed ? '你已经能把关键理由讲清楚了。' : weakest ? `下一步收集“${weakest}”证据。` : '继续换一道题讲讲你的方法。',
    parentNote: record?.retellPassed
      ? '孩子能够选择包含关键理由的完整表达，可继续通过换数字、换情境检验迁移。'
      : `当前建议优先补强“${weakest ?? '会表达'}”：先让孩子摆一摆，再用“先……因为……所以……”复述。`,
  }
}))
const cardTopicsStarted = computed(() => cardCourseReports.value.filter((course) => course.started).length)
const cardEvidenceTotal = computed(() => cardCourseReports.value.reduce((sum, course) => sum + course.evidenceCount, 0))
const cardRetellPassed = computed(() => cardCourseReports.value.filter((course) => course.retellPassed).length)

const abilityReports = computed(() => (Object.keys(thinkingAbilities) as ThinkingAbility[]).map((id) => {
  const lessons = thinkingLessons.filter((lesson) => lesson.ability === id)
  const completed = lessons.filter((lesson) => state.value.completedLessonIds.includes(lesson.id)).length
  const ability = thinkingAbilities[id]
  return {
    id,
    ...ability,
    total: lessons.length,
    completed,
    percent: lessons.length ? Math.round(completed / lessons.length * 100) : 0,
    note: lessons.length ? ability.note : '本阶段尚未安排专项关卡',
  }
}))

const themeReports = computed(() => thinkingThemes.map((theme) => {
  const lessons = thinkingLessons.filter((lesson) => lesson.themeId === theme.id)
  const completedLessons = lessons.filter((lesson) => state.value.completedLessonIds.includes(lesson.id))
  return {
    ...theme,
    total: lessons.length,
    completed: completedLessons.length,
    method: completedLessons.length ? completedLessons[completedLessons.length - 1].method : '等待探索',
  }
}))

const childHeadline = computed(() => {
  if (completionRate.value === 100) return '你已经收集齐六张方法卡！'
  if (completionRate.value >= 50) return '你已经走过一半以上的思维小路。'
  return '每完成一次探索，都在多学一种思考方法。'
})
const childMessage = computed(() => totalHints.value
  ? `你有 ${totalHints.value} 次主动使用提示。会在需要时找到线索，再自己完成，也是一种很重要的能力。`
  : '你正在尝试独立观察和检查。下次也可以放心使用提示，它是帮助你继续思考的小线索。')

const methodObservation = computed(() => {
  if (!completedCount.value) return '孩子还没有完成关卡，可以从“一一对应”开始，先动手再表达。'
  if (independentCompleted.value >= Math.ceil(completedCount.value * .7)) return `已有 ${independentCompleted.value} 关在不使用提示的情况下完成，独立表示和检查正在形成。`
  return `已完成 ${completedCount.value} 关。建议继续让孩子复述“先做什么、为什么”，巩固可迁移的方法。`
})
const hintObservation = computed(() => totalHints.value
  ? `共使用 ${totalHints.value} 次分步提示。建议关注孩子在哪类图示前更常求助，再用实物重现一次。`
  : '当前没有提示使用记录。遇到卡点时可以鼓励孩子主动查看一级提示，不必追求完全不求助。')
const parentSummary = computed(() => {
  const completion = `孩子已完成 ${completedCount.value}/${thinkingLessons.length} 个关卡、${completedThemes.value}/6 个主题。`
  const independence = independentCompleted.value
    ? `其中 ${independentCompleted.value} 关一次作答且未使用提示。`
    : '当前仍在积累独立完成记录。'
  const cards = cardTopicsStarted.value ? `知识卡已体验 ${cardTopicsStarted.value} 个主题，收集 ${cardEvidenceTotal.value} 项方法证据。` : ''
  return `${completion}${independence}${cards}课程重点是观察、表示、解释和检查，不以速度、排名或超前计算作为评价标准。`
})

onMounted(async () => {
  if (String(router.currentRoute.value.query.section) !== 'cards') return
  await nextTick()
  document.querySelector('#knowledge-cards')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
})

async function copyParentFeedback() {
  const text = `${displayName.value}的数学思维学习反馈\n${parentSummary.value}\n家庭建议：多问“你是怎么发现的？”，每周用生活材料陪练 2—3 次，每次约 10 分钟。`
  try {
    await navigator.clipboard.writeText(text)
    copied.value = true
    window.setTimeout(() => { copied.value = false }, 1800)
  } catch {
    copied.value = false
  }
}

function printReport() {
  window.print()
}
</script>

<style scoped>
.report-page { padding-bottom: 70px; }
.report-hero { position: relative; display: flex; min-height: 250px; align-items: center; justify-content: space-between; gap: 30px; overflow: hidden; margin-top: 18px; padding: 35px clamp(24px, 6vw, 52px); border-radius: 34px 34px 34px 10px; color: white; background: #3543a5; box-shadow: 0 16px 0 rgba(56,70,168,.12); }
.report-hero::before { position: absolute; inset: 0; opacity: .12; background-image: linear-gradient(white 1px, transparent 1px), linear-gradient(90deg, white 1px, transparent 1px); background-size: 31px 31px; content: ''; }.report-hero::after { position: absolute; width: 260px; height: 260px; right: -90px; top: -105px; border: 1px solid rgba(255,255,255,.24); border-radius: 50%; content: ''; }
.report-hero__copy, .report-seal { position: relative; z-index: 1; }.report-hero .thinking-eyebrow { color: #ffca66; }.report-hero h1 { margin: 10px 0 8px; color: white; font-size: clamp(35px, 7vw, 56px); line-height: 1.12; }.report-hero h1 em { color: #ffca66; font-style: normal; }.report-hero p { margin: 0; color: rgba(255,255,255,.72); font-size: 12px; }
.report-seal { display: grid; width: 132px; height: 132px; flex: 0 0 auto; grid-template-columns: auto auto; place-content: center; place-items: baseline center; border: 2px dashed rgba(255,255,255,.52); border-radius: 50% 50% 50% 33px; color: #ffca66; background: rgba(255,255,255,.08); transform: rotate(5deg); }.report-seal.is-complete { color: #3543a5; background: #ffca66; box-shadow: 0 8px 0 rgba(31,39,102,.22); }.report-seal strong { font: 800 42px/1 var(--font-family-display); }.report-seal span { font-size: 14px; font-weight: 800; }.report-seal small { grid-column: 1 / -1; margin-top: 6px; font-size: 9px; font-weight: 800; letter-spacing: .08em; }
.report-audience { display: grid; width: min(360px, 92%); grid-template-columns: 1fr 1fr; gap: 5px; margin: 32px auto 22px; padding: 5px; border-radius: 17px; background: #e8e1d5; }.report-audience button { min-height: var(--touch-target); border: 0; border-radius: 13px; color: #77798a; background: transparent; font-weight: 800; cursor: pointer; }.report-audience button.active { color: white; background: #3846a8; box-shadow: 0 4px 0 rgba(31,39,102,.14); }
.report-body { display: grid; gap: 18px; }.report-summary-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }.report-summary-grid article { min-height: 132px; padding: 19px; border: 1px solid rgba(32,36,60,.07); border-radius: 23px 23px 23px 7px; background: rgba(255,255,255,.8); box-shadow: 0 8px 24px rgba(55,52,82,.06); }.report-summary-grid span, .report-summary-grid small { display: block; }.report-summary-grid span { color: #77798a; font-size: 9px; font-weight: 800; letter-spacing: .08em; }.report-summary-grid strong { display: block; margin: 7px 0; color: #f07855; font: 800 32px var(--font-family-display); }.report-summary-grid article:nth-child(2) strong { color: #4e876d; }.report-summary-grid article:nth-child(3) strong { color: #3846a8; }.report-summary-grid small { color: #77798a; font-size: 9px; line-height: 1.6; }
.report-card { padding: 25px; border: 1px solid rgba(32,36,60,.07); border-radius: 28px 28px 28px 9px; background: rgba(255,255,255,.82); box-shadow: 0 9px 26px rgba(55,52,82,.06); }.report-heading { display: flex; align-items: end; justify-content: space-between; gap: 15px; margin-bottom: 19px; }.report-heading h2 { margin: 4px 0 0; font-size: 24px; }.report-heading > small { color: #77798a; font-size: 9px; }
.ability-report-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }.ability-report-grid article { position: relative; min-height: 172px; overflow: hidden; padding: 15px; border-radius: 19px 19px 19px 6px; background: color-mix(in srgb, var(--report-color) 8%, #fff); }.ability-report-grid article::after { position: absolute; width: 68px; height: 68px; right: -28px; top: -30px; border-radius: 50%; background: color-mix(in srgb, var(--report-color) 17%, transparent); content: ''; }.ability-report-grid article > div:first-child { display: flex; align-items: center; gap: 7px; }.ability-report-grid article b { display: grid; width: 32px; height: 32px; place-items: center; border-radius: 10px; color: var(--report-color); background: white; }.ability-report-grid article span { font-weight: 800; }.ability-report-grid article > strong { display: block; margin-top: 14px; color: var(--report-color); font: 800 27px var(--font-family-display); }.ability-report-grid article > strong small { margin-left: 2px; color: #77798a; font-size: 10px; }.ability-report-grid article p { min-height: 30px; margin: 4px 0 12px; color: #77798a; font-size: 9px; line-height: 1.5; }.report-meter { height: 6px; overflow: hidden; border-radius: 99px; background: rgba(32,36,60,.08); }.report-meter i { display: block; height: 100%; border-radius: inherit; background: var(--report-color); }
.theme-report-list { display: grid; grid-template-columns: 1fr 1fr; gap: 9px; }.theme-report-list article { display: grid; min-height: 74px; grid-template-columns: 42px 1fr auto 28px; align-items: center; gap: 10px; padding: 10px 12px; border-radius: 17px 17px 17px 5px; background: #f6f1e8; }.theme-report-list__number { display: grid; width: 38px; height: 38px; place-items: center; border-radius: 13px 13px 13px 4px; color: white; background: #3846a8; font-weight: 800; }.theme-report-list strong, .theme-report-list span { display: block; }.theme-report-list strong { font-size: 12px; }.theme-report-list span { margin-top: 2px; color: #77798a; font-size: 8px; }.theme-report-list__dots { display: flex; gap: 3px; }.theme-report-list__dots i { width: 7px; height: 7px; border-radius: 50%; background: #d4cec3; }.theme-report-list__dots i.done { background: #7fb99b; }.theme-report-list article > b { color: #4e876d; font-size: 9px; }
.report-note { position: relative; overflow: hidden; padding: 28px; border-radius: 28px 28px 28px 9px; }.report-note--child { color: #20243c; background: #ffcf73; box-shadow: 0 10px 0 rgba(217,146,39,.13); }.report-note::after { position: absolute; width: 130px; height: 130px; right: -43px; top: -45px; border: 1px solid rgba(32,36,60,.13); border-radius: 50%; content: ''; }.report-note > span { font-size: 9px; font-weight: 800; letter-spacing: .08em; }.report-note h2 { margin: 7px 0; font-size: 26px; }.report-note p { max-width: 600px; margin: 0 0 17px; font-size: 11px; line-height: 1.8; }.report-note button { min-height: var(--touch-target); padding: 0 16px; border: 0; border-radius: 13px 13px 13px 4px; color: white; background: #3846a8; font-weight: 800; cursor: pointer; }
.parent-letter { position: relative; overflow: hidden; padding: clamp(25px, 6vw, 43px); border: 1px solid rgba(32,36,60,.08); border-radius: 8px; background: #fffdf8; box-shadow: 0 12px 32px rgba(55,52,82,.07); }.parent-letter::before { position: absolute; inset: 0; opacity: .33; background-image: linear-gradient(transparent 31px, rgba(56,70,168,.1) 32px); background-size: 100% 32px; content: ''; }.parent-letter > * { position: relative; }.parent-letter h2 { margin: 8px 0 16px; font-size: clamp(26px, 5vw, 38px); }.parent-letter > p { max-width: 680px; margin: 0; color: #55596d; font-size: 13px; line-height: 2; }.parent-letter__signature { display: flex; align-items: center; gap: 8px; margin-top: 24px; color: #77798a; font-size: 9px; }.parent-letter__signature i { width: 34px; height: 1px; background: #f07855; }
.parent-metrics { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }.parent-metrics article { padding: 17px; border-left: 4px solid #f07855; border-radius: 5px 17px 17px 5px; background: white; }.parent-metrics article:nth-child(2) { border-color: #3846a8; }.parent-metrics article:nth-child(3) { border-color: #ffb957; }.parent-metrics article:nth-child(4) { border-color: #67a887; }.parent-metrics span { display: block; color: #77798a; font-size: 9px; }.parent-metrics strong { display: block; margin-top: 4px; font: 800 26px var(--font-family-display); }.parent-metrics small { margin-left: 2px; font-size: 10px; }
.observation-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 11px; }.observation-grid article { padding: 17px; border-radius: 17px 17px 17px 5px; background: #f5f1e9; }.observation-grid b { color: #3846a8; font-size: 12px; }.observation-grid p { margin: 7px 0 0; color: #666a7b; font-size: 10px; line-height: 1.75; }
.home-practice ol { display: grid; gap: 10px; margin: 0; padding: 0; list-style: none; counter-reset: practice; }.home-practice li { display: grid; grid-template-columns: 36px 105px 1fr; align-items: center; gap: 10px; padding: 12px; border-radius: 15px; background: #f5f1e9; counter-increment: practice; }.home-practice li::before { display: grid; width: 32px; height: 32px; place-items: center; border-radius: 11px 11px 11px 4px; color: white; background: #f07855; content: counter(practice); font-weight: 800; }.home-practice b { font-size: 11px; }.home-practice span { color: #666a7b; font-size: 10px; line-height: 1.6; }
.parent-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }.parent-actions button { min-height: 50px; border: 0; border-radius: 16px 16px 16px 5px; color: #3846a8; background: #e7e9fb; font-weight: 800; cursor: pointer; }.parent-actions button:last-child { color: white; background: #3846a8; }
.knowledge-card-report { scroll-margin-top: 18px; background: #fffaf0; }.card-course-list { display: grid; grid-template-columns: repeat(3, 1fr); gap: 11px; }.card-course-list > article { position: relative; overflow: hidden; padding: 16px; border: 1px solid color-mix(in srgb, var(--course-color) 18%, #ded8ce); border-radius: 20px 20px 20px 6px; background: white; }.card-course-list > article::after { position: absolute; width: 78px; height: 78px; right: -38px; top: -40px; border-radius: 50%; background: color-mix(in srgb, var(--course-color) 10%, transparent); content: ''; }.card-course-list > article.muted { filter: grayscale(.7); opacity: .55; }.card-course-list header { position: relative; z-index: 1; display: flex; align-items: start; justify-content: space-between; gap: 8px; }.card-course-list header span,.card-course-list header strong { display: block; }.card-course-list header span { margin-bottom: 3px; color: var(--course-color); font-size: 8px; font-weight: 900; }.card-course-list header strong { font-size: 13px; }.card-course-list header > b { color: var(--course-color); font: 900 25px var(--font-family-display); }.card-course-list header small { margin-left: 2px; color: #77798a; font-size: 8px; }.card-course-track { display: grid; grid-template-columns: repeat(8, 1fr); gap: 3px; margin: 14px 0; }.card-course-track i { height: 6px; border-radius: 99px; background: #e6e0d6; }.card-course-track i.done { background: var(--course-color); }.evidence-chips { display: flex; flex-wrap: wrap; gap: 4px; }.evidence-chips span { padding: 4px 6px; border-radius: 99px; color: #898a95; background: #f2eee7; font-size: 7px; font-weight: 800; }.evidence-chips span.earned { color: white; background: var(--course-color); }.card-course-list article > p { min-height: 32px; margin: 11px 0 0; color: #666a7b; font-size: 9px; line-height: 1.6; }.card-report-empty { padding: 28px; border: 1px dashed #cbc3b6; border-radius: 18px; background: #f7f1e7; text-align: center; }.card-report-empty b { font-size: 14px; }.card-report-empty p { margin: 5px 0 14px; color: #77798a; font-size: 10px; }.card-report-empty button { min-height: 38px; padding: 0 14px; border: 0; border-radius: 12px 12px 12px 4px; color: white; background: #3846a8; font-size: 9px; font-weight: 900; cursor: pointer; }
.parent-card-diagnosis { scroll-margin-top: 18px; }.parent-card-overview { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 13px; }.parent-card-overview article { padding: 14px; border-radius: 16px 16px 16px 5px; background: #f5f1e9; }.parent-card-overview span,.parent-card-overview strong { display: block; }.parent-card-overview span { color: #77798a; font-size: 8px; }.parent-card-overview strong { margin-top: 4px; color: #3846a8; font: 900 24px var(--font-family-display); }.parent-card-overview small { margin-left: 2px; color: #77798a; font-size: 8px; }.parent-course-list { display: grid; gap: 9px; }.parent-course-list > article { padding: 15px; border-left: 4px solid var(--course-color); border-radius: 5px 16px 16px 5px; background: #fbf8f2; }.parent-course-list__title { display: grid; grid-template-columns: 9px 1fr auto; align-items: center; gap: 9px; }.parent-course-list__title > i { width: 9px; height: 9px; border-radius: 50%; background: var(--course-color); }.parent-course-list__title strong,.parent-course-list__title span { display: block; }.parent-course-list__title strong { font-size: 12px; }.parent-course-list__title span { margin-top: 2px; color: #77798a; font-size: 8px; }.parent-course-list__title > b { color: var(--course-color); font-size: 9px; }.parent-course-list > article > p { margin: 10px 0 5px; color: #55596d; font-size: 10px; line-height: 1.7; }.parent-course-list > article > small { color: #8b675d; font-size: 8px; }
@media (max-width: 680px) {
  .report-hero { min-height: 225px; padding: 27px 20px; }.report-seal { width: 100px; height: 100px; }.report-seal strong { font-size: 31px; }
  .report-summary-grid { grid-template-columns: 1fr; }.report-summary-grid article { min-height: 100px; }
  .ability-report-grid { grid-template-columns: 1fr 1fr; }.theme-report-list { grid-template-columns: 1fr; }.theme-report-list article { grid-template-columns: 40px 1fr auto 28px; }
  .parent-metrics { grid-template-columns: 1fr 1fr; }.observation-grid { grid-template-columns: 1fr; }.home-practice li { grid-template-columns: 34px 1fr; }.home-practice li span { grid-column: 2; }.parent-actions { grid-template-columns: 1fr; }.card-course-list { grid-template-columns: 1fr; }.parent-card-overview { grid-template-columns: 1fr 1fr 1fr; }.parent-card-overview article { padding: 10px; }.parent-card-overview strong { font-size: 20px; }
}
@media (max-width: 420px) { .report-hero h1 { font-size: 31px; }.report-hero p { max-width: 190px; }.report-seal { width: 88px; height: 88px; }.report-card { padding: 19px 15px; }.ability-report-grid article { padding: 12px; }.theme-report-list__dots { display: none; } }
@media print { .report-page { max-width: none; padding: 0; }.thinking-brand-bar, .report-audience, .parent-actions { display: none; }.report-hero { min-height: 190px; box-shadow: none; }.report-body { gap: 12px; }.report-card, .parent-letter { break-inside: avoid; box-shadow: none; } }
</style>
