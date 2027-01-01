<template>
  <div class="park-quiz">
    <div class="quiz-header">
      <div class="header-title">小练习 · {{ unitTitle }}</div>
    </div>

    <div v-if="loading" class="loading-wrap">
      <el-skeleton :rows="5" animated />
    </div>

    <!-- 答题中 -->
    <template v-else-if="!result">
      <div class="progress-tip">第 {{ current + 1 }} / {{ questions.length }} 题</div>
      <div class="progress-bar">
        <div class="progress-fill" :style="{ width: ((current + 1) / questions.length) * 100 + '%' }"></div>
      </div>

      <div class="question-card">
        <div class="q-type">{{ typeLabel(currentQuestion?.question_type) }}</div>
        <div class="q-text">{{ currentQuestion?.content.text }}</div>

        <!-- 选择题 -->
        <div
          v-if="currentQuestion?.question_type === 'choice'"
          class="options"
          :class="{ 'qj-lock': locked }"
        >
          <div
            v-for="(opt, i) in currentQuestion!.content.options"
            :key="i"
            class="option"
            :data-opt="String.fromCharCode(65 + i)"
            :class="optCls(String.fromCharCode(65 + i))"
            @click="choose(String.fromCharCode(65 + i), $event)"
          >
            <span class="opt-key">{{ String.fromCharCode(65 + i) }}</span>
            <span class="opt-text">{{ opt }}</span>
          </div>
        </div>

        <!-- 判断题 -->
        <div v-else-if="currentQuestion?.question_type === 'judgment'" class="options two" :class="{ 'qj-lock': locked }">
          <div
            class="option"
            data-opt="对"
            :class="optCls('对')"
            @click="choose('对', $event)"
          ><span class="opt-key">✓</span><span class="opt-text">对</span></div>
          <div
            class="option"
            data-opt="错"
            :class="optCls('错')"
            @click="choose('错', $event)"
          ><span class="opt-key">✗</span><span class="opt-text">错</span></div>
        </div>

        <!-- 填空题 -->
        <div v-else class="fill-block">
          <div v-if="wordBank.length" class="word-bank" :class="{ 'qj-lock': locked }">
            <div
              v-for="(w, i) in wordBank"
              :key="i"
              class="word-chip"
              :data-opt="w"
              :class="optCls(w)"
              @click="choose(w, $event)"
            >{{ w }}</div>
          </div>
          <el-input
            v-model="fillInput"
            class="fill-input"
            placeholder="输入你的答案"
            size="large"
            :disabled="locked"
            @keyup.enter="primaryAction"
          />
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

      <div class="bottom-bar">
        <button v-if="current > 0" class="prev-btn" @click="goPrev">上一题</button>
        <button
          v-if="!locked"
          class="confirm-btn"
          :disabled="!canConfirm || checking"
          @click="primaryAction"
        >{{ checking ? '判分中…' : canConfirm ? '确认本题' : '请先选答案' }}</button>
        <button
          v-else-if="current < questions.length - 1"
          class="next-btn"
          @click="goNext"
        >下一题</button>
        <button
          v-else
          class="submit-btn"
          :disabled="submitting"
          @click="submit"
        >提交答案</button>
      </div>
    </template>

    <!-- 结果 -->
    <template v-else>
      <div class="result-card">
        <div class="result-score">{{ result.accuracy }}<span class="percent">分</span></div>
        <div class="result-text">
          {{ result.correct_count }} / {{ result.total_count }} 题正确
          <span class="emoji">{{ result.accuracy >= 80 ? '出色' : result.accuracy >= 60 ? '不错' : '加油' }}</span>
        </div>
        <div class="result-btns">
          <button class="again-btn" @click="retry">再练一次</button>
          <button class="back-btn2" @click="router.push(`/student/park/unit/${unitId}`)">返回学习</button>
        </div>
      </div>

      <div class="detail-list">
        <div
          v-for="(d, i) in result.details"
          :key="i"
          class="detail-item"
          :class="{ wrong: !d.is_correct }"
        >
          <div class="detail-head">
            <span class="flag">{{ d.is_correct ? '✓' : '✗' }}</span>
            <span class="detail-q">{{ d.question_text }}</span>
          </div>
          <div class="detail-answers">
            <div>你的答案：<b>{{ d.student_answer || '未作答' }}</b></div>
            <div v-if="!d.is_correct">正确答案：<b class="right">{{ d.correct_answer }}</b></div>
          </div>
          <div v-if="d.analysis" class="detail-analysis">{{ d.analysis }}</div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { parkApi, ParkQuestion, QuizDetailItem } from '@/api/park'
import type { AnswerCheckResult } from '@/api/answerCheck'
import { isCorrectKey, useAnswerFeedback } from '@/composables/useAnswerFeedback'
import { registerPageBack, unregisterPageBack } from '@/composables/usePageBack'

const route = useRoute()
const router = useRouter()
const unitId = route.params.id as string

const unitTitle = ref('')
const questions = ref<ParkQuestion[]>([])
const current = ref(0)
const answers = ref<Record<string, string>>({})
const fillInput = ref('')
const loading = ref(true)
const submitting = ref(false)
const result = ref<{ accuracy: number; correct_count: number; total_count: number; details: QuizDetailItem[] } | null>(null)

const currentQuestion = computed(() => questions.value[current.value])
const wordBank = computed(() => currentQuestion.value?.content.word_bank || [])

// ===== 逐题即时判分（答题反馈层 P2）=====
const fb = useAnswerFeedback()
const checking = ref(false)
/** 判分接口挂了的那道题：不再强求出反馈，直接放行，最终 submit 仍会判分 */
const checkSkipped = ref<Record<string, boolean>>({})
/** 反馈特效锚点：点击选项时同步取走，不能等到 await 之后再读 e.currentTarget */
let pickedEl: HTMLElement | null = null

const currentJudge = computed<AnswerCheckResult | null>(() => {
  const q = currentQuestion.value
  return q ? fb.judged.value[q.id] || null : null
})
/** 本题已判分（或判分失败已放行）→ 锁题，不允许改答案 */
const locked = computed(() => {
  const q = currentQuestion.value
  if (!q) return false
  return !!fb.judged.value[q.id] || !!checkSkipped.value[q.id]
})
const hasInput = computed(() => !!fillInput.value.trim())
const canConfirm = computed(() => {
  const q = currentQuestion.value
  if (!q) return false
  return !!answers.value[q.id] || (q.question_type === 'fill_blank' && hasInput.value)
})

/** 选项状态类：未判分只看选中，判分后叠加对错与正确答案 */
function optCls(key: string) {
  const q = currentQuestion.value
  if (!q) return {}
  const picked = answers.value[q.id] === key
  const j = fb.judged.value[q.id]
  if (!j) return { active: picked }
  return {
    active: picked,
    'qj-right': picked && !!j.is_correct,
    'qj-wrong': picked && !j.is_correct,
    'qj-reveal': !j.is_correct && isCorrectKey(j.correct_answer, key),
  }
}

const TYPE_LABELS: Record<string, string> = {
  choice: '单选题',
  judgment: '判断题',
  fill_blank: '填空题',
}
function typeLabel(t?: string): string {
  return TYPE_LABELS[t || ''] || '题目'
}

function choose(key: string, e?: MouseEvent) {
  const q = currentQuestion.value
  if (!q || locked.value) return
  answers.value[q.id] = key
  pickedEl = (e?.currentTarget as HTMLElement) || null
}

/** 确认本题：先落答案（填空题取输入框内容），再调单题判分接口出反馈 */
async function confirmQuestion() {
  const q = currentQuestion.value
  if (!q || locked.value || checking.value) return
  let val = answers.value[q.id] || ''
  if (!val && hasInput.value) {
    val = fillInput.value.trim()
    answers.value[q.id] = val
    fillInput.value = ''
  }
  if (!val) return
  checking.value = true
  const res = await fb.checkAndJudge(q.id, val, { anchor: pickedEl })
  checking.value = false
  if (res === null) checkSkipped.value[q.id] = true
}

function goNext() {
  pickedEl = null
  fillInput.value = ''
  if (current.value < questions.value.length - 1) current.value += 1
}

function goPrev() {
  pickedEl = null
  fillInput.value = ''
  if (current.value > 0) current.value -= 1
}

/** 底部主按钮：未判分先确认本题，已判分则进入下一题 */
function primaryAction() {
  if (!locked.value) {
    confirmQuestion()
  } else {
    goNext()
  }
}

async function submit() {
  if (submitting.value) return
  submitting.value = true
  try {
    const payload = questions.value.map(q => ({
      question_id: q.id,
      answer: answers.value[q.id] || '',
    }))
    const res = await parkApi.submitUnitQuiz(unitId, payload)
    result.value = res
    // 结算：过关放彩纸 + 庆祝音，未过关给挫败音
    fb.finish(res.accuracy >= 60)
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '提交失败，请重试')
  } finally {
    submitting.value = false
  }
}

function retry() {
  result.value = null
  current.value = 0
  answers.value = {}
  checkSkipped.value = {}
  pickedEl = null
  fillInput.value = ''
  fb.reset()
  load()
}

async function load() {
  loading.value = true
  try {
    const res = await parkApi.createUnitQuiz(unitId, 5)
    unitTitle.value = res.unit_title
    questions.value = res.questions
    checkSkipped.value = {}
    fb.reset()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '生成练习失败')
  } finally {
    loading.value = false
  }
}

/** 逐级后退：单元练习 → 单元学习页 */
function handleBack(): boolean {
  router.push(`/student/park/unit/${unitId}`)
  return true
}

onMounted(() => {
  registerPageBack(handleBack)
  load()
})
onUnmounted(() => unregisterPageBack(handleBack))
</script>

<style scoped>
.park-quiz {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-bottom: 90px;
}

.quiz-header {
  display: flex;
  align-items: center;
  gap: 10px;
}
.header-title {
  font-size: 17px;
  font-weight: 700;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.progress-tip {
  font-size: 13px;
  color: var(--text-tertiary);
}
.progress-bar {
  height: 8px;
  background: var(--bg-secondary);
  border-radius: 4px;
  overflow: hidden;
}
.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #67c23a, #95d465);
  border-radius: 4px;
  transition: width 0.3s;
}

.question-card {
  background: var(--bg-primary);
  border-radius: 16px;
  padding: 18px;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.05);
}
.q-type {
  display: inline-block;
  font-size: 12px;
  color: var(--color-primary);
  background: #ecf5ff;
  border-radius: 8px;
  padding: 2px 8px;
  margin-bottom: 10px;
}
.q-text {
  font-size: 17px;
  line-height: 1.7;
  color: var(--text-primary);
  font-weight: 600;
}

.options {
  margin-top: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.options.two {
  flex-direction: row;
}
.options.two .option {
  flex: 1;
}
.option {
  display: flex;
  align-items: center;
  gap: 10px;
  border: 2px solid #e8e8e8;
  border-radius: 12px;
  padding: 12px;
  cursor: pointer;
  transition: all 0.15s;
}
.option.active {
  border-color: var(--color-primary);
  background: #ecf5ff;
}
.opt-key {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: var(--bg-secondary);
  color: var(--text-secondary);
  font-size: 13px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.option.active .opt-key {
  background: var(--color-primary);
  color: #fff;
}
.opt-text {
  font-size: 15px;
  color: var(--text-primary);
}

.fill-block {
  margin-top: 14px;
}
.word-bank {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}
.word-chip {
  border: 2px solid #e8e8e8;
  border-radius: 16px;
  padding: 6px 14px;
  font-size: 15px;
  cursor: pointer;
}
.word-chip.active {
  border-color: var(--color-primary);
  background: #ecf5ff;
  color: var(--color-primary);
}
.fill-input {
  max-width: 260px;
}

.bottom-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  padding: 12px 16px calc(12px + env(safe-area-inset-bottom));
  background: var(--bg-primary);
  box-shadow: 0 -2px 10px rgba(0, 0, 0, 0.06);
  display: flex;
  gap: 10px;
}
.next-btn,
.submit-btn,
.confirm-btn {
  flex: 1;
  border: none;
  background: linear-gradient(135deg, #67c23a, #95d465);
  color: #fff;
  font-size: 16px;
  font-weight: 700;
  border-radius: 24px;
  padding: 12px;
  cursor: pointer;
}
/* 确认本题：用主题色和「下一题/提交」区分开 */
.confirm-btn {
  background: linear-gradient(135deg, var(--color-primary), var(--color-primary-light));
}
.next-btn:disabled,
.submit-btn:disabled,
.confirm-btn:disabled {
  opacity: 0.5;
}
.prev-btn {
  border: 1px solid var(--border-light);
  background: var(--bg-primary);
  color: var(--text-secondary);
  font-size: 14px;
  border-radius: 24px;
  padding: 12px 18px;
  cursor: pointer;
}

/* 结果 */
.result-card {
  background: var(--bg-primary);
  border-radius: 16px;
  padding: 24px;
  text-align: center;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.05);
}
.result-score {
  font-size: 52px;
  font-weight: 800;
  color: #ff9a56;
}
.result-score .percent {
  font-size: 18px;
  font-weight: 400;
  color: var(--text-tertiary);
  margin-left: 2px;
}
.result-text {
  margin-top: 4px;
  font-size: 15px;
  color: var(--text-secondary);
}
.result-text .emoji {
  margin-left: 4px;
}
.result-btns {
  margin-top: 16px;
  display: flex;
  gap: 10px;
  justify-content: center;
}
.again-btn {
  border: none;
  background: linear-gradient(135deg, var(--color-primary), #79bbff);
  color: #fff;
  border-radius: 20px;
  padding: 10px 22px;
  cursor: pointer;
  font-size: 14px;
}
.back-btn2 {
  border: 1.5px solid var(--border-dark);
  background: var(--bg-tertiary);
  color: var(--text-primary);
  border-radius: 20px;
  padding: 12px 24px;
  cursor: pointer;
  font-size: 15px;
  font-weight: 600;
}

.detail-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.detail-item {
  background: var(--bg-primary);
  border-radius: 14px;
  padding: 14px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
  border-left: 4px solid #67c23a;
}
.detail-item.wrong {
  border-left-color: #f56c6c;
}
.detail-head {
  display: flex;
  gap: 8px;
  align-items: flex-start;
}
.flag {
  color: #67c23a;
  font-weight: 800;
  flex-shrink: 0;
}
.wrong .flag {
  color: #f56c6c;
}
.detail-q {
  font-size: 14px;
  color: var(--text-primary);
  line-height: 1.6;
}
.detail-answers {
  margin-top: 8px;
  font-size: 13px;
  color: #888;
  line-height: 1.8;
}
.detail-answers b {
  color: #f56c6c;
}
.detail-answers b.right {
  color: #67c23a;
}
.detail-analysis {
  margin-top: 8px;
  font-size: 13px;
  color: var(--text-secondary);
  background: #f8f9fb;
  border-radius: 8px;
  padding: 8px 10px;
  line-height: 1.7;
}

.loading-wrap {
  padding: 16px;
}
</style>
