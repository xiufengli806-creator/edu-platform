<template>
  <div class="pinyin-quiz-page" v-loading="loading">
    <!-- 开始页面 -->
    <div v-if="phase === 'start'" class="start-card">
      <div class="start-icon">拼</div>
      <h2 class="start-title">拼音闯关</h2>
      <p class="start-desc">看汉字，选正确的拼音</p>

      <div class="settings">
        <div class="setting-item">
          <label>题目数量</label>
          <div class="count-options">
            <div
              v-for="opt in countOptions"
              :key="opt"
              class="count-option"
              :class="{ selected: questionCount === opt }"
              @click="questionCount = opt"
            >{{ opt }}题</div>
          </div>
        </div>

        <div class="setting-item">
          <label>年级范围</label>
          <div class="grade-options">
            <div
              v-for="g in gradeOptions"
              :key="g.value"
              class="grade-option"
              :class="{ selected: selectedGrade === g.value }"
              @click="selectedGrade = g.value"
            >{{ g.label }}</div>
          </div>
        </div>
      </div>

      <button class="start-btn" @click="startQuiz" :disabled="loading">
        开始闯关
      </button>
    </div>

    <!-- 答题中 -->
    <div v-else-if="phase === 'quiz'" class="quiz-area">
      <!-- 进度条 -->
      <div class="quiz-progress">
        <div class="progress-info">
          <span>第 {{ currentIndex + 1 }} / {{ questions.length }} 题</span>
          <span class="score">✓ {{ correctCount }} ✗ {{ wrongCount }}</span>
        </div>
        <el-progress
          :percentage="progressPercent"
          :stroke-width="8"
          :show-text="false"
          color="#67c23a"
        />
      </div>

      <!-- 题目卡片 -->
      <div class="question-card" v-if="currentQuestion">
        <div class="char-display">{{ currentQuestion.character }}</div>
        <div class="question-hint">选择正确的拼音</div>

        <!-- 选项 -->
        <div class="options-grid">
          <button
            v-for="(option, idx) in currentQuestion.options"
            :key="idx"
            class="option-btn"
            :class="{
              selected: selectedAnswer === idx,
              correct: answered && idx === currentQuestion.answer_index,
              wrong: answered && selectedAnswer === idx && idx !== currentQuestion.answer_index,
            }"
            @click="selectAnswer(idx)"
            :disabled="answered"
          >
            {{ option }}
          </button>
        </div>

        <!-- 反馈 -->
        <div v-if="answered" class="feedback" :class="isCorrect ? 'correct' : 'wrong'">
          <div class="feedback-icon">{{ isCorrect ? '✓' : '✗' }}</div>
          <div class="feedback-text">
            <template v-if="isCorrect">回答正确！</template>
            <template v-else>
              正确答案是：<strong>{{ currentQuestion.correct_pinyin }}</strong>
            </template>
          </div>
          <!-- 字的详情 -->
          <div class="char-detail" v-if="charDetail">
            <div class="detail-words" v-if="charDetail.words?.length">
              <span v-for="(w, i) in charDetail.words" :key="i" class="detail-word">{{ w }}</span>
            </div>
            <div class="detail-sentence" v-if="charDetail.example_sentence">
              {{ charDetail.example_sentence }}
            </div>
          </div>
          <button class="next-btn" @click="nextQuestion">
            {{ isLast ? '查看结果' : '下一题 →' }}
          </button>
        </div>
      </div>
    </div>

    <!-- 结果页 -->
    <div v-else-if="phase === 'result'" class="result-card">
      <div class="result-icon">{{ accuracy >= 0.8 ? '出色' : accuracy >= 0.6 ? '不错' : '加油' }}</div>
      <h2 class="result-title">闯关完成！</h2>

      <div class="result-stats">
        <div class="stat-item">
          <div class="stat-value">{{ correctCount }}</div>
          <div class="stat-label">答对</div>
        </div>
        <div class="stat-item">
          <div class="stat-value">{{ questions.length }}</div>
          <div class="stat-label">总题数</div>
        </div>
        <div class="stat-item">
          <div class="stat-value">{{ (accuracy * 100).toFixed(0) }}%</div>
          <div class="stat-label">正确率</div>
        </div>
      </div>

      <div class="result-message">{{ resultMessage }}</div>

      <div class="result-actions">
        <button class="retry-btn" @click="restart">再来一次</button>
        <button class="back-btn" @click="router.push('/student/literacy')">返回</button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { pinyinQuizApi, type PinyinQuizQuestion, type QuizAnswer } from '@/api/pinyinQuiz'
import request from '@/utils/request'

interface CharDetail {
  words: string[]
  example_sentence: string | null
}

const router = useRouter()

// 阶段控制
type Phase = 'start' | 'quiz' | 'result'
const phase = ref<Phase>('start')
const loading = ref(false)

// 设置
const questionCount = ref(10)
const selectedGrade = ref<number | undefined>(undefined)
const countOptions = [5, 10, 15, 20]
const gradeOptions = [
  { label: '全部', value: undefined },
  { label: '一年级', value: 1 },
  { label: '二年级', value: 2 },
  { label: '三年级', value: 3 },
]

// 答题状态
const questions = ref<PinyinQuizQuestion[]>([])
const currentIndex = ref(0)
const selectedAnswer = ref<number | null>(null)
const answered = ref(false)
const correctCount = ref(0)
const wrongCount = ref(0)
const answers = ref<QuizAnswer[]>([])
const charDetail = ref<CharDetail | null>(null)

// 计算属性
const currentQuestion = computed(() => questions.value[currentIndex.value])
const progressPercent = computed(() =>
  questions.value.length ? Math.round((currentIndex.value / questions.value.length) * 100) : 0
)
const isCorrect = computed(() =>
  selectedAnswer.value === currentQuestion.value?.answer_index
)
const isLast = computed(() => currentIndex.value === questions.value.length - 1)
const accuracy = computed(() =>
  questions.value.length ? correctCount.value / questions.value.length : 0
)
const resultMessage = computed(() => {
  const acc = accuracy.value
  if (acc >= 0.9) return '太棒了！拼音掌握得很好！'
  if (acc >= 0.8) return '不错哦！继续加油！'
  if (acc >= 0.6) return '还可以，多练习会更好！'
  return '还需要多练习，加油！'
})

// 开始游戏
async function startQuiz() {
  loading.value = true
  try {
    const data = await pinyinQuizApi.getQuestions({
      grade: selectedGrade.value,
      count: questionCount.value,
    })
    questions.value = data.questions
    if (questions.value.length === 0) {
      ElMessage.warning('没有足够的题目，请调整年级或题目数量')
      return
    }
    phase.value = 'quiz'
    currentIndex.value = 0
    correctCount.value = 0
    wrongCount.value = 0
    answers.value = []
  } catch (e: any) {
    ElMessage.error(e?.message || '加载题目失败')
  } finally {
    loading.value = false
  }
}

// 选择答案
async function selectAnswer(idx: number) {
  if (answered.value) return
  selectedAnswer.value = idx
  answered.value = true

  const correct = idx === currentQuestion.value.answer_index
  if (correct) {
    correctCount.value++
  } else {
    wrongCount.value++
  }

  answers.value.push({
    character: currentQuestion.value.character,
    selected_index: idx,
    correct,
  })

  // 获取字的详情
  if (currentQuestion.value.words) {
    charDetail.value = {
      words: currentQuestion.value.words || [],
      example_sentence: currentQuestion.value.example_sentence || null,
    }
  } else {
    // 从后端获取详情
    try {
      const res = await request.get('/api/v1/characters/pinyin-quiz-detail', {
        params: { character: currentQuestion.value.character }
      })
      charDetail.value = res.data
    } catch {
      charDetail.value = null
    }
  }
}

// 下一题
function nextQuestion() {
  if (isLast.value) {
    finishQuiz()
  } else {
    currentIndex.value++
    selectedAnswer.value = null
    answered.value = false
    charDetail.value = null
  }
}

// 完成游戏
async function finishQuiz() {
  try {
    await pinyinQuizApi.submitAnswers(answers.value)
  } catch (e) {
    console.warn('提交答案失败:', e)
  }
  phase.value = 'result'
}

// 重新开始
function restart() {
  phase.value = 'start'
  questions.value = []
  currentIndex.value = 0
  selectedAnswer.value = null
  answered.value = false
  correctCount.value = 0
  wrongCount.value = 0
  answers.value = []
}
</script>

<style scoped>
.pinyin-quiz-page {
  max-width: 500px;
  margin: 0 auto;
  padding: 20px;
  min-height: 80vh;
}

/* ============ 开始页 ============ */
.start-card {
  background: var(--bg-primary);
  border-radius: 20px;
  padding: 40px 24px;
  text-align: center;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.06);
}

.start-icon {
  width: 56px; height: 56px; margin: 0 auto 16px;
  border-radius: var(--radius-md);
  display: flex; align-items: center; justify-content: center;
  font-size: 22px; font-weight: 700;
  color: var(--text-inverse); background: var(--color-primary);
}

.start-title {
  font-size: 28px;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0 0 8px;
}

.start-desc {
  font-size: 15px;
  color: var(--text-tertiary);
  margin: 0 0 32px;
}

.settings {
  text-align: left;
  margin-bottom: 32px;
}

.setting-item {
  margin-bottom: 24px;
}

.setting-item label {
  display: block;
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 12px;
}

.count-options,
.grade-options {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.count-option,
.grade-option {
  padding: 10px 20px;
  border-radius: 12px;
  background: #f5f5f5;
  font-size: 14px;
  cursor: pointer;
  transition: all 0.2s;
  border: 2px solid transparent;
}

.count-option:hover,
.grade-option:hover {
  background: #ecf5ff;
}

.count-option.selected,
.grade-option.selected {
  background: var(--color-primary);
  color: white;
  border-color: var(--color-primary);
}

.start-btn {
  width: 100%;
  padding: 16px;
  border-radius: 16px;
  background: linear-gradient(135deg, var(--color-primary), #67c23a);
  color: white;
  font-size: 18px;
  font-weight: 700;
  border: none;
  cursor: pointer;
  transition: all 0.3s;
}

.start-btn:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(64, 158, 255, 0.3);
}

.start-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* ============ 答题区 ============ */
.quiz-area {
  background: var(--bg-primary);
  border-radius: 20px;
  padding: 24px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.06);
}

.quiz-progress {
  margin-bottom: 24px;
}

.progress-info {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
  font-size: 14px;
  color: var(--text-secondary);
}

.score {
  font-weight: 600;
}

.question-card {
  text-align: center;
}

.char-display {
  font-size: 80px;
  font-weight: 800;
  color: var(--text-primary);
  margin: 20px 0;
  line-height: 1;
}

.question-hint {
  font-size: 15px;
  color: var(--text-tertiary);
  margin-bottom: 24px;
}

.options-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin-bottom: 24px;
}

.option-btn {
  padding: 16px;
  border-radius: 12px;
  background: #f5f5f5;
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary);
  border: 3px solid transparent;
  cursor: pointer;
  transition: all 0.2s;
}

.option-btn:hover:not(:disabled) {
  background: #ecf5ff;
  border-color: var(--color-primary);
}

.option-btn.selected {
  background: #ecf5ff;
  border-color: var(--color-primary);
}

.option-btn.correct {
  background: #f0f9eb;
  border-color: #67c23a;
  color: #67c23a;
}

.option-btn.wrong {
  background: #fef0f0;
  border-color: #f56c6c;
  color: #f56c6c;
}

.option-btn:disabled {
  cursor: not-allowed;
}

.feedback {
  padding: 20px;
  border-radius: 16px;
  text-align: center;
}

.feedback.correct {
  background: #f0f9eb;
}

.feedback.wrong {
  background: #fef0f0;
}

.feedback-icon {
  font-size: 48px;
  font-weight: 800;
  margin-bottom: 8px;
}

.feedback.correct .feedback-icon {
  color: #67c23a;
}

.feedback.wrong .feedback-icon {
  color: #f56c6c;
}

.feedback-text {
  font-size: 16px;
  color: var(--text-primary);
  margin-bottom: 16px;
}

.next-btn {
  padding: 12px 32px;
  border-radius: 12px;
  background: var(--color-primary);
  color: white;
  font-size: 15px;
  font-weight: 600;
  border: none;
  cursor: pointer;
  transition: all 0.2s;
}

.next-btn:hover {
  background: #66b1ff;
}

/* 字的详情 */
.char-detail {
  margin: 8px 0;
  padding: 8px 12px;
  background: rgba(255,255,255,0.6);
  border-radius: 8px;
}
.detail-words {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  justify-content: center;
  margin-bottom: 4px;
}
.detail-word {
  font-size: 15px;
  font-weight: 500;
  color: var(--text-primary);
  background: var(--bg-secondary);
  padding: 2px 10px;
  border-radius: 6px;
}
.detail-sentence {
  font-size: 13px;
  color: #555;
  line-height: 1.5;
  text-align: center;
}

/* ============ 结果页 ============ */
.result-card {
  background: var(--bg-primary);
  border-radius: 20px;
  padding: 40px 24px;
  text-align: center;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.06);
}

.result-icon {
  font-size: 20px; font-weight: 700; color: var(--color-primary); margin-bottom: 16px;
}

.result-title {
  font-size: 28px;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0 0 24px;
}

.result-stats {
  display: flex;
  justify-content: center;
  gap: 40px;
  margin-bottom: 24px;
}

.stat-item {
  text-align: center;
}

.stat-value {
  font-size: 36px;
  font-weight: 800;
  color: var(--color-primary);
}

.stat-label {
  font-size: 13px;
  color: var(--text-tertiary);
  margin-top: 4px;
}

.result-message {
  font-size: 16px;
  color: var(--text-secondary);
  margin-bottom: 32px;
}

.result-actions {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.retry-btn,
.back-btn {
  padding: 14px;
  border-radius: 12px;
  font-size: 16px;
  font-weight: 600;
  border: none;
  cursor: pointer;
  transition: all 0.2s;
}

.retry-btn {
  background: var(--color-primary);
  color: white;
}

.retry-btn:hover {
  background: #66b1ff;
}

.back-btn {
  background: var(--bg-tertiary);
  color: var(--text-primary);
  border: 1.5px solid var(--border-dark) !important;
}

.back-btn:hover {
  background: color-mix(in srgb, var(--color-primary) 14%, var(--bg-primary));
}

@media (max-width: 480px) {
  .char-display {
    font-size: 60px;
  }

  .option-btn {
    padding: 14px;
    font-size: 14px;
  }
}
</style>
