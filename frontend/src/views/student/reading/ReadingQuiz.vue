<template>
  <div class="reading-quiz">
    <!-- 异常：无题目数据（刷新页面等） -->
    <el-empty v-if="!questions.length" description="题目数据丢失，请回到书籍页重新闯关">
      <el-button type="primary" @click="router.push('/student/reading')">返回书库</el-button>
    </el-empty>

    <!-- 答题阶段 -->
    <template v-else-if="phase === 'answering' && currentQuestion">
      <div class="progress-header">
        <el-button text aria-label="退出测试" @click="confirmExit">
          <el-icon><Close /></el-icon>
        </el-button>
        <div class="progress-dots">
          <span
            v-for="(q, idx) in questions"
            :key="q.id"
            class="dot"
            :class="{ current: idx === currentIndex, answered: !!answers[q.id] }"
          />
        </div>
        <span class="progress-text">{{ currentIndex + 1 }}/{{ questions.length }}</span>
      </div>

      <div class="question-card">
        <div class="question-type-tag">
          <el-tag size="small" type="info">{{ typeLabel }}</el-tag>
          <el-tag v-if="currentQuestion.section_title" size="small" effect="plain">
            {{ currentQuestion.section_title }}
          </el-tag>
        </div>
        <div class="question-text">
          <template v-if="currentQuestion.question_type === 'fill_blank'">
            <span v-for="(part, i) in blankParts" :key="i">
              <span v-if="part.isBlank" class="blank-slot">{{ answers[currentQuestion.id] || '____' }}</span>
              <template v-else>{{ part.text }}</template>
            </span>
          </template>
          <template v-else>{{ currentQuestion.content.text }}</template>
        </div>

        <!-- 选择题选项 -->
        <div v-if="currentQuestion.question_type === 'choice'" class="options-list" :class="{ 'qj-lock': locked }">
          <div
            v-for="(opt, idx) in currentQuestion.content.options || []"
            :key="idx"
            class="option-item"
            :data-opt="optionLetter(idx)"
            :class="optCls(optionLetter(idx))"
            @click="selectAnswer(optionLetter(idx), $event)"
          >
            <span class="option-letter">{{ optionLetter(idx) }}</span>
            <span class="option-text">{{ opt }}</span>
          </div>
        </div>

        <!-- 判断题 -->
        <div v-else-if="currentQuestion.question_type === 'judgment'" class="judgment-btns" :class="{ 'qj-lock': locked }">
          <div
            class="judge-btn right"
            data-opt="对"
            :class="optCls('对')"
            @click="selectAnswer('对', $event)"
          >
            对
          </div>
          <div
            class="judge-btn wrong"
            data-opt="错"
            :class="optCls('错')"
            @click="selectAnswer('错', $event)"
          >
            错
          </div>
        </div>

        <!-- 填空题：候选词 -->
        <div v-else class="word-bank" :class="{ 'qj-lock': locked }">
          <div
            v-for="word in currentQuestion.content.word_bank || []"
            :key="word"
            class="word-item"
            :data-opt="word"
            :class="optCls(word)"
            @click="selectAnswer(word, $event)"
          >
            {{ word }}
          </div>
        </div>

        <!-- 逐题判分反馈 -->
        <div v-if="currentJudge" class="qj-fb" :class="currentJudge.is_correct ? 'ok' : 'no'">
          <span class="qj-fb-head">{{ currentJudge.is_correct ? '✓ 答对了' : '✗ 答错了' }}</span>
          <span v-if="!currentJudge.is_correct && currentJudge.correct_answer" class="qj-fb-ans">
            正确答案：<b>{{ currentJudge.correct_answer }}</b>
          </span>
          <span v-if="currentJudge.explanation" class="qj-fb-explain">{{ currentJudge.explanation }}</span>
        </div>
        <div v-else-if="locked" class="qj-hint">本题已作答，继续下一题吧</div>
        <div v-else class="qj-hint">选好答案后点下方「确认本题」，马上知道对错</div>
      </div>

      <div class="nav-btns">
        <el-button :disabled="currentIndex === 0" @click="prevQuestion">上一题</el-button>
        <el-button
          v-if="!locked"
          type="warning"
          :disabled="!canConfirm"
          :loading="checking"
          @click="primaryAction"
        >
          确认本题
        </el-button>
        <el-button
          v-else-if="currentIndex < questions.length - 1"
          type="primary"
          @click="nextQuestion"
        >
          下一题
        </el-button>
        <el-button
          v-else
          type="success"
          :loading="submitting"
          :disabled="!allAnswered"
          @click="submitQuiz"
        >
          {{ allAnswered ? '提交闯关' : `还有 ${unansweredCount} 题未答` }}
        </el-button>
      </div>
    </template>

    <!-- 结果阶段 -->
    <template v-else-if="phase === 'result' && result">
      <div class="result-page">
        <div class="result-header">
          <div class="result-emoji">{{ resultEmoji }}</div>
          <div class="result-title">{{ result.mastery_level }}！</div>
          <el-progress
            type="circle"
            :percentage="result.mastery"
            :width="120"
            :stroke-width="10"
            :color="masteryColor"
          >
            <template #default>
              <div class="circle-inner">
                <div class="circle-num">{{ result.correct_count }}/{{ result.total_count }}</div>
                <div class="circle-label">答对题数</div>
              </div>
            </template>
          </el-progress>
          <p class="result-desc">{{ resultDesc }}</p>
        </div>

        <!-- 分章节掌握度 -->
        <div class="section-stats" v-if="sectionEntries.length">
          <h3 class="block-title">章节掌握度</h3>
          <div
            v-for="[title, stat] in sectionEntries"
            :key="title"
            class="section-row"
            :class="{ weak: stat.rate < 0.6 }"
          >
            <div class="section-name">{{ title }}</div>
            <div class="section-bar">
              <el-progress
                :percentage="Math.round(stat.rate * 100)"
                :stroke-width="10"
                :color="stat.rate >= 0.85 ? '#67c23a' : stat.rate >= 0.6 ? '#e6a23c' : '#f56c6c'"
              />
            </div>
            <el-button
              v-if="stat.rate < 0.6"
              size="small"
              type="warning"
              plain
              @click="reread(title)"
            >
              去重读
            </el-button>
          </div>
        </div>

        <!-- 逐题解析 -->
        <div class="answer-review">
          <h3 class="block-title">逐题解析</h3>
          <div
            v-for="(d, i) in result.details"
            :key="d.question_id"
            class="review-item"
            :class="d.is_correct ? 'correct' : 'wrong'"
          >
            <div class="review-head">
              <span class="review-index">{{ i + 1 }}</span>
              <span class="review-status">{{ d.is_correct ? '✔ 答对' : '✘ 答错' }}</span>
            </div>
            <div class="review-question">{{ d.question_text }}</div>
            <div class="review-answers">
              <span>你的答案：<b :class="d.is_correct ? 'ans-ok' : 'ans-bad'">{{ d.student_answer }}</b></span>
              <span v-if="!d.is_correct">正确答案：<b class="ans-ok">{{ d.correct_answer }}</b></span>
            </div>
            <div class="review-analysis" v-if="d.analysis">{{ d.analysis }}</div>
          </div>
        </div>

        <div class="result-actions">
          <el-button size="large" @click="reread('')">再读一遍</el-button>
          <el-button size="large" type="primary" @click="again">再闯一关</el-button>
          <el-button size="large" @click="router.push('/student/reading')">返回书库</el-button>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter, onBeforeRouteLeave } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Close } from '@element-plus/icons-vue'
import { readingApi } from '@/api/reading'
import type { ReadingQuestion, ReadingQuizResult } from '@/api/reading'
import type { AnswerCheckResult } from '@/api/answerCheck'
import { isCorrectKey, useAnswerFeedback } from '@/composables/useAnswerFeedback'
import { playClickSound } from '@/utils/soundEffects'

const route = useRoute()
const router = useRouter()
const sessionId = route.params.sessionId as string

// 题目数据从路由 state 传入（阅读器创建闯关后跳转）
const stateData = (history.state || {}) as {
  bookId?: string
  bookTitle?: string
  questions?: ReadingQuestion[]
}
const bookId = stateData.bookId || ''
const bookTitle = stateData.bookTitle || ''
const questions = ref<ReadingQuestion[]>(stateData.questions || [])

const phase = ref<'answering' | 'result'>('answering')
const currentIndex = ref(0)
const answers = ref<Record<string, string>>({})
const submitting = ref(false)
const result = ref<ReadingQuizResult | null>(null)
let submitted = false

const currentQuestion = computed(() => questions.value[currentIndex.value] || null)
const allAnswered = computed(() => questions.value.every(q => !!answers.value[q.id]))
const unansweredCount = computed(() => questions.value.filter(q => !answers.value[q.id]).length)

const typeLabel = computed(() => {
  const q = currentQuestion.value
  if (!q) return ''
  return { choice: '选择题', judgment: '判断题', fill_blank: '填空题' }[q.question_type] || '题目'
})

// 填空题按 ____ 切分
const blankParts = computed(() => {
  const text = currentQuestion.value?.content.text || ''
  const parts: { text: string; isBlank: boolean }[] = []
  const regex = /_{2,}/g
  let last = 0
  let m
  while ((m = regex.exec(text)) !== null) {
    if (m.index > last) parts.push({ text: text.slice(last, m.index), isBlank: false })
    parts.push({ text: '', isBlank: true })
    last = m.index + m[0].length
  }
  if (last < text.length) parts.push({ text: text.slice(last), isBlank: false })
  return parts
})

function optionLetter(idx: number) {
  return String.fromCharCode(65 + idx)
}

// ===== 逐题即时判分（答题反馈层 P2）=====
const fb = useAnswerFeedback()
const checking = ref(false)
/** 判分接口异常的题不阻断流程，最终 submit 仍会判分 */
const checkSkipped = ref<Record<string, boolean>>({})
let pickedEl: HTMLElement | null = null

const currentJudge = computed<AnswerCheckResult | null>(() => {
  const q = currentQuestion.value
  return q ? fb.judged.value[q.id] || null : null
})
const locked = computed(() => {
  const q = currentQuestion.value
  if (!q) return false
  return !!fb.judged.value[q.id] || !!checkSkipped.value[q.id]
})
const canConfirm = computed(() => {
  const q = currentQuestion.value
  return !!q && !!answers.value[q.id]
})

function optCls(key: string) {
  const q = currentQuestion.value
  if (!q) return {}
  const picked = answers.value[q.id] === key
  const j = fb.judged.value[q.id]
  if (!j) return { selected: picked }
  return {
    selected: picked,
    'qj-right': picked && !!j.is_correct,
    'qj-wrong': picked && !j.is_correct,
    'qj-reveal': !j.is_correct && isCorrectKey(j.correct_answer, key),
  }
}

function selectAnswer(ans: string, e?: MouseEvent) {
  const q = currentQuestion.value
  if (!q || locked.value) return
  playClickSound()
  answers.value[q.id] = ans
  // currentTarget 只在事件派发期间有效，必须在这里同步取走
  pickedEl = (e?.currentTarget as HTMLElement) || null
}

/** 确认本题 → 单题判分接口 → 即时音效/特效/对错反馈 */
async function confirmQuestion() {
  const q = currentQuestion.value
  if (!q || locked.value || checking.value || !answers.value[q.id]) return
  checking.value = true
  const res = await fb.checkAndJudge(q.id, answers.value[q.id], { anchor: pickedEl })
  checking.value = false
  if (res === null) checkSkipped.value[q.id] = true
}

/** 底部主按钮：未判分先确认本题，已判分则进入下一题 */
function primaryAction() {
  if (!locked.value) {
    confirmQuestion()
  } else if (currentIndex.value < questions.value.length - 1) {
    nextQuestion()
  } else {
    submitQuiz()
  }
}

function prevQuestion() {
  playClickSound()
  pickedEl = null
  if (currentIndex.value > 0) currentIndex.value -= 1
}

function nextQuestion() {
  playClickSound()
  pickedEl = null
  if (currentIndex.value < questions.value.length - 1) currentIndex.value += 1
}

async function submitQuiz() {
  if (!allAnswered.value || submitting.value) return
  submitting.value = true
  try {
    const payload = questions.value.map(q => ({ question_id: q.id, answer: answers.value[q.id] }))
    result.value = await readingApi.submitQuiz(sessionId, payload)
    submitted = true
    phase.value = 'result'
    fb.finish(result.value.mastery >= 60)
    window.scrollTo({ top: 0 })
  } catch (e: any) {
    console.error('提交失败', e)
    ElMessage.error(e?.response?.data?.detail || '提交失败，请重试')
  } finally {
    submitting.value = false
  }
}

// ============ 结果页 ============

const sectionEntries = computed(() => Object.entries(result.value?.section_stats || {}))

const masteryColor = computed(() => {
  const m = result.value?.mastery ?? 0
  if (m >= 85) return '#67c23a'
  if (m >= 60) return '#e6a23c'
  return '#f56c6c'
})

const resultEmoji = computed(() => {
  const m = result.value?.mastery ?? 0
  if (m >= 85) return '优秀'
  if (m >= 60) return '良好'
  return '继续'
})

const resultDesc = computed(() => {
  const m = result.value?.mastery ?? 0
  if (m >= 85) return `太棒了！《${bookTitle}》你已经完全掌握！`
  if (m >= 60) return `不错！《${bookTitle}》大部分内容都掌握了，薄弱章节再读一读！`
  return `《${bookTitle}》还有不少内容没掌握，回去再读一读，再来闯关吧！`
})

function reread(sectionTitle: string) {
  playClickSound()
  const query = sectionTitle ? { section: sectionTitle } : {}
  router.push({ path: `/student/reading/book/${bookId}`, query })
}

function again() {
  playClickSound()
  router.push(`/student/reading/book/${bookId}`)
}

function confirmExit() {
  ElMessageBox.confirm('闯关还没完成，确定要退出吗？', '提示', {
    confirmButtonText: '退出',
    cancelButtonText: '继续答题',
    type: 'warning',
  }).then(() => {
    submitted = true
    router.push(`/student/reading/book/${bookId}`)
  }).catch(() => {})
}

onBeforeRouteLeave(() => {
  if (!submitted && phase.value === 'answering' && Object.keys(answers.value).length > 0) {
    ElMessage.warning('闯关未完成，已退出')
  }
  return true
})
</script>

<style scoped>
.reading-quiz {
  min-height: 100vh;
  background: linear-gradient(180deg, #fdf6ec 0%, #faf8f5 40%);
  padding: 12px;
  max-width: 720px;
  margin: 0 auto;
}

/* ===== 答题阶段 ===== */
.progress-header {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 4px 0 12px;
}

.progress-dots {
  flex: 1;
  display: flex;
  gap: 5px;
  flex-wrap: wrap;
}

.dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #e0d8cc;
  transition: all 0.2s;
}

.dot.answered {
  background: #67c23a;
}

.dot.current {
  background: #e6a23c;
  transform: scale(1.3);
}

.progress-text {
  font-size: 13px;
  color: var(--text-secondary);
  white-space: nowrap;
}

.question-card {
  background: var(--bg-primary);
  border-radius: 16px;
  padding: 20px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
}

.question-type-tag {
  display: flex;
  gap: 6px;
  margin-bottom: 12px;
}

.question-text {
  font-size: 17px;
  line-height: 1.7;
  color: var(--text-primary);
  margin-bottom: 18px;
}

.blank-slot {
  display: inline-block;
  min-width: 60px;
  padding: 0 8px;
  border-bottom: 2px solid #e6a23c;
  color: #e6a23c;
  font-weight: 600;
  text-align: center;
}

.options-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.option-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px;
  border: 2px solid #f0ebe4;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.15s;
}

.option-item:hover {
  border-color: #e6a23c;
}

.option-item.selected {
  border-color: #e6a23c;
  background: #fdf6ec;
}

.option-letter {
  flex-shrink: 0;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: #f4f4f5;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 13px;
  color: var(--text-secondary);
}

.option-item.selected .option-letter {
  background: #e6a23c;
  color: #fff;
}

.option-text {
  line-height: 1.5;
  color: var(--text-primary);
}

.judgment-btns {
  display: flex;
  gap: 14px;
}

.judge-btn {
  flex: 1;
  padding: 18px;
  text-align: center;
  font-size: 18px;
  font-weight: 600;
  border-radius: 14px;
  cursor: pointer;
  border: 2px solid #f0ebe4;
  transition: all 0.15s;
}

.judge-btn.right.selected {
  border-color: #67c23a;
  background: #f0f9eb;
  color: #67c23a;
}

.judge-btn.wrong.selected {
  border-color: #f56c6c;
  background: #fef0f0;
  color: #f56c6c;
}

.word-bank {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.word-item {
  padding: 10px 18px;
  border: 2px solid #f0ebe4;
  border-radius: 20px;
  cursor: pointer;
  font-size: 15px;
  transition: all 0.15s;
}

.word-item:hover {
  border-color: #e6a23c;
}

.word-item.selected {
  border-color: #e6a23c;
  background: #fdf6ec;
  color: #e6a23c;
  font-weight: 600;
}

.nav-btns {
  display: flex;
  justify-content: center;
  gap: 12px;
  margin-top: 18px;
}

/* ===== 结果阶段 ===== */
.result-page {
  padding-bottom: 30px;
}

.result-header {
  text-align: center;
  padding: 24px 0;
}

.result-emoji {
  font-size: 52px;
}

.result-title {
  font-size: 26px;
  font-weight: 700;
  color: var(--text-primary);
  margin: 8px 0 18px;
}

.circle-inner {
  line-height: 1.3;
}

.circle-num {
  font-size: 20px;
  font-weight: 700;
  color: var(--text-primary);
}

.circle-label {
  font-size: 12px;
  color: var(--text-secondary);
}

.result-desc {
  margin: 18px 0 0;
  color: var(--text-secondary);
  font-size: 15px;
}

.block-title {
  font-size: 17px;
  color: var(--text-primary);
  margin: 20px 0 12px;
}

.section-stats {
  background: var(--bg-primary);
  border-radius: 14px;
  padding: 16px;
}

.section-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 0;
}

.section-name {
  width: 40%;
  font-size: 14px;
  color: var(--text-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.section-bar {
  flex: 1;
}

.answer-review {
  margin-top: 6px;
}

.review-item {
  background: var(--bg-primary);
  border-radius: 12px;
  padding: 14px;
  margin-bottom: 10px;
  border-left: 4px solid #67c23a;
}

.review-item.wrong {
  border-left-color: #f56c6c;
}

.review-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}

.review-index {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: #f4f4f5;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 700;
  color: var(--text-secondary);
}

.review-status {
  font-size: 13px;
  font-weight: 600;
}

.review-item.correct .review-status {
  color: #67c23a;
}

.review-item.wrong .review-status {
  color: #f56c6c;
}

.review-question {
  font-size: 15px;
  color: var(--text-primary);
  line-height: 1.6;
}

.review-answers {
  margin-top: 6px;
  font-size: 14px;
  color: var(--text-secondary);
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
}

.ans-ok {
  color: #67c23a;
}

.ans-bad {
  color: #f56c6c;
}

.review-analysis {
  margin-top: 8px;
  padding: 8px 12px;
  background: #fdf6ec;
  border-radius: 8px;
  font-size: 13px;
  color: #7a6a52;
  line-height: 1.6;
}

.result-actions {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 24px;
}
</style>
