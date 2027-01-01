<template>
  <div class="calc-daily">
    <!-- 配置阶段 -->
    <div v-if="phase === 'setup'" class="setup-phase">
      <!-- 统计卡片 -->
      <div class="stats-section">
        <div class="stats-header">
          <h2>口算天天练</h2>
          <div v-if="stats.streak_days > 0" class="streak-badge">连续 {{ stats.streak_days }} 天</div>
        </div>
        <div v-if="stats.assessment" class="assessment-bar">{{ stats.assessment }}</div>
        <div class="stats-grid">
          <div class="mini-stat">
            <div class="mini-val">{{ stats.overall_accuracy }}%</div>
            <div class="mini-label">总正确率</div>
          </div>
          <div class="mini-stat">
            <div class="mini-val">{{ stats.overall_avg_time }}s</div>
            <div class="mini-label">平均用时/题</div>
          </div>
          <div class="mini-stat">
            <div class="mini-val">{{ stats.total_sessions }}</div>
            <div class="mini-label">练习次数</div>
          </div>
          <div class="mini-stat">
            <div class="mini-val">{{ stats.streak_days }}天</div>
            <div class="mini-label">连续打卡</div>
          </div>
        </div>
        <!-- 近7天趋势 -->
        <div v-if="stats.recent_7days.length > 0" class="trend-row">
          <span class="trend-label">近7天正确率</span>
          <div class="trend-bars">
            <div v-for="d in stats.recent_7days" :key="d.date" class="trend-item">
              <div class="trend-bar-wrap">
                <div class="trend-bar" :style="{ height: d.accuracy + '%', background: d.accuracy >= 90 ? '#4caf50' : d.accuracy >= 70 ? '#ff9800' : '#f44336' }"></div>
              </div>
              <span class="trend-day">{{ d.date.slice(5) }}</span>
            </div>
          </div>
        </div>
      </div>

      <div class="setup-form">
        <div class="form-item">
          <label>选择年级</label>
          <div class="grade-select">
            <button
              v-for="g in 6" :key="g"
              :class="['grade-btn', { active: grade === g }]"
              @click="onGradeChange(g)"
            >
              {{ g }}年级
            </button>
          </div>
        </div>

        <div class="form-item">
          <label>选择知识点</label>
          <div class="kp-select">
            <button
              v-for="kp in knowledgePoints" :key="kp.id"
              :class="['kp-btn', { active: selectedKpId === kp.id }]"
              @click="selectedKpId = selectedKpId === kp.id ? '' : kp.id"
            >
              {{ kp.name }}
            </button>
          </div>
          <p v-if="selectedKpId" class="kp-desc">{{ currentKpDesc }}</p>
        </div>

        <div class="form-item">
          <label>题目数量</label>
          <div class="count-select">
            <button
              v-for="c in [10, 20, 30, 50]" :key="c"
              :class="['count-btn', { active: count === c }]"
              @click="count = c"
            >
              {{ c }}题
            </button>
          </div>
        </div>

        <el-button type="primary" size="large" class="start-btn" @click="startPractice" :loading="generating">
          开始练习
        </el-button>
      </div>
    </div>

    <!-- 答题阶段 -->
    <div v-else-if="phase === 'quiz'" class="quiz-phase">
      <!-- 进度条 -->
      <div class="progress-bar">
        <div class="progress-fill" :style="{ width: `${(currentIndex / questions.length) * 100}%` }"></div>
        <div class="progress-glow" :style="{ left: `${(currentIndex / questions.length) * 100}%` }"></div>
      </div>

      <!-- 题目计数 -->
      <div class="quiz-header">
        <span class="question-index">{{ currentIndex + 1 }} / {{ questions.length }}</span>
        <span class="timer" :class="{ warning: perQuestionTimeLeft <= 5 }">
          ⏱️ {{ perQuestionTimeLeft }}s
        </span>
      </div>

      <!-- 题目展示 -->
      <div class="question-area" :class="{ 'slide-up': slideUp }">
        <div class="expression">{{ currentQuestion.expression }}</div>
        <div v-if="isFractionQuestion" class="answer-hint">分数题：可以填分数（如 2/3），也可以填与它完全相等的小数（如 0.75）</div>
      </div>

      <!-- 答案输入显示 -->
      <div class="answer-display">
        <span ref="answerAnchor" class="answer-text" :class="{ shake: showShake }">{{ inputAnswer || '_' }}</span>
      </div>

      <!-- 反馈（始终占据空间防止键盘抖动） -->
      <div :class="['feedback', feedback]" v-show="feedback">
        <span v-if="feedback === 'correct'">正确！</span>
        <span v-else>不对哦，答案是 {{ answerText }}</span>
      </div>
      <div class="feedback-spacer" v-show="!feedback"></div>

      <!-- 数字键盘（4排布局，右边功能键） -->
      <div class="keyboard">
        <div class="keyboard-row">
          <button class="key" @click="pressKey('1')">1</button>
          <button class="key" @click="pressKey('2')">2</button>
          <button class="key" @click="pressKey('3')">3</button>
          <button class="key key-del" @click="pressDelete">⌫</button>
        </div>
        <div class="keyboard-row">
          <button class="key" @click="pressKey('4')">4</button>
          <button class="key" @click="pressKey('5')">5</button>
          <button class="key" @click="pressKey('6')">6</button>
          <button class="key key-negative" @click="toggleNegative">±</button>
        </div>
        <div class="keyboard-row">
          <button class="key" @click="pressKey('7')">7</button>
          <button class="key" @click="pressKey('8')">8</button>
          <button class="key" @click="pressKey('9')">9</button>
          <button class="key key-confirm" @click="submitAnswer()" :disabled="!inputAnswer" rowspan="2">确认</button>
        </div>
        <div class="keyboard-row">
          <button class="key" @click="pressKey('0')">0</button>
          <button class="key" @click="pressKey('.')">.</button>
          <button class="key key-frac" :class="{ 'key-frac--idle': !isFractionQuestion }" @click="pressKey('/')">/</button>
        </div>
      </div>
    </div>

    <!-- 结果阶段 -->
    <div v-else-if="phase === 'result'" class="result-phase">
      <div class="result-header">
        <div class="result-emoji">{{ accuracy >= 90 ? '出色' : accuracy >= 70 ? '不错' : '加油' }}</div>
        <h2>{{ accuracy >= 90 ? '太棒了！' : accuracy >= 70 ? '不错哦！' : '继续加油！' }}</h2>
      </div>

      <div class="result-stats">
        <div class="stat-item">
          <div class="stat-value">{{ correctCount }}/{{ questions.length }}</div>
          <div class="stat-label">答对/总题数</div>
        </div>
        <div class="stat-item">
          <div class="stat-value">{{ accuracy }}%</div>
          <div class="stat-label">正确率</div>
        </div>
        <div class="stat-item">
          <div class="stat-value">{{ formatTime(totalTime) }}</div>
          <div class="stat-label">总用时</div>
        </div>
        <div class="stat-item">
          <div class="stat-value">{{ avgTime }}s</div>
          <div class="stat-label">平均每题</div>
        </div>
      </div>

      <!-- 错题列表 -->
      <div v-if="wrongQuestions.length > 0" class="wrong-section">
        <h3>错题回顾</h3>
        <div class="wrong-list">
          <div v-for="(q, i) in wrongQuestions" :key="i" class="wrong-item">
            <span class="wrong-expr">{{ q.expression }}</span>
            <span class="wrong-answer">你的答案: {{ q.student_answer }}</span>
            <span class="correct-answer">正确答案: {{ q.correct_answer }}</span>
          </div>
        </div>
      </div>

      <div class="result-actions">
        <el-button type="primary" size="large" @click="restart">再来一轮</el-button>
        <el-button size="large" @click="router.push('/student/math')">返回首页</el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter, onBeforeRouteLeave } from 'vue-router'
import request from '@/utils/request'
import { playClickSound } from '@/utils/soundEffects'
import { useAnswerFeedback } from '@/composables/useAnswerFeedback'
import { confirmAction } from '@/composables/useConfirmAction'
import { saveFlowDraft, loadFlowDraft, clearFlowDraft, formatDraftAge } from '@/composables/useFlowDraft'

const router = useRouter()

// 统计
interface DayStat {
  date: string
  accuracy: number
  avg_time: number
  question_count: number
}
interface CalcStats {
  total_sessions: number
  streak_days: number
  recent_7days: DayStat[]
  overall_accuracy: number
  overall_avg_time: number
  assessment: string
}
const stats = ref<CalcStats>({
  total_sessions: 0, streak_days: 0, recent_7days: [],
  overall_accuracy: 0, overall_avg_time: 0, assessment: '',
})

async function loadStats() {
  try {
    const res = await request.get('/api/v1/math/calc/stats')
    stats.value = res.data
  } catch (e) {
    console.warn('加载统计失败', e)
  }
}
loadStats()

// 配置
const phase = ref<'setup' | 'quiz' | 'result'>('setup')
const grade = ref(1)
const count = ref(20)
const generating = ref(false)

// 知识点
interface KnowledgePoint {
  id: string
  name: string
  desc: string
}
const knowledgePoints = ref<KnowledgePoint[]>([])
const selectedKpId = ref('')

const currentKpDesc = computed(() => {
  const kp = knowledgePoints.value.find(k => k.id === selectedKpId.value)
  return kp ? kp.desc : ''
})

let kpRequestId = 0
async function loadKnowledgePoints(g: number) {
  const req = ++kpRequestId
  try {
    const res = await request.get('/api/v1/math/knowledge-points', { params: { grade: g } })
    // 过期响应直接丢弃，避免与草稿恢复时的年级加载互相覆盖
    if (req !== kpRequestId) return
    knowledgePoints.value = res.data.items || []
    selectedKpId.value = ''
  } catch (e) {
    console.error('加载知识点失败', e)
    knowledgePoints.value = []
  }
}

function onGradeChange(g: number) {
  grade.value = g
  loadKnowledgePoints(g)
}

// 初始加载
loadKnowledgePoints(1)

// 答题状态
interface CalcQuestion {
  expression: string
  answer: number | string
  answer_display?: string
}
const questions = ref<CalcQuestion[]>([])
const currentIndex = ref(0)
const inputAnswer = ref('')
const isNegative = ref(false)
const feedback = ref<'correct' | 'wrong' | null>(null)
const showShake = ref(false)
const fb = useAnswerFeedback()
// 反馈锚点：锚在答案显示区，特效只在题目侧出现，不跑到下半屏的键盘上
const answerAnchor = ref<HTMLElement>()
const perQuestionTimeLeft = ref(20)
const slideUp = ref(false)
let questionTimer: ReturnType<typeof setInterval> | null = null
let questionStartTime = 0

// 结果
interface QuestionResult {
  expression: string
  student_answer: string
  is_correct: boolean
  correct_answer: string | number
  time_seconds: number
}
const results = ref<QuestionResult[]>([])
const totalTime = ref(0)
let sessionStartTime = 0

// F14：未完成离开的本地草稿（进度 + 已答内容 + 累计用时）；完整结束或重新开始后清除
const CALC_DRAFT = 'math-calc'

interface CalcFlowDraft {
  grade: number
  count: number
  kpId: string
  questions: CalcQuestion[]
  currentIndex: number
  results: QuestionResult[]
  elapsedSeconds: number
}

function saveCalcDraft() {
  if (phase.value !== 'quiz' || questions.value.length === 0) return
  saveFlowDraft<CalcFlowDraft>(CALC_DRAFT, {
    grade: grade.value,
    count: count.value,
    kpId: selectedKpId.value,
    questions: questions.value,
    currentIndex: currentIndex.value,
    results: results.value,
    elapsedSeconds: sessionStartTime ? (Date.now() - sessionStartTime) / 1000 : 0,
  })
}

// 有未完成草稿时问「继续 / 重新开始」，避免中途退出后进度直接丢失
async function maybeResumeDraft() {
  const draft = loadFlowDraft<CalcFlowDraft>(CALC_DRAFT)
  if (!draft) return
  const d = draft.data
  if (!d?.questions?.length || (d.results?.length || 0) >= d.questions.length) {
    clearFlowDraft(CALC_DRAFT)
    return
  }
  try {
    await confirmAction({
      title: '继续上次练习',
      message: `上次的口算还没做完（${formatDraftAge(draft.savedAt)}停在第 ${d.currentIndex + 1}/${d.questions.length} 题，已答 ${d.results.length} 题），继续吗？选「重新开始」将放弃上次进度。`,
      confirmButtonText: '继续',
      cancelButtonText: '重新开始',
    })
  } catch {
    clearFlowDraft(CALC_DRAFT)
    return
  }
  grade.value = d.grade
  count.value = d.count
  await loadKnowledgePoints(d.grade)
  selectedKpId.value = d.kpId
  questions.value = d.questions
  currentIndex.value = d.currentIndex
  results.value = d.results
  phase.value = 'quiz'
  // 累计用时无缝续上，总用时统计不因中途离开而少算
  sessionStartTime = Date.now() - (d.elapsedSeconds || 0) * 1000
  startQuestionTimer()
}

const currentQuestion = computed<CalcQuestion>(
  () => questions.value[currentIndex.value] || { expression: '', answer: 0 },
)
// 展示与判分用同一个文本，避免「答案：0.75」和「3/4」两套口径
const answerText = computed(() => {
  const q = currentQuestion.value
  return q.answer_display ?? String(q.answer ?? '')
})
const isFractionQuestion = computed(() => (currentQuestion.value.expression || '').includes('/'))
const correctCount = computed(() => results.value.filter(r => r.is_correct).length)
const accuracy = computed(() => {
  if (results.value.length === 0) return 0
  return Math.round((correctCount.value / results.value.length) * 100)
})
const avgTime = computed(() => {
  if (results.value.length === 0) return 0
  return Math.round(totalTime.value / results.value.length * 10) / 10
})
const wrongQuestions = computed(() => results.value.filter(r => !r.is_correct))

function formatTime(seconds: number): string {
  const m = Math.floor(seconds / 60)
  const s = Math.round(seconds % 60)
  return m > 0 ? `${m}分${s}秒` : `${s}秒`
}

// 开始练习
async function startPractice() {
  generating.value = true
  playClickSound()
  try {
    const res = await request.post('/api/v1/math/calc/generate', {
      grade: grade.value,
      count: count.value,
      knowledge_point_id: selectedKpId.value || undefined,
    })
    questions.value = res.data.questions
    currentIndex.value = 0
    inputAnswer.value = ''
    isNegative.value = false
    feedback.value = null
    results.value = []
    phase.value = 'quiz'
    sessionStartTime = Date.now()
    startQuestionTimer()
    saveCalcDraft() // 开始即落一份草稿，中途被杀也能续答
  } catch (e) {
    console.error('生成题目失败', e)
  } finally {
    generating.value = false
  }
}

// 每题计时器
function startQuestionTimer() {
  clearQuestionTimer()
  perQuestionTimeLeft.value = 20
  questionStartTime = Date.now()
  questionTimer = setInterval(() => {
    perQuestionTimeLeft.value--
    if (perQuestionTimeLeft.value <= 0) {
      // 超时自动提交
      submitAnswer(true)
    }
  }, 1000)
}

function clearQuestionTimer() {
  if (questionTimer) {
    clearInterval(questionTimer)
    questionTimer = null
  }
}

// 精确有理数比较：与后端 _parse_number / is_answer_equal 保持同一口径
// 用整数交叉相乘，避免 0.1 之类的二进制浮点误差把题判错
function decimalToFraction(token: string): [number, number] | null {
  const m = /^([-+]?)(\d+)(?:\.(\d+))?$/.exec(token)
  if (!m) return null
  const sign = m[1] === '-' ? -1 : 1
  const intPart = m[2]
  const fracPart = m[3] || ''
  const digits = intPart + fracPart
  if (!digits) return null
  const num = sign * Number(digits)
  const den = Math.pow(10, fracPart.length)
  if (!Number.isSafeInteger(num) || !Number.isSafeInteger(den)) return null
  return [num, den]
}

function asFraction(raw: unknown): [number, number] | null {
  let text = String(raw ?? '')
    .replace(/[０-９]/g, ch => String.fromCharCode(ch.charCodeAt(0) - 0xfee0))
    .replace(/[．。]/g, '.')
    .replace(/[／∕]/g, '/')
    .replace(/[％]/g, '%')
    .replace(/[－–—]/g, '-')
    .trim()
  if (!text) return null
  if (text.endsWith('%')) {
    const head = asFraction(text.slice(0, -1))
    return head ? [head[0], head[1] * 100] : null
  }
  const slash = text.indexOf('/')
  if (slash >= 0) {
    const left = decimalToFraction(text.slice(0, slash))
    const right = decimalToFraction(text.slice(slash + 1))
    if (!left || !right || right[0] === 0) return null
    return [left[0] * right[1], left[1] * right[0]]
  }
  return decimalToFraction(text)
}

function sameValue(a: unknown, b: unknown): boolean {
  const fa = asFraction(a)
  const fb = asFraction(b)
  if (!fa || !fb) return false
  if (fa[1] < 0) { fa[0] = -fa[0]; fa[1] = -fa[1] }
  if (fb[1] < 0) { fb[0] = -fb[0]; fb[1] = -fb[1] }
  return fa[0] * fb[1] === fb[0] * fa[1]
}

// 键盘输入
function pressKey(key: string) {
  playClickSound()
  if (feedback.value) return
  if (inputAnswer.value.length >= 8) return
  // 分数线：每题最多一条，且不能在开头或小数点之后
  if (key === '/') {
    if (inputAnswer.value.includes('/')) return
    if (!inputAnswer.value || inputAnswer.value.endsWith('.') || inputAnswer.value.endsWith('-')) return
  }
  // 小数点：同一段数字里只能出现一次
  if (key === '.') {
    const tail = inputAnswer.value.split('/').pop() || ''
    if (tail.includes('.')) return
    if (!tail) return
  }
  inputAnswer.value += key
}

function pressDelete() {
  playClickSound()
  if (feedback.value) return
  if (inputAnswer.value.length > 0) {
    inputAnswer.value = inputAnswer.value.slice(0, -1)
    if (inputAnswer.value === '') isNegative.value = false
  }
}

function toggleNegative() {
  playClickSound()
  if (feedback.value) return
  isNegative.value = !isNegative.value
}

// 提交答案
async function submitAnswer(timeout = false) {
  if (feedback.value) return

  clearQuestionTimer()
  const timeSpent = (Date.now() - questionStartTime) / 1000

  let answer = inputAnswer.value || '0'
  if (isNegative.value && !answer.startsWith('-')) {
    answer = '-' + answer
  }

  // 判断正确性：与后端同口径的精确有理数比较（3/4 ≡ 6/8 ≡ 0.75，3 ≢ 3/4）
  const isCorrect = timeout ? false : sameValue(answer, currentQuestion.value.answer)

  feedback.value = isCorrect ? 'correct' : 'wrong'

  if (isCorrect) {
    // 特效避开键盘区：锚点放在答案显示区，鼓励气泡换到左上，答题中不撒彩纸
    // （气泡原本在右下、彩纸盖满全屏，都会压在数字键盘与「确认」键上）
    fb.correct({ silent: true, anchor: answerAnchor.value, cheerAt: 'top', confetti: false })
  } else {
    fb.wrong({ silent: true, anchor: answerAnchor.value, cheerAt: 'top' })
    showShake.value = true
    setTimeout(() => { showShake.value = false }, 500)
  }

  results.value.push({
    expression: currentQuestion.value.expression,
    student_answer: timeout ? '(超时)' : answer,
    is_correct: isCorrect,
    correct_answer: answerText.value,
    time_seconds: timeSpent,
  })

  // 延迟后进入下一题
  setTimeout(() => {
    feedback.value = null
    inputAnswer.value = ''
    isNegative.value = false
    if (currentIndex.value < questions.value.length - 1) {
      // 触发向上滚动动画
      slideUp.value = true
      setTimeout(() => {
        currentIndex.value++
        slideUp.value = false
        startQuestionTimer()
        saveCalcDraft() // 每题作答后刷新草稿（进度 / 已答内容 / 累计用时）
      }, 250)
    } else {
      finishPractice()
    }
  }, isCorrect ? 600 : 1500)
}

// 完成练习
async function finishPractice() {
  clearQuestionTimer()
  totalTime.value = (Date.now() - sessionStartTime) / 1000
  phase.value = 'result'
  clearFlowDraft(CALC_DRAFT) // 全部答完：成绩走结算，草稿不再需要

  if (accuracy.value >= 90) {
    // 正确率 90+：庆祝音 + 全屏彩纸
    fb.finish(true)
  } else {
    fb.reset()
  }

  // 提交到后端
  try {
    const res = await request.post('/api/v1/math/calc/submit', {
      grade: grade.value,
      results: results.value.map(r => ({
        expression: r.expression,
        student_answer: r.student_answer,
        is_correct: r.is_correct,
        time_seconds: r.time_seconds,
      })),
      total_time_seconds: totalTime.value,
    })
    // 服务端判分回填：结果页展示与入库数据用同一份结果
    const serverResults = (res.data as any)?.results
    if (Array.isArray(serverResults) && serverResults.length === results.value.length) {
      results.value = serverResults.map((r: any, i: number) => ({
        expression: r.expression,
        student_answer: r.student_answer,
        is_correct: !!r.is_correct,
        correct_answer: r.correct_answer || results.value[i].correct_answer,
        time_seconds: r.time_seconds ?? results.value[i].time_seconds,
      }))
    }
  } catch (e) {
    console.warn('提交结果失败', e)
  }
}

function restart() {
  playClickSound()
  clearFlowDraft(CALC_DRAFT)
  phase.value = 'setup'
  loadStats()
}

// F14：未完成离开（顶栏返回 / 安卓返回键 / 页内跳转）先确认，选「继续答题」则取消导航
onBeforeRouteLeave(async (_to, _from, next) => {
  if (phase.value !== 'quiz' || questions.value.length === 0) {
    next()
    return
  }
  saveCalcDraft()
  try {
    await confirmAction({
      title: '退出练习',
      message: `还没做完（已答 ${results.value.length}/${questions.value.length} 题）。先离开会保留进度，下次可继续；完成全部题目后成绩才计入统计。`,
      confirmButtonText: '先离开',
      cancelButtonText: '继续答题',
    })
    next()
  } catch {
    next(false)
  }
})

// 刷新 / 切到后台时也存一份，浏览器与 App 内都能续答
function onPageHide() {
  saveCalcDraft()
}

onMounted(() => {
  window.addEventListener('beforeunload', onPageHide)
  document.addEventListener('visibilitychange', onPageHide)
  maybeResumeDraft()
})

onUnmounted(() => {
  window.removeEventListener('beforeunload', onPageHide)
  document.removeEventListener('visibilitychange', onPageHide)
  clearQuestionTimer()
})
</script>

<style scoped>
.calc-daily {
  max-width: 500px;
  margin: 0 auto;
  padding: 10px 16px 8px;
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

/* 配置阶段 */
.setup-phase {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow-y: auto;
  min-height: 0;
}

/* 统计区域 */
.stats-section {
  margin-bottom: 10px;
}

.stats-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.stats-header h2 {
  font-size: 20px;
  color: var(--color-primary);
  margin: 0;
}

.streak-badge {
  background: linear-gradient(135deg, #ff6b35, #f7931e);
  color: #fff;
  font-size: 12px;
  font-weight: 600;
  padding: 3px 10px;
  border-radius: 12px;
}

.assessment-bar {
  background: #e8f0fe;
  color: var(--color-primary);
  font-size: 13px;
  padding: 6px 12px;
  border-radius: 8px;
  margin-bottom: 8px;
  text-align: center;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 6px;
  margin-bottom: 8px;
}

.mini-stat {
  background: var(--bg-secondary);
  border-radius: 8px;
  padding: 8px 4px;
  text-align: center;
}

.mini-val {
  font-size: 16px;
  font-weight: bold;
  color: var(--color-primary);
}

.mini-label {
  font-size: 10px;
  color: var(--text-tertiary);
  margin-top: 2px;
}

/* 趋势柱状图 */
.trend-row {
  display: flex;
  align-items: flex-end;
  gap: 8px;
}

.trend-label {
  font-size: 11px;
  color: var(--text-tertiary);
  white-space: nowrap;
  flex-shrink: 0;
}

.trend-bars {
  display: flex;
  gap: 4px;
  flex: 1;
  align-items: flex-end;
  height: 40px;
}

.trend-item {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.trend-bar-wrap {
  width: 100%;
  height: 32px;
  display: flex;
  align-items: flex-end;
}

.trend-bar {
  width: 100%;
  border-radius: 3px 3px 0 0;
  min-height: 3px;
  transition: height 0.3s;
}

.trend-day {
  font-size: 9px;
  color: #aaa;
  margin-top: 1px;
}

.setup-form {
  width: 100%;
  max-width: 360px;
  align-self: center;
}

.form-item {
  margin-bottom: 12px;
}

.form-item label {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 6px;
}

.grade-select, .count-select, .kp-select {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.grade-btn, .count-btn, .kp-btn {
  padding: 8px 16px;
  border: 2px solid var(--border-light);
  border-radius: 8px;
  background: var(--bg-primary);
  cursor: pointer;
  font-size: 14px;
  transition: all 0.2s;
}

.grade-btn.active, .count-btn.active, .kp-btn.active {
  border-color: var(--color-primary);
  background: #e8f0fe;
  color: var(--color-primary);
  font-weight: 600;
}

.kp-desc {
  color: var(--text-secondary);
  font-size: 12px;
  margin-top: 8px;
  margin-bottom: 0;
}

.start-btn {
  width: 100%;
  margin-top: 8px;
  font-size: 15px;
  padding: 10px;
}

/* 答题阶段 */
.quiz-phase {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  /* 软键盘弹出/横屏把可视高度压到 400 左右时，整块允许滚动，
     不能靠压缩键盘行高来塞进视口（实测 390×420 时按键只剩 17px） */
  overflow-y: auto;
  overscroll-behavior: contain;
}

.progress-bar {
  height: 8px;
  background: linear-gradient(90deg, #e8e8e8, #f0f0f0);
  border-radius: 4px;
  overflow: visible;
  margin-bottom: 8px;
  position: relative;
  box-shadow: inset 0 1px 3px rgba(0,0,0,0.1);
  flex-shrink: 0;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #4caf50, var(--color-primary));
  border-radius: 5px;
  transition: width 0.4s cubic-bezier(0.4, 0, 0.2, 1);
  box-shadow: 0 1px 4px rgba(26, 115, 232, 0.3);
}

.progress-glow {
  position: absolute;
  top: -2px;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: var(--color-primary);
  transform: translateX(-50%);
  box-shadow: 0 0 8px rgba(26, 115, 232, 0.5);
  transition: left 0.4s cubic-bezier(0.4, 0, 0.2, 1);
  opacity: 0.9;
}

.quiz-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
  flex-shrink: 0;
}

.question-index {
  font-size: 14px;
  color: var(--text-secondary);
}

.timer {
  font-size: 16px;
  font-weight: bold;
  color: var(--text-primary);
}

.timer.warning {
  color: #f44336;
  animation: blink 0.5s infinite alternate;
}

@keyframes blink {
  from { opacity: 1; }
  to { opacity: 0.5; }
}

.question-area {
  text-align: center;
  padding: 8px 0;
  flex-shrink: 0;
  flex: 0 0 auto;
  transition: transform 0.25s ease-out, opacity 0.25s ease-out;
}

.question-area.slide-up {
  transform: translateY(-20px);
  opacity: 0;
}

.expression {
  font-size: 40px;
  font-weight: bold;
  color: var(--text-primary);
  letter-spacing: 3px;
}

.answer-hint {
  margin-top: 6px;
  font-size: 13px;
  line-height: 1.5;
  color: var(--text-secondary, #757575);
  letter-spacing: 0;
}

.answer-display {
  text-align: center;
  margin-bottom: 4px;
  flex-shrink: 0;
}

.answer-text {
  font-size: 32px;
  font-weight: bold;
  color: var(--color-primary);
  min-width: 80px;
  display: inline-block;
  border-bottom: 3px solid var(--color-primary);
  padding: 4px 16px;
}

.answer-text.shake {
  animation: shake 0.5s;
}

@keyframes shake {
  0%, 100% { transform: translateX(0); }
  25% { transform: translateX(-5px); }
  75% { transform: translateX(5px); }
}

.feedback {
  text-align: center;
  padding: 4px;
  border-radius: 8px;
  font-size: 14px;
  margin-bottom: 2px;
  min-height: 28px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.feedback.correct {
  background: #e8f5e9;
  color: #2e7d32;
}

.feedback.wrong {
  background: #fbe9e7;
  color: #c62828;
}

.feedback-spacer {
  min-height: 28px;
  flex-shrink: 0;
}

/* 数字键盘：4排布局，右边功能键 */
.keyboard {
  flex: 0.85;
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  grid-template-rows: repeat(4, 1fr);
  gap: 4px;
  margin-top: auto;
  /* 4 行触摸目标 + 3 道间隙，保证键盘区不被 flex 压缩 */
  min-height: calc(var(--touch-target) * 4 + 12px);
  padding-top: 0;
}

.keyboard-row {
  display: contents;
}

/* 可视高度被软键盘/横屏压到 560 以下时，压缩题面与反馈的排版，
   把空间留给 4×44px 键盘，避免“能点但要点前先滚动”（审计第 5 项 软键盘） */
@media (max-height: 560px) {
  .calc-daily {
    padding-bottom: 0;
  }
  .quiz-header {
    margin-bottom: 4px;
  }
  .progress-bar {
    margin-bottom: 4px;
    height: 6px;
  }
  .question-area {
    padding: 2px 0;
  }
  .expression {
    font-size: 28px;
    letter-spacing: 1px;
  }
  .answer-hint {
    margin-top: 2px;
    font-size: 11px;
  }
  .answer-text {
    font-size: 24px;
    padding: 2px 12px;
  }
  .feedback,
  .feedback-spacer {
    min-height: 22px;
  }
}

.key {
  /* 不低于平台触摸目标，空间不够时由 .quiz-phase 滚动而不是压扁按键 */
  min-height: var(--touch-target);
  font-size: 22px;
  font-weight: 600;
  border: none;
  border-radius: 8px;
  background: #f5f5f5;
  cursor: pointer;
  transition: all 0.1s;
  min-height: 0;
  padding: 0;
}

.key-frac {
  background: #e3f2fd;
  color: #1565c0;
}

.key-frac--idle {
  background: #f0f0f0;
  color: #9e9e9e;
}

.key-confirm {
  grid-row: span 2;
  background: var(--color-primary);
  color: #fff;
}

.key:active {
  background: #e0e0e0;
  transform: scale(0.95);
}

.key-del {
  background: #fff3e0;
  color: #e65100;
}

.key-negative {
  background: #e8eaf6;
  color: #3949ab;
}

.key-confirm {
  flex: 2;
  background: var(--color-primary);
  color: #fff;
}

.key-confirm:active {
  background: #1557b0;
}

.key-confirm:disabled {
  background: #ccc;
  cursor: not-allowed;
}

/* 结果阶段 */
.result-phase {
  flex: 1;
  padding-top: 12px;
  overflow-y: auto;
}

.result-header {
  text-align: center;
  margin-bottom: 12px;
}

.result-emoji {
  font-size: 20px; font-weight: 700; color: var(--color-primary); margin-bottom: 4px;
}

.result-header h2 {
  font-size: 22px;
  color: var(--text-primary);
}

.result-stats {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 8px;
  margin-bottom: 12px;
}

.stat-item {
  background: var(--bg-secondary);
  border-radius: 10px;
  padding: 10px;
  text-align: center;
}

.stat-value {
  font-size: 22px;
  font-weight: bold;
  color: var(--color-primary);
}

.stat-label {
  font-size: 12px;
  color: var(--text-tertiary);
  margin-top: 4px;
}

.wrong-section {
  margin-bottom: 12px;
}

.wrong-section h3 {
  font-size: 16px;
  margin-bottom: 12px;
  color: var(--text-primary);
}

.wrong-list {
  max-height: 120px;
  overflow-y: auto;
}

.wrong-item {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 10px 12px;
  background: #fff3f0;
  border-radius: 8px;
  margin-bottom: 8px;
  font-size: 13px;
}

.wrong-expr {
  font-weight: 600;
  color: var(--text-primary);
}

.wrong-answer {
  color: #c62828;
}

.correct-answer {
  color: #2e7d32;
}

.result-actions {
  display: flex;
  gap: 12px;
  justify-content: center;
}

.result-actions .el-button {
  min-width: 120px;
}
</style>
