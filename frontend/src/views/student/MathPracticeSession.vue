<template>
  <div class="math-practice-session" v-loading="loading">
    <!-- 答题阶段 -->
    <div v-if="phase === 'quiz'">
      <div class="quiz-header">
        <span class="q-index">{{ currentIndex + 1 }} / {{ questions.length }}</span>
        <span class="q-confidence" v-if="confidence">
          {{
            confidence === 'sure' ? '确定'
            : confidence === 'hesitant' ? '犹豫'
            : confidence === 'unsure' ? '没底'
            : '不会'
          }}
        </span>
      </div>
      <p v-if="resumeTip" class="resume-tip">{{ resumeTip }}</p>

      <!-- 题目 -->
      <div class="question-card">
        <div class="q-type">{{ typeLabel }}</div>
        <div class="q-content" v-html="questionContent"></div>
      </div>

      <!-- 选择题 -->
      <div v-if="currentQuestion.question_type === 'choice'" class="options">
        <div
          v-for="(opt, i) in options" :key="i"
          :class="['option', { selected: selectedAnswer === opt, correct: showResult && i === correctOptionIndex, wrong: showResult && selectedAnswer === opt && i !== correctOptionIndex }]"
          @click="selectOption(opt)"
        >
          <span class="opt-letter">{{ letterOf(Number(i)) }}</span>{{ opt }}
        </div>
      </div>

      <!-- 判断题 -->
      <div v-else-if="currentQuestion.question_type === 'judgment'" class="options">
        <div
          :class="['option', { selected: selectedAnswer === '正确', correct: showResult && correctText === '正确', wrong: showResult && selectedAnswer === '正确' && correctText !== '正确' }]"
          @click="selectOption('正确')"
        >正确</div>
        <div
          :class="['option', { selected: selectedAnswer === '错误', correct: showResult && correctText === '错误', wrong: showResult && selectedAnswer === '错误' && correctText !== '错误' }]"
          @click="selectOption('错误')"
        >错误</div>
      </div>

      <!-- 填空题 -->
      <div v-else class="fill-blank">
        <input
          ref="fillInputRef"
          v-model="fillAnswer"
          class="fill-input"
          placeholder="输入答案，分数可填 3/4"
          inputmode="text"
          autocomplete="off"
          @keyup.enter="submitAnswer"
        />
        <p class="fill-tip">填好后点下方“提交”按钮，分数用 / 分隔（如 3/4）</p>
      </div>

      <!-- 服务端判分结果 -->
      <div v-if="showResult" :class="['verdict', judged[currentQuestion.id]?.is_correct ? 'ok' : 'no']">
        <p class="verdict-title">{{ judged[currentQuestion.id]?.is_correct ? '答对了' : '答错了' }}</p>
        <p class="verdict-line">正确答案：{{ judged[currentQuestion.id]?.correct_answer || '—' }}</p>
        <p v-if="judged[currentQuestion.id]?.analysis" class="verdict-line">{{ judged[currentQuestion.id]?.analysis }}</p>
        <p v-else-if="judged[currentQuestion.id] && !judged[currentQuestion.id].correct_answer" class="verdict-tip">本题暂无标准答案，已请老师复核</p>
      </div>

      <!-- 自信度选择 -->
      <div v-if="!showResult" class="confidence-select">
        <p class="conf-label">你确定吗？</p>
        <div class="conf-options">
          <button :class="['conf-btn', { active: confidence === 'sure' }]" @click="confidence = 'sure'">确定</button>
          <button :class="['conf-btn', { active: confidence === 'hesitant' }]" @click="confidence = 'hesitant'">犹豫</button>
          <button :class="['conf-btn', { active: confidence === 'unsure' }]" @click="confidence = 'unsure'">没底</button>
          <button :class="['conf-btn', { active: confidence === 'unknown' }]" @click="confidence = 'unknown'">不会</button>
        </div>
      </div>

      <!-- 提交/下一题 -->
      <div class="action-area">
        <el-button v-if="!showResult && hasAnswer" type="primary" size="large" :loading="judging" @click="submitAnswer">
          提交
        </el-button>
        <p v-else-if="!showResult" class="action-tip">{{ isChoiceLike ? '选一个答案后提交' : '先输入答案' }}</p>
        <el-button v-if="showResult" type="primary" size="large" @click="nextQuestion">
          {{ currentIndex < questions.length - 1 ? '下一题' : '查看结果' }}
        </el-button>
        <p v-if="judgeError" class="action-tip error">{{ judgeError }}</p>
      </div>
    </div>

    <!-- 结果页 -->
    <div v-else-if="phase === 'result'" class="result-phase">
      <div class="result-header">
        <div class="result-emoji">{{ accuracy >= 80 ? '出色' : accuracy >= 60 ? '不错' : '加油' }}</div>
        <h2>{{ accuracy >= 80 ? '做得好！' : accuracy >= 60 ? '还不错！' : '继续加油！' }}</h2>
      </div>
      <div class="result-stats">
        <div class="stat"><span class="val">{{ displayCorrectCount }}</span><span class="lbl">答对</span></div>
        <div class="stat"><span class="val">{{ displayTotalCount }}</span><span class="lbl">总题数</span></div>
        <div class="stat"><span class="val">{{ accuracy }}%</span><span class="lbl">正确率</span></div>
      </div>
      <!-- 逐题回顾：数据来自服务端，与入库结果一致 -->
      <div v-if="reviewList.length" class="review-list">
        <div
          v-for="(item, i) in reviewList" :key="item.question_id"
          :class="['review-item', item.is_correct ? 'ok' : 'no']"
        >
          <span class="review-index">{{ i + 1 }}</span>
          <div class="review-body">
            <p class="review-question">{{ textOf(item.question_id) }}</p>
            <p class="review-line">我的答案：{{ item.student_answer || '未作答' }}</p>
            <p class="review-line">正确答案：{{ item.correct_answer || '暂无标准答案' }}</p>
          </div>
        </div>
      </div>
      <div class="result-actions">
        <el-button type="primary" @click="router.push('/student/math')">返回数学乐园</el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import request from '@/utils/request'
import { playClickSound, playCorrectSound, playWrongSound } from '@/utils/soundEffects'

const route = useRoute()
const router = useRouter()
const loading = ref(true)
const phase = ref<'quiz' | 'result'>('quiz')
const sessionId = route.params.sessionId as string

interface JudgedItem {
  is_correct: boolean
  correct_answer: string
  analysis?: string
}

const questions = ref<any[]>([])
const currentIndex = ref(0)
const fillAnswer = ref('')
const confidence = ref('')
const showResult = ref(false)
const judging = ref(false)
const judgeError = ref('')
const resumeTip = ref('')
const fillInputRef = ref<HTMLInputElement | null>(null)
// 逐题作答/判分均以题目 id 为键，对错一律采用服务端结论（F03）
const answers = ref<Record<string, string>>({})
const confidences = ref<Record<string, string>>({})
const judged = ref<Record<string, JudgedItem>>({})
const serverStats = ref<{ correct: number; total: number; accuracy: number } | null>(null)
const review = ref<any[]>([])

const currentQuestion = computed<any>(() => questions.value[currentIndex.value] || {})
const selectedAnswer = computed(() => answers.value[currentQuestion.value.id] || '')
const hasAnswer = computed(() => !!(fillAnswer.value || selectedAnswer.value))
const isChoiceLike = computed(() => ['choice', 'judgment'].includes(currentQuestion.value?.question_type))
const typeLabel = computed(() => {
  const t = currentQuestion.value?.question_type
  if (t === 'choice') return '选择题'
  if (t === 'judgment') return '判断题'
  return '填空题'
})
const questionContent = computed(() => {
  const q = currentQuestion.value
  if (!q) return ''
  if (q.text) return q.text
  const c = q.content
  if (!c) return ''
  if (typeof c === 'string') return c
  return c.question || c.text || JSON.stringify(c)
})
const options = computed(() => {
  const q = currentQuestion.value
  if (Array.isArray(q?.options) && q.options.length) return q.options
  if (Array.isArray(q?.content?.options)) return q.content.options
  return []
})
function letterOf(index: number) {
  return String.fromCharCode(65 + index)
}
const correctText = computed(() => judged.value[currentQuestion.value.id]?.correct_answer || '')
const correctOptionIndex = computed(() => {
  const match = /^([A-Z])[\.．\s]/.exec(correctText.value || '')
  if (!match) return -1
  const index = match[1].charCodeAt(0) - 65
  return index >= 0 && index < options.value.length ? index : -1
})
const answeredCount = computed(() => Object.keys(judged.value).length)
const correctCount = computed(() => Object.values(judged.value).filter(j => j.is_correct).length)
const accuracy = computed(() => {
  if (serverStats.value) return Math.round(serverStats.value.accuracy || 0)
  if (answeredCount.value === 0) return 0
  return Math.round((correctCount.value / answeredCount.value) * 100)
})
const displayCorrectCount = computed(() => serverStats.value?.correct ?? correctCount.value)
const displayTotalCount = computed(() => serverStats.value?.total ?? questions.value.length)
const reviewList = computed(() => {
  if (review.value.length) return review.value
  // 未拿到服务端逐题结果时，用本地已知的草稿兜底展示
  return questions.value
    .filter(q => judged.value[q.id])
    .map(q => ({
      question_id: q.id,
      student_answer: answers.value[q.id] || '',
      correct_answer: judged.value[q.id].correct_answer,
      is_correct: judged.value[q.id].is_correct,
    }))
})
function textOf(questionId: string) {
  const q = questions.value.find(item => item.id === questionId)
  if (!q) return ''
  if (q.text) return q.text
  const c = q.content
  if (!c) return ''
  if (typeof c === 'string') return c
  return c.question || c.text || ''
}

function selectOption(opt: string) {
  if (showResult.value) return
  playClickSound()
  judgeError.value = ''
  answers.value[currentQuestion.value.id] = opt
}

// 把当前题的作答状态从缓存里回读（支持刷新/返回后继续）
function syncCurrentState() {
  const q = currentQuestion.value
  const id = q?.id
  if (!id) return
  fillAnswer.value = ''
  if (q.question_type === 'fill_blank' || q.question_type === 'short_answer') {
    fillAnswer.value = answers.value[id] || ''
  }
  confidence.value = confidences.value[id] || ''
  showResult.value = !!judged.value[id]
}

async function submitAnswer() {
  const q = currentQuestion.value
  const id = q?.id
  if (!id || judged.value[id] || judging.value) return

  const studentAnswer = String(fillAnswer.value || answers.value[id] || '').trim()
  if (!studentAnswer) {
    judgeError.value = q.question_type === 'choice' || q.question_type === 'judgment' ? '请先选一个答案' : '请先输入答案'
    return
  }
  playClickSound()
  answers.value[id] = studentAnswer
  confidences.value[id] = confidence.value || 'sure'
  judgeError.value = ''
  judging.value = true
  try {
    // 逐题交给服务端判分，同时写入草稿（F03）
    const res = await request.post(`/api/v1/math/practice/${sessionId}/answer`, {
      question_id: id,
      student_answer: studentAnswer,
      confidence: confidences.value[id],
    })
    const data: any = res.data || {}
    judged.value[id] = {
      is_correct: !!data.is_correct,
      correct_answer: data.correct_answer || '',
      analysis: data.analysis || '',
    }
    if (data.is_correct) playCorrectSound()
    else playWrongSound()
    showResult.value = true
  } catch (e) {
    console.error('提交答案失败', e)
    judgeError.value = '提交失败，请重试'
  } finally {
    judging.value = false
  }
}

function nextQuestion() {
  playClickSound()
  judgeError.value = ''
  if (currentIndex.value < questions.value.length - 1) {
    currentIndex.value++
    syncCurrentState()
    // 自动聚焦填空题输入框
    nextTick(() => {
      if (fillInputRef.value) fillInputRef.value.focus()
    })
  } else {
    finishSession()
  }
}

async function finishSession() {
  phase.value = 'result'
  try {
    const res = await request.post(`/api/v1/math/practice/${sessionId}/submit`, {
      results: questions.value.map(q => ({
        question_id: q.id,
        student_answer: answers.value[q.id] || '',
        confidence: confidences.value[q.id] || 'sure',
      })),
    })
    // 结果页统计与逐题回顾均以服务端为准
    const data: any = res.data || {}
    if (typeof data.correct_count === 'number' && typeof data.total_count === 'number') {
      serverStats.value = {
        correct: data.correct_count,
        total: data.total_count,
        accuracy: data.accuracy || 0,
      }
    }
    if (Array.isArray(data.results)) review.value = data.results
  } catch (e) {
    console.warn('提交练习失败', e)
  }
}

onMounted(async () => {
  try {
    const res = await request.get(`/api/v1/math/practice/${sessionId}`)
    const data: any = res.data || {}
    questions.value = data.questions || []

    // 恢复逐题草稿：中途退出后可从最后一道未做的题接着来
    const draft: any[] = Array.isArray(data.details) ? data.details : []
    for (const item of draft) {
      const id = item?.question_id
      if (!id) continue
      answers.value[id] = String(item.student_answer ?? '')
      confidences.value[id] = String(item.confidence || 'sure')
      judged.value[id] = {
        is_correct: !!item.is_correct,
        correct_answer: String(item.correct_answer ?? ''),
      }
    }
    if (draft.length) {
      review.value = draft
      const firstUnanswered = questions.value.findIndex(q => !judged.value[q.id])
      if (firstUnanswered > 0) {
        currentIndex.value = firstUnanswered
        resumeTip.value = `已恢复上次进度，从第 ${firstUnanswered + 1} 题继续`
      }
    }
    syncCurrentState()

    // 已交卷的会话直接看结果
    if (data.status === 'submitted' || data.status === 'reviewed') {
      serverStats.value = {
        correct: Object.values(judged.value).filter(j => j.is_correct).length,
        total: questions.value.length,
        accuracy: questions.value.length
          ? (Object.values(judged.value).filter(j => j.is_correct).length / questions.value.length) * 100
          : 0,
      }
      phase.value = 'result'
    }
  } catch (e) {
    console.error('加载练习失败', e)
  } finally {
    loading.value = false
    // 初始加载完成后自动聚焦填空题
    nextTick(() => {
      if (fillInputRef.value) fillInputRef.value.focus()
    })
  }
})
</script>

<style scoped>
.math-practice-session {
  max-width: 600px;
  margin: 0 auto;
  padding: 16px;
  min-height: 100vh;
}

.quiz-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.q-index {
  font-size: 14px;
  color: var(--text-secondary);
}

.q-confidence {
  font-size: 13px;
}

.question-card {
  background: var(--bg-secondary);
  border-radius: 12px;
  padding: 20px;
  margin-bottom: 20px;
}

.q-type {
  font-size: 12px;
  color: var(--text-tertiary);
  margin-bottom: 8px;
}

.q-content {
  font-size: 16px;
  color: var(--text-primary);
  line-height: 1.6;
}

.options {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-bottom: 20px;
}

.option {
  padding: 14px 16px;
  border: 2px solid var(--border-light);
  border-radius: 10px;
  cursor: pointer;
  font-size: 15px;
  transition: all 0.2s;
  min-height: 44px;
  display: flex;
  align-items: center;
}

.opt-letter {
  display: inline-block;
  min-width: 22px;
  margin-right: 8px;
  font-weight: 700;
  color: var(--color-primary);
}

.option.selected {
  border-color: var(--color-primary);
  background: #e8f0fe;
}

.option.correct {
  border-color: #4caf50;
  background: #e8f5e9;
}

.option.wrong {
  border-color: #f44336;
  background: #fbe9e7;
}

.fill-blank {
  margin-bottom: 20px;
}

.fill-input {
  width: 100%;
  padding: 14px;
  font-size: 18px;
  border: 2px solid var(--border-light);
  border-radius: 10px;
  text-align: center;
  outline: none;
}

.fill-input:focus {
  border-color: var(--color-primary);
}

.confidence-select {
  margin-bottom: 20px;
}

.fill-tip,
.action-tip,
.resume-tip {
  margin: 8px 0 0;
  font-size: 13px;
  color: var(--text-secondary, #757575);
  text-align: center;
}

.action-tip.error {
  color: #d32f2f;
}

.verdict {
  border-radius: 10px;
  padding: 12px 16px;
  margin-bottom: 16px;
}

.verdict.ok {
  background: #e8f5e9;
}

.verdict.no {
  background: #fbe9e7;
}

.verdict-title {
  margin: 0 0 6px;
  font-size: 16px;
  font-weight: 700;
}

.verdict.ok .verdict-title {
  color: #2e7d32;
}

.verdict.no .verdict-title {
  color: #c62828;
}

.verdict-line,
.verdict-tip {
  margin: 2px 0;
  font-size: 14px;
  line-height: 1.5;
  color: var(--text-primary);
}

.review-list {
  margin: 8px 0 24px;
  text-align: left;
}

.review-item {
  display: flex;
  gap: 10px;
  padding: 12px;
  border-radius: 10px;
  background: var(--bg-secondary);
  margin-bottom: 10px;
}

.review-item.no {
  background: #fff3f0;
}

.review-index {
  flex: 0 0 24px;
  height: 24px;
  border-radius: 50%;
  background: var(--color-primary);
  color: #fff;
  font-size: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.review-body {
  min-width: 0;
  flex: 1;
}

.review-question {
  margin: 0 0 4px;
  font-size: 14px;
  line-height: 1.5;
  word-break: break-word;
}

.review-line {
  margin: 0;
  font-size: 13px;
  color: var(--text-secondary, #757575);
  word-break: break-word;
}

.conf-label {
  font-size: 13px;
  color: var(--text-secondary);
  margin-bottom: 8px;
}

.conf-options {
  display: flex;
  gap: 8px;
}

.conf-btn {
  flex: 1;
  padding: 8px;
  min-height: 44px;
  border: 1px solid var(--border-light);
  border-radius: 8px;
  background: var(--bg-primary);
  cursor: pointer;
  font-size: 13px;
  transition: all 0.2s;
}

.conf-btn.active {
  border-color: var(--color-primary);
  background: #e8f0fe;
  color: var(--color-primary);
}

.action-area {
  text-align: center;
}

.action-area .el-button {
  min-width: 200px;
}

.result-phase {
  text-align: center;
  padding-top: 40px;
}

.result-emoji {
  font-size: 20px; font-weight: 700; color: var(--color-primary); margin-bottom: 8px;
}

.result-header h2 {
  font-size: 22px;
  color: var(--text-primary);
}

.result-stats {
  display: flex;
  justify-content: center;
  gap: 24px;
  margin: 24px 0;
}

.stat {
  text-align: center;
}

.stat .val {
  display: block;
  font-size: 24px;
  font-weight: bold;
  color: var(--color-primary);
}

.stat .lbl {
  font-size: 12px;
  color: var(--text-tertiary);
}

.result-actions {
  margin-top: 24px;
}
</style>
