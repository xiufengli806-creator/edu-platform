<template>
  <div class="math-challenge">
    <!-- 关卡选择 -->
    <div v-if="phase === 'select'" class="level-select">
      <div class="page-header">
        <h2>数学闯关</h2>
        <p>挑战自我，层层递进！</p>
      </div>

      <div class="grade-section">
        <label>选择年级</label>
        <div class="grade-tabs">
          <button
            v-for="g in 6" :key="g"
            :class="['grade-btn', { active: grade === g }]"
            @click="grade = g"
          >{{ g }}年级</button>
        </div>
      </div>

      <div class="levels-grid">
        <div
          v-for="(level, i) in levels" :key="i"
          :class="['level-card', { locked: level.locked, cleared: level.cleared }]"
          @click="!level.locked && startLevel(i)"
        >
          <div class="level-icon">{{ level.icon }}</div>
          <div class="level-name">{{ level.name }}</div>
          <div class="level-desc">{{ level.desc }}</div>
          <div class="level-stars" v-if="level.cleared">
            <span v-for="s in 3" :key="s">{{ s <= level.stars ? '★' : '☆' }}</span>
          </div>
          <div v-if="level.locked" class="lock-icon">未解锁</div>
        </div>
      </div>
    </div>

    <!-- 闯关中 -->
    <div v-else-if="phase === 'playing'" class="playing-phase">
      <div class="play-header">
        <div class="level-info">{{ currentLevel.name }}</div>
        <div class="lives">
          <span v-for="l in lives" :key="l" class="life on">●</span>
          <span v-for="l in (3 - lives)" :key="'e'+l" class="life off">○</span>
        </div>
        <div class="q-progress">{{ currentQIndex + 1 }}/{{ levelQuestions.length }}</div>
      </div>

      <!-- 题目 -->
      <div class="question-area">
        <div class="expression">{{ currentQ.expression }}</div>
      </div>

      <!-- 答案显示（计算关：数字键盘输入） -->
      <div v-if="currentLevel.type === 'calc'" class="answer-display">
        <span class="answer-text" :class="{ shake: showShake }">{{ answer || '_' }}</span>
      </div>

      <!-- 答案输入（其他关卡） -->
      <div v-else class="answer-input">
        <input
          v-model="answer"
          class="answer-field"
          :class="{ correct: showFeedback === 'correct', wrong: showFeedback === 'wrong' }"
          placeholder="输入答案"
          @keyup.enter="checkAnswer"
          ref="answerInput"
        />
      </div>

      <div v-if="showFeedback" :class="['feedback-msg', showFeedback]">
        {{ showFeedback === 'correct' ? '正确！' : `答案是 ${currentQ.answer}` }}
      </div>

      <!-- 数字键盘（计算关，与口算天天练一致：1-9 顺序排列） -->
      <div v-if="currentLevel.type === 'calc'" class="keyboard">
        <div class="keyboard-row">
          <button class="key" @click="pressKey('1')">1</button>
          <button class="key" @click="pressKey('2')">2</button>
          <button class="key" @click="pressKey('3')">3</button>
        </div>
        <div class="keyboard-row">
          <button class="key" @click="pressKey('4')">4</button>
          <button class="key" @click="pressKey('5')">5</button>
          <button class="key" @click="pressKey('6')">6</button>
        </div>
        <div class="keyboard-row">
          <button class="key" @click="pressKey('7')">7</button>
          <button class="key" @click="pressKey('8')">8</button>
          <button class="key" @click="pressKey('9')">9</button>
        </div>
        <div class="keyboard-row">
          <button class="key" @click="pressKey('0')">0</button>
          <button class="key" @click="pressKey('.')">.</button>
          <button class="key key-del" @click="pressDelete">⌫</button>
        </div>
        <div class="keyboard-row">
          <button class="key key-negative" @click="toggleNegative">±</button>
          <button class="key key-confirm" @click="checkAnswer()" :disabled="!answer || !!showFeedback">确认</button>
        </div>
      </div>

      <div class="play-actions">
        <el-button v-if="!showFeedback && currentLevel.type !== 'calc'" type="primary" size="large" @click="checkAnswer" :disabled="!answer">
          确认
        </el-button>
        <el-button v-if="showFeedback" type="primary" size="large" @click="nextQ">
          {{ currentQIndex < levelQuestions.length - 1 ? '下一题' : '查看结果' }}
        </el-button>
      </div>
    </div>

    <!-- 闯关结果 -->
    <div v-else-if="phase === 'result'" class="result-phase">
      <div class="result-emoji">{{ levelCleared ? '通关' : '再试一次' }}</div>
      <h2>{{ levelCleared ? '闯关成功！' : '闯关失败' }}</h2>

      <div class="stars-display">
        <span v-for="s in 3" :key="s" :class="['star', { earned: s <= earnedStars }]">
          {{ s <= earnedStars ? '★' : '☆' }}
        </span>
      </div>

      <div class="result-info">
        <span>答对 {{ levelCorrect }}/{{ levelQuestions.length }} 题</span>
      </div>

      <div class="result-actions">
        <el-button type="primary" @click="phase = 'select'">返回关卡</el-button>
        <el-button v-if="levelCleared && currentLevelIndex < levels.length - 1" @click="startLevel(currentLevelIndex + 1)">
          下一关
        </el-button>
        <el-button v-if="!levelCleared" @click="startLevel(currentLevelIndex)">再试一次</el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, nextTick } from 'vue'
import request from '@/utils/request'
import { playClickSound } from '@/utils/soundEffects'
import { useAnswerFeedback } from '@/composables/useAnswerFeedback'

const fb = useAnswerFeedback()

const phase = ref<'select' | 'playing' | 'result'>('select')
const grade = ref(1)
const answer = ref('')
const showFeedback = ref<'' | 'correct' | 'wrong'>('')
const showShake = ref(false)
const isNegative = ref(false)
const lives = ref(3)
const currentLevelIndex = ref(0)
const currentQIndex = ref(0)
const levelCorrect = ref(0)
const answerInput = ref<HTMLInputElement | null>(null)

interface LevelDef {
  name: string
  desc: string
  icon: string
  locked: boolean
  cleared: boolean
  stars: number
  type: string
}

const levels = ref<LevelDef[]>([
  { name: '计算关', desc: '口算挑战', icon: '算', locked: false, cleared: false, stars: 0, type: 'calc' },
  { name: '应用关', desc: '文字应用题', icon: '用', locked: true, cleared: false, stars: 0, type: 'application' },
  { name: '图形关', desc: '图形与几何', icon: '形', locked: true, cleared: false, stars: 0, type: 'geometry' },
  { name: '综合关', desc: '混合挑战', icon: '综', locked: true, cleared: false, stars: 0, type: 'mixed' },
])

const levelQuestions = ref<any[]>([])

const currentLevel = computed(() => levels.value[currentLevelIndex.value])
const currentQ = computed(() => levelQuestions.value[currentQIndex.value] || { expression: '', answer: 0 })
const levelCleared = computed(() => levelCorrect.value >= Math.ceil(levelQuestions.value.length * 0.6))
const earnedStars = computed(() => {
  const total = levelQuestions.value.length
  const correct = levelCorrect.value
  if (correct === total) return 3
  if (correct >= total - 1) return 2
  if (correct >= total - 2) return 1
  return 0
})

async function startLevel(index: number) {
  playClickSound()
  currentLevelIndex.value = index
  currentQIndex.value = 0
  lives.value = 3
  levelCorrect.value = 0
  answer.value = ''
  showFeedback.value = ''
  isNegative.value = false

  try {
    const res = await request.post('/api/v1/math/calc/generate', {
      grade: grade.value,
      count: 8,
    })
    levelQuestions.value = res.data.questions
    phase.value = 'playing'
    if (currentLevel.value.type !== 'calc') {
      await nextTick()
      answerInput.value?.focus()
    }
  } catch (e) {
    console.error('生成题目失败', e)
  }
}

// 数字键盘输入（计算关）
function pressKey(key: string) {
  playClickSound()
  if (showFeedback.value) return
  if (answer.value.length >= 8) return
  answer.value += key
}

function pressDelete() {
  playClickSound()
  if (showFeedback.value) return
  if (answer.value.length > 0) {
    answer.value = answer.value.slice(0, -1)
    if (answer.value === '') isNegative.value = false
  }
}

function toggleNegative() {
  playClickSound()
  if (showFeedback.value) return
  isNegative.value = !isNegative.value
}

async function checkAnswer() {
  if (!answer.value) return
  playClickSound()

  let userAnswer = answer.value
  if (isNegative.value && !userAnswer.startsWith('-')) {
    userAnswer = '-' + userAnswer
  }
  const correctAnswer = String(currentQ.value.answer)
  const isCorrect = userAnswer === correctAnswer ||
    parseFloat(userAnswer) === parseFloat(correctAnswer)

  if (isCorrect) {
    showFeedback.value = 'correct'
    // 不传 anchor：本页已有自己的抖动动画（.answer-text.shake），避免两层抖动互相覆盖
    fb.correct({ silent: true })
    levelCorrect.value++
  } else {
    showFeedback.value = 'wrong'
    fb.wrong({ silent: true })
    showShake.value = true
    setTimeout(() => { showShake.value = false }, 500)
    lives.value--
    if (lives.value <= 0) {
      setTimeout(() => {
        phase.value = 'result'
      }, 1200)
      return
    }
  }
}

function nextQ() {
  playClickSound()
  showFeedback.value = ''
  answer.value = ''
  isNegative.value = false

  if (currentQIndex.value < levelQuestions.value.length - 1) {
    currentQIndex.value++
    if (currentLevel.value.type !== 'calc') {
      nextTick(() => answerInput.value?.focus())
    }
  } else {
    if (levelCleared.value) {
      // 过关：庆祝音 + 全屏彩纸
      fb.finish(true)
      levels.value[currentLevelIndex.value].cleared = true
      levels.value[currentLevelIndex.value].stars = Math.max(
        levels.value[currentLevelIndex.value].stars,
        earnedStars.value
      )
      // 解锁下一关
      if (currentLevelIndex.value < levels.value.length - 1) {
        levels.value[currentLevelIndex.value + 1].locked = false
      }
    }
    phase.value = 'result'
  }
}
</script>

<style scoped>
.math-challenge {
  max-width: 600px;
  margin: 0 auto;
  padding: 16px;
  min-height: 100vh;
}

.page-header {
  text-align: center;
  margin-bottom: 20px;
}

.page-header h2 {
  font-size: 24px;
  color: #ff9800;
  margin: 0 0 4px;
}

.page-header p {
  color: var(--text-tertiary);
  font-size: 13px;
}

.grade-section {
  margin-bottom: 20px;
}

.grade-section label {
  display: block;
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 8px;
}

.grade-tabs {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.grade-btn {
  padding: 8px 16px;
  border: 2px solid var(--border-light);
  border-radius: 8px;
  background: var(--bg-primary);
  cursor: pointer;
  font-size: 13px;
  transition: all 0.2s;
}

.grade-btn.active {
  border-color: #ff9800;
  background: #fff3e0;
  color: #e65100;
  font-weight: 600;
}

.levels-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.level-card {
  background: var(--bg-primary);
  border: 2px solid var(--border-light);
  border-radius: 16px;
  padding: 20px 16px;
  text-align: center;
  cursor: pointer;
  transition: all 0.2s;
  position: relative;
}

.level-card:hover:not(.locked) {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0,0,0,0.1);
}

.level-card.locked {
  opacity: 0.5;
  cursor: not-allowed;
}

.level-card.cleared {
  border-color: #4caf50;
  background: #f1f8e9;
}

.level-icon {
  width: 48px;
  height: 48px;
  margin: 0 auto 8px;
  border-radius: var(--radius-md);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  font-weight: 700;
  color: var(--text-inverse);
  background: var(--color-primary);
}

.level-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
}

.level-desc {
  font-size: 12px;
  color: var(--text-tertiary);
  margin-top: 4px;
}

.level-stars {
  margin-top: 8px;
  font-size: 16px;
}

.lock-icon {
  position: absolute;
  top: 8px;
  right: 8px;
  font-size: 11px;
  color: var(--text-tertiary);
  background: var(--bg-secondary);
  padding: 2px 6px;
  border-radius: 4px;
}

.lives .life.on { color: var(--el-color-danger); }
.lives .life.off { color: var(--text-tertiary); }

/* 闯关中：一屏布局 */
.playing-phase {
  height: calc(100vh - 32px);
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.play-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  flex-shrink: 0;
}

.level-info {
  font-weight: 600;
  color: #ff9800;
  font-size: 16px;
}

.lives {
  font-size: 18px;
}

.q-progress {
  font-size: 14px;
  color: var(--text-secondary);
}

.question-area {
  text-align: center;
  padding: 8px 0;
  flex-shrink: 0;
}

.expression {
  font-size: 28px;
  font-weight: bold;
  color: var(--text-primary);
  letter-spacing: 2px;
}

/* 答案显示（数字键盘模式） */
.answer-display {
  text-align: center;
  margin-bottom: 6px;
  flex-shrink: 0;
}

.answer-text {
  font-size: 24px;
  font-weight: bold;
  color: var(--color-primary);
  min-width: 60px;
  display: inline-block;
  border-bottom: 2px solid var(--color-primary);
  padding: 2px 12px;
}

.answer-text.shake {
  animation: shake 0.5s;
}

@keyframes shake {
  0%, 100% { transform: translateX(0); }
  25% { transform: translateX(-5px); }
  75% { transform: translateX(5px); }
}

.answer-input {
  margin-bottom: 12px;
  flex-shrink: 0;
}

.answer-field {
  width: 100%;
  padding: 16px;
  font-size: 24px;
  text-align: center;
  border: 3px solid var(--border-light);
  border-radius: 12px;
  outline: none;
  transition: border-color 0.2s;
}

.answer-field:focus {
  border-color: #ff9800;
}

.answer-field.correct {
  border-color: #4caf50;
  background: #e8f5e9;
}

.answer-field.wrong {
  border-color: #f44336;
  background: #fbe9e7;
}

.feedback-msg {
  text-align: center;
  padding: 6px;
  border-radius: 8px;
  margin-bottom: 4px;
  font-size: 14px;
  min-height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.feedback-msg.correct {
  background: #e8f5e9;
  color: #2e7d32;
}

.feedback-msg.wrong {
  background: #fbe9e7;
  color: #c62828;
}

/* 数字键盘（与口算天天练一致）：flex 自适应撑满剩余空间，保证一屏显示 */
.keyboard {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: auto;
  padding-top: 8px;
  min-height: 0;
}

.keyboard-row {
  flex: 1;
  display: flex;
  gap: 8px;
  min-height: 0;
}

.key {
  flex: 1;
  font-size: 20px;
  font-weight: 600;
  border: none;
  border-radius: 10px;
  background: #f5f5f5;
  cursor: pointer;
  transition: all 0.1s;
  min-height: 0;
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

.play-actions {
  text-align: center;
  padding-top: 8px;
  flex-shrink: 0;
}

.play-actions .el-button {
  min-width: 200px;
}

/* 结果 */
.result-phase {
  text-align: center;
  padding-top: 40px;
}

.result-emoji {
  font-size: 20px;
  font-weight: 700;
  color: var(--color-primary);
  margin-bottom: 8px;
}

.result-phase h2 {
  font-size: 22px;
  color: var(--text-primary);
  margin-bottom: 16px;
}

.stars-display {
  font-size: 36px;
  margin-bottom: 16px;
}

.star.earned {
  animation: starPop 0.3s ease;
}

@keyframes starPop {
  0% { transform: scale(0.5); }
  50% { transform: scale(1.2); }
  100% { transform: scale(1); }
}

.result-info {
  font-size: 14px;
  color: var(--text-secondary);
  margin-bottom: 24px;
}

.result-actions {
  display: flex;
  gap: 12px;
  justify-content: center;
}
</style>
