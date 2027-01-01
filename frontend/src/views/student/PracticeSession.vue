<template>
  <div class="practice-session" v-loading="loading">
    <template v-if="questions.length > 0 && currentQuestion">
      <!-- 顶部进度 -->
      <div class="progress-header">
        <el-button text aria-label="退出练习" @click="confirmExit">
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

      <!-- 题目卡片 -->
      <div class="question-card">
        <div class="question-type-tag">
          <el-tag size="small" type="info">{{ questionTypeLabel }}</el-tag>
          <el-tag size="small" effect="plain">{{ kpNames }}</el-tag>
        </div>
        <div class="question-text" v-html="questionTextHtml"></div>

        <!-- 选择题选项 -->
        <div
          v-if="currentQuestion.question_type === 'choice'"
          class="options-list"
          :class="{ 'qj-lock': locked }"
          role="radiogroup"
          aria-label="选项"
        >
          <div
            v-for="(opt, idx) in currentQuestion.content.options || []"
            :key="idx"
            class="option-item"
            :data-opt="optionLetter(opt, idx)"
            :class="optCls(optionLetter(opt, idx))"
            role="radio"
            :aria-checked="answers[currentQuestion.id] === optionLetter(opt, idx)"
            :tabindex="locked ? -1 : 0"
            @click="selectAnswer(optionLetter(opt, idx), $event)"
            @keydown.enter.prevent="selectAnswer(optionLetter(opt, idx))"
            @keydown.space.prevent="selectAnswer(optionLetter(opt, idx))"
          >
            <span class="option-letter">{{ optionLetter(opt, idx) }}</span>
            <span class="option-text">{{ optionText(opt) }}</span>
          </div>
        </div>

        <!-- 填空题：词库选择 或 手动输入 -->
        <div v-else-if="currentQuestion.question_type === 'fill_blank'" class="fill-blank-area">
          <!-- 有词库时：点击选择 -->
          <template v-if="fillBlankWords.length > 0">
            <div class="word-bank" :class="{ 'qj-lock': locked }">
              <div
                v-for="(word, idx) in fillBlankWords"
                :key="idx"
                class="word-chip"
                :data-opt="word"
                :class="{ ...optCls(word), used: isWordUsed(word) }"
                role="button"
                :aria-pressed="answers[currentQuestion.id] === word"
                :tabindex="locked ? -1 : 0"
                @click="selectFillBlankWord(word, $event)"
                @keydown.enter.prevent="selectFillBlankWord(word)"
                @keydown.space.prevent="selectFillBlankWord(word)"
              >
                {{ word }}
              </div>
            </div>
            <div v-if="answers[currentQuestion.id]" class="fill-answer-display">
              已选：<strong>{{ answers[currentQuestion.id] }}</strong>
              <el-button v-if="!locked" text size="small" @click="clearFillBlank">清除</el-button>
            </div>
          </template>
          <!-- 无词库时：手动输入 -->
          <template v-else>
            <div class="fill-input-area">
              <el-input
                v-model="fillBlankInput"
                placeholder="请输入答案"
                clearable
                :disabled="locked"
                @input="onFillBlankInput"
                @keyup.enter="primaryAction"
                class="fill-input"
              />
              <div class="fill-hint">在横线上填写正确的单词或短语</div>
            </div>
          </template>
        </div>

        <!-- 判断题 -->
        <div v-else class="judgment-buttons" :class="{ 'qj-lock': locked }" role="radiogroup" aria-label="判断">
          <div
            class="judgment-btn correct"
            data-opt="对"
            :class="optCls('对')"
            role="radio"
            :aria-checked="answers[currentQuestion.id] === '对'"
            :tabindex="locked ? -1 : 0"
            @click="selectAnswer('对', $event)"
            @keydown.enter.prevent="selectAnswer('对')"
            @keydown.space.prevent="selectAnswer('对')"
          >✓ 对</div>
          <div
            class="judgment-btn wrong"
            data-opt="错"
            :class="optCls('错')"
            role="radio"
            :aria-checked="answers[currentQuestion.id] === '错'"
            :tabindex="locked ? -1 : 0"
            @click="selectAnswer('错', $event)"
            @keydown.enter.prevent="selectAnswer('错')"
            @keydown.space.prevent="selectAnswer('错')"
          >✗ 错</div>
        </div>

        <!-- 逐题判分反馈 -->
        <div v-if="currentJudge" class="qj-fb" :class="currentJudge.is_correct ? 'ok' : 'no'">
          <span class="qj-fb-head">{{ currentJudge.is_correct ? '✓ 答对了' : '✗ 答错了' }}</span>
          <span v-if="!currentJudge.is_correct && currentJudge.correct_answer" class="qj-fb-ans">
            正确答案：<b>{{ currentJudge.correct_answer }}</b>
          </span>
          <span v-if="currentJudge.explanation" class="qj-fb-explain">{{ currentJudge.explanation }}</span>
        </div>

        <!-- 自信度标记（与答题反馈层无关，判分后锁定以保留「假会/蒙对」信号） -->
        <div class="confidence-bar" :class="{ locked }">
          <span class="confidence-label">这道题我：</span>
          <div class="confidence-options">
            <div
              class="confidence-btn sure"
              :class="{ active: confidences[currentQuestion.id] === 'sure' }"
              role="button"
              :aria-pressed="confidences[currentQuestion.id] === 'sure'"
              tabindex="0"
              @click="toggleConfidence('sure')"
              @keydown.enter.prevent="toggleConfidence('sure')"
              @keydown.space.prevent="toggleConfidence('sure')"
            >确定</div>
            <div
              class="confidence-btn hesitant"
              :class="{ active: confidences[currentQuestion.id] === 'hesitant' }"
              role="button"
              :aria-pressed="confidences[currentQuestion.id] === 'hesitant'"
              tabindex="0"
              @click="toggleConfidence('hesitant')"
              @keydown.enter.prevent="toggleConfidence('hesitant')"
              @keydown.space.prevent="toggleConfidence('hesitant')"
            >犹豫</div>
            <div
              class="confidence-btn unsure"
              :class="{ active: confidences[currentQuestion.id] === 'unsure' }"
              role="button"
              :aria-pressed="confidences[currentQuestion.id] === 'unsure'"
              tabindex="0"
              @click="toggleConfidence('unsure')"
              @keydown.enter.prevent="toggleConfidence('unsure')"
              @keydown.space.prevent="toggleConfidence('unsure')"
            >没底</div>
            <div
              class="confidence-btn unknown"
              :class="{ active: confidences[currentQuestion.id] === 'unknown' }"
              role="button"
              :aria-pressed="confidences[currentQuestion.id] === 'unknown'"
              tabindex="0"
              @click="toggleConfidence('unknown')"
              @keydown.enter.prevent="toggleConfidence('unknown')"
              @keydown.space.prevent="toggleConfidence('unknown')"
            >不会</div>
          </div>
        </div>
      </div>

      <!-- 底部导航 -->
      <div class="nav-bar">
        <el-button :disabled="currentIndex === 0" @click="goPrev">上一题</el-button>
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
          @click="goNext"
        >下一题</el-button>
        <el-button
          v-else
          type="success"
          :disabled="!allAnswered"
          :loading="submitting"
          @click="handleSubmit"
        >交卷并复盘</el-button>
      </div>
    </template>

    <el-empty v-else-if="!loading" description="练习不存在或已失效">
      <el-button type="primary" @click="router.push('/student/english')">返回英语乐园</el-button>
    </el-empty>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter, onBeforeRouteLeave } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Close } from '@element-plus/icons-vue'
import { getPracticeSession, submitPracticeSession } from '@/api/practice'
import type { PracticeQuestion, Confidence } from '@/api/practice'
import type { AnswerCheckResult } from '@/api/answerCheck'
import { isCorrectKey, useAnswerFeedback } from '@/composables/useAnswerFeedback'
import { playClickSound } from '@/utils/soundEffects'
import { startIdleTimer, clearIdleTimer } from '@/utils/activityTimer'

const route = useRoute()
const router = useRouter()
const sessionId = route.params.sessionId as string

const loading = ref(false)
const submitting = ref(false)
const questions = ref<PracticeQuestion[]>([])
const kpNames = ref('')
const currentIndex = ref(0)
const answers = ref<Record<string, string>>({})
const confidences = ref<Record<string, Confidence>>({})

const currentQuestion = computed(() => questions.value[currentIndex.value] || null)
const allAnswered = computed(() => questions.value.every(q => !!answers.value[q.id]))

// ===== 逐题即时判分（答题反馈层 P2）=====
const fb = useAnswerFeedback()
const checking = ref(false)
/** 判分接口异常的题不阻断流程，交卷后复盘页仍会给出对错 */
const checkSkipped = ref<Record<string, boolean>>({})
/** 反馈特效锚点：点击选项时同步取走 */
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
  if (!q) return false
  return !!answers.value[q.id] || (q.question_type === 'fill_blank' && !!fillBlankInput.value.trim())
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

// 题型标签（含选择题子形态）
const SUB_TYPE_LABELS: Record<string, string> = {
  standard: '词义选择',
  dialogue: '补全对话',
  next_sentence: '上句选下句',
  translate_zh2en: '中译英',
  translate_en2zh: '英译中',
  grammar_choice: '语法选择',
}
const questionTypeLabel = computed(() => {
  const q = currentQuestion.value
  if (!q) return ''
  if (q.question_type === 'choice') {
    const sub = q.content.sub_type
    return sub && SUB_TYPE_LABELS[sub] ? SUB_TYPE_LABELS[sub] : '选择题'
  }
  if (q.question_type === 'fill_blank') return '选词填空'
  return '判断题'
})

// 题目文本（填空题高亮 ____）
const questionTextHtml = computed(() => {
  const q = currentQuestion.value
  if (!q) return ''
  const text = q.content.text || ''
  if (q.question_type === 'fill_blank') {
    return text.replace(/_{2,}/g, '<span class="blank-slot">____</span>')
  }
  return text
})

// 填空题：选词
function selectFillBlankWord(word: string, e?: MouseEvent) {
  const q = currentQuestion.value
  if (!q || locked.value) return
  playClickSound()
  if (answers.value[q.id] === word) {
    delete answers.value[q.id]
    pickedEl = null
  } else {
    answers.value[q.id] = word
    pickedEl = (e?.currentTarget as HTMLElement) || null
  }
}

function clearFillBlank() {
  if (!currentQuestion.value) return
  delete answers.value[currentQuestion.value.id]
  fillBlankInput.value = ''
}

// 填空题手动输入
const fillBlankInput = ref('')
function onFillBlankInput(val: string) {
  if (!currentQuestion.value) return
  const trimmed = val.trim()
  if (trimmed) {
    answers.value[currentQuestion.value.id] = trimmed
  } else {
    delete answers.value[currentQuestion.value.id]
  }
}

function isWordUsed(word: string): boolean {
  if (!currentQuestion.value) return false
  return answers.value[currentQuestion.value.id] === word
}

// 填空题词库：优先 word_bank，兜底用 options
const fillBlankWords = computed(() => {
  const q = currentQuestion.value
  if (!q) return []
  if (q.content.word_bank?.length) return q.content.word_bank
  if (q.content.options?.length) return q.content.options.map(opt => opt.trim().replace(/^([A-Da-d])[.、:：]\s*/, ''))
  return []
})

// 已提交标记：提交后跳转复盘页时免确认
let submitted = false

/** 选项字母：兼容 "A. am"（取首字母）与纯文本选项（按序号生成） */
function optionLetter(opt: string, idx: number): string {
  const match = /^([A-Da-d])[.、:：]/.exec(opt.trim())
  if (match) return match[1].toUpperCase()
  return String.fromCharCode(65 + idx)
}

function optionText(opt: string): string {
  return opt.trim().replace(/^([A-Da-d])[.、:：]\s*/, '') || opt
}

function selectAnswer(answer: string, e?: MouseEvent) {
  const q = currentQuestion.value
  if (!q || locked.value) return
  playClickSound()
  answers.value[q.id] = answer
  // currentTarget 只在事件派发期间有效，必须同步取走（await 之后会变 null）
  pickedEl = (e?.currentTarget as HTMLElement) || null
}

/** 确认本题：单题判分接口 → 即时音效/特效/对错反馈，本题进不了第二次 */
async function confirmQuestion() {
  const q = currentQuestion.value
  if (!q || locked.value || checking.value) return
  let val = answers.value[q.id] || ''
  if (!val && q.question_type === 'fill_blank' && fillBlankInput.value.trim()) {
    val = fillBlankInput.value.trim()
    answers.value[q.id] = val
  }
  if (!val) return
  checking.value = true
  const res = await fb.checkAndJudge(q.id, val, { anchor: pickedEl })
  checking.value = false
  if (res === null) checkSkipped.value[q.id] = true
}

/** 底部主按钮：未判分先确认本题，已判分则进入下一题 */
function primaryAction() {
  if (!locked.value) {
    confirmQuestion()
  } else if (currentIndex.value < questions.value.length - 1) {
    goNext()
  } else {
    handleSubmit()
  }
}

function goNext() {
  pickedEl = null
  if (currentIndex.value < questions.value.length - 1) currentIndex.value += 1
}

function goPrev() {
  pickedEl = null
  if (currentIndex.value > 0) currentIndex.value -= 1
}

function toggleConfidence(level: Confidence) {
  const q = currentQuestion.value
  if (!q || locked.value) return
  const qid = q.id
  if (confidences.value[qid] === level) {
    delete confidences.value[qid]
  } else {
    confidences.value[qid] = level
  }
}

async function handleSubmit() {
  if (!allAnswered.value || submitting.value) return
  submitting.value = true
  try {
    const payload = questions.value.map(q => ({
      question_id: q.id,
      answer: answers.value[q.id],
      confidence: confidences.value[q.id] ?? null,
    }))
    await submitPracticeSession(sessionId, payload)
    submitted = true
    // 强制进入复盘页（闭环核心，无跳过选项）
    router.replace(`/student/english/practice/${sessionId}/review`)
  } catch (error: any) {
    console.error('Failed to submit practice:', error)
    ElMessage.error(error?.response?.data?.detail || '提交失败，请重试')
  } finally {
    submitting.value = false
  }
}

function confirmExit() {
  // 确认逻辑统一由路由守卫处理，硬件返回键/顶栏返回同样生效
  router.push('/student/english')
}

// 拦截所有离开路径（页内关闭、顶栏返回、Android 返回键）
onBeforeRouteLeave(async (_to, _from, next) => {
  if (submitted || questions.value.length === 0) {
    next()
    return
  }
  try {
    await ElMessageBox.confirm('还没做完，确定要退出吗？已答的题不会保存。', '退出练习', { type: 'warning' })
    next()
  } catch {
    next(false)
  }
})

async function loadSession() {
  loading.value = true
  try {
    const data = await getPracticeSession(sessionId)
    if (data.status !== 'in_progress') {
      // 已提交过的会话直接去复盘
      router.replace(`/student/english/practice/${sessionId}/review`)
      return
    }
    questions.value = data.questions
    kpNames.value = data.knowledge_points.map(kp => kp.name).join('、')
    checkSkipped.value = {}
    fb.reset()
  } catch (error) {
    console.error('Failed to load practice session:', error)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadSession()
  // 2 分钟无操作提醒
  startIdleTimer(2, () => {
    ElMessageBox.alert('还在吗？继续答题吧！', '提示', { type: 'info', confirmButtonText: '继续' })
  })
})

onUnmounted(() => {
  clearIdleTimer()
})
</script>

<style scoped>
.practice-session {
  max-width: 640px;
  margin: 0 auto;
  padding: 16px;
  min-height: 70vh;
  display: flex;
  flex-direction: column;
}

/* 顶部进度 */
.progress-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.progress-dots {
  flex: 1;
  display: flex;
  gap: 6px;
  justify-content: center;
}

.dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #e4e7ed;
  transition: all 0.2s;
}

.dot.answered {
  background: #a0cfff;
}

.dot.current {
  background: var(--color-primary);
  transform: scale(1.3);
}

.progress-text {
  font-size: 13px;
  color: var(--text-tertiary);
}

/* 题目卡片 */
.question-card {
  flex: 1;
  background: var(--bg-primary);
  border-radius: 16px;
  padding: 24px 20px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
}

.question-type-tag {
  display: flex;
  gap: 8px;
  margin-bottom: 14px;
}

.question-text {
  font-size: 19px;
  line-height: 1.7;
  color: var(--text-primary);
  margin-bottom: 24px;
  white-space: pre-wrap; /* 保留题干中的 \n 换行（多行指令/对话补全题需要） */
}

/* 选择题选项 */
.options-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.option-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 12px;
  border: 2px solid var(--border-light);
  cursor: pointer;
  transition: all 0.15s;
  user-select: none;
}

.option-item:hover {
  border-color: #a0cfff;
}

.option-item.selected {
  border-color: var(--color-primary);
  background: #ecf5ff;
}

.option-letter {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #f4f4f5;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 600;
  color: var(--text-secondary);
  flex-shrink: 0;
}

.option-item.selected .option-letter {
  background: var(--color-primary);
  color: white;
}

.option-text {
  font-size: 16px;
  color: var(--text-primary);
}

/* 判断题 */
.judgment-buttons {
  display: flex;
  gap: 16px;
  justify-content: center;
  padding: 12px 0;
}

.judgment-btn {
  width: 120px;
  padding: 18px 0;
  text-align: center;
  font-size: 20px;
  font-weight: 600;
  border-radius: 14px;
  border: 2px solid var(--border-light);
  cursor: pointer;
  transition: all 0.15s;
  user-select: none;
}

.judgment-btn.correct.selected {
  border-color: #67c23a;
  background: #f0f9eb;
  color: #67c23a;
}

.judgment-btn.wrong.selected {
  border-color: #f56c6c;
  background: #fef0f0;
  color: #f56c6c;
}

/* 自信度（与作业答题页风格一致） */
.confidence-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 24px;
  padding-top: 16px;
  border-top: 1px dashed var(--border-light);
  flex-wrap: wrap;
}

/* 判分后锁定自信度：「假会/蒙对」信号必须在看到答案之前打 */
.confidence-bar.locked {
  opacity: 0.55;
  pointer-events: none;
}

.confidence-label {
  font-size: 13px;
  color: var(--text-tertiary);
}

.confidence-options {
  display: flex;
  gap: 8px;
}

.confidence-btn {
  padding: 5px 14px;
  border-radius: 14px;
  font-size: 13px;
  cursor: pointer;
  background: #f4f4f5;
  color: var(--text-secondary);
  transition: all 0.15s;
  user-select: none;
}

.confidence-btn.sure.active {
  background: #67c23a;
  color: white;
}

.confidence-btn.hesitant.active {
  background: #f0c040;
  color: #333;
}

.confidence-btn.unsure.active {
  background: #e6a23c;
  color: white;
}

.confidence-btn.unknown.active {
  background: #f56c6c;
  color: white;
}

/* 填空题 */
.fill-blank-area {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.word-bank {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  justify-content: center;
}

.word-chip {
  padding: 10px 20px;
  border-radius: 20px;
  background: #f4f4f5;
  font-size: 16px;
  color: var(--text-primary);
  cursor: pointer;
  border: 2px solid transparent;
  transition: all 0.15s;
  user-select: none;
}

.word-chip:hover {
  background: #ecf5ff;
  border-color: #a0cfff;
}

.word-chip.selected {
  background: var(--color-primary);
  color: white;
  border-color: var(--color-primary);
}

.word-chip.used {
  opacity: 0.4;
  pointer-events: none;
}

.fill-answer-display {
  text-align: center;
  font-size: 14px;
  color: var(--text-secondary);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.fill-input-area {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 8px 0;
}

.fill-input {
  max-width: 280px;
}

.fill-hint {
  font-size: 12px;
  color: var(--text-tertiary);
}

.blank-slot {
  display: inline-block;
  min-width: 60px;
  border-bottom: 2px solid var(--color-primary);
  color: var(--color-primary);
  font-weight: 600;
  text-align: center;
}

/* 底部导航 */
.nav-bar {
  display: flex;
  justify-content: space-between;
  margin-top: 20px;
}

.nav-bar .el-button {
  min-width: 120px;
}

@media (max-width: 768px) {
  .practice-session {
    padding: 12px;
  }

  .question-text {
    font-size: 17px;
  }

  .nav-bar .el-button {
    min-height: 44px;
    flex: 1;
  }
}
</style>
