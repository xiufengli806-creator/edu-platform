<template>
  <div class="dialogue-challenge">

    <!-- 阶段一：设置 -->
    <div v-if="phase === 'setup'" class="setup-phase">
      <LearnHubHeader title="对话闯关" description="情景应答、补全对话，检验你的表达掌握程度">
        <template #icon><el-icon><Trophy /></el-icon></template>
      </LearnHubHeader>

      <div class="setup-form">
        <div class="form-item">
          <label>练习范围</label>
          <div v-if="scope === 'scene'" class="scope-lock">
            <span class="lock-tag">范围锁定</span>
            <span class="lock-text">{{ scopeLabel }}</span>
          </div>
          <div class="scope-options">
            <button v-if="presetScenes.length" :class="['scope-btn', { active: scope === 'scene' }]" @click="scope = 'scene'">{{ scopeLabel }}</button>
            <button :class="['scope-btn', { active: scope === 'all' }]" @click="scope = 'all'">全部场景</button>
            <button :class="['scope-btn', { active: scope === 'selected' }]" @click="scope = 'selected'">选择板块</button>
          </div>
        </div>

        <!-- 选择板块 -->
        <div v-if="scope === 'selected' && tree" class="form-item">
          <label>选择板块</label>
          <div class="board-select">
            <button
              v-for="board in tree.boards"
              :key="board.code"
              :class="['board-btn', { active: selectedBoards.has(board.code) }]"
              @click="toggleBoardSelect(board.code)"
            >{{ board.icon }} {{ board.name }}</button>
          </div>
        </div>

        <div class="form-item">
          <label>题目数量</label>
          <div class="count-select">
            <button
              v-for="c in [5, 8, 10]" :key="c"
              :class="['count-btn', { active: questionCount === c }]"
              @click="questionCount = c"
            >{{ c }}题</button>
          </div>
        </div>

        <el-button type="primary" size="large" class="start-btn" :loading="starting" @click="startChallenge">
          开始闯关
        </el-button>
      </div>
    </div>

    <!-- 阶段二：答题 -->
    <div v-else-if="phase === 'playing'" class="playing-phase">
      <div class="play-header">
        <div class="play-progress">{{ currentIndex + 1 }} / {{ questions.length }}</div>
        <div class="play-topic" v-if="currentQuestion?.scene_name">{{ currentQuestion.scene_name }}</div>
      </div>

      <div class="progress-track">
        <div class="progress-fill" :style="{ width: ((currentIndex + 1) / questions.length * 100) + '%' }"></div>
      </div>

      <!-- 题干 -->
      <div class="question-card">
        <div class="question-text">{{ currentQuestion?.content?.text }}</div>
      </div>

      <!-- 选项（选择题）/ 判断按钮（判断题） -->
      <div class="options-grid">
        <button
          v-for="opt in renderOptions"
          :key="opt.key"
          :class="['option-btn', {
            selected: selectedAnswer === opt.key,
            correct: answered && opt.key === currentQuestion?.content?.answer,
            wrong: answered && selectedAnswer === opt.key && opt.key !== currentQuestion?.content?.answer,
          }]"
          :disabled="answered"
          @click="selectOption(opt.key, $event)"
        >
          <span class="option-key">{{ opt.badge }}</span>
          <span class="option-text">{{ opt.text }}</span>
        </button>
      </div>

      <!-- 解析 -->
      <div v-if="answered && currentQuestion?.content?.explanation" class="explanation-box">
        <span class="explanation-label">💡 解析：</span>
        {{ currentQuestion.content.explanation }}
      </div>

      <!-- 操作按钮 -->
      <div class="play-actions">
        <el-button v-if="!answered" type="primary" :disabled="!selectedAnswer" @click="confirmAnswer">确认</el-button>
        <el-button v-else type="primary" @click="nextQuestion">
          {{ currentIndex < questions.length - 1 ? '下一题' : '查看结果' }}
        </el-button>
      </div>
    </div>

    <!-- 阶段三：结果 -->
    <div v-else-if="phase === 'result' && result" class="result-phase">
      <div class="result-header">
        <div class="result-stars">
          <span v-for="s in 3" :key="s" class="star" :class="{ on: s <= result.stars }">★</span>
        </div>
        <h2 class="result-title">{{ result.passed ? '闯关成功！' : '继续加油！' }}</h2>
        <p class="result-subtitle">
          答对 {{ result.correct_count }}/{{ result.total_count }} 题，正确率 {{ Math.round(result.accuracy * 100) }}%
        </p>
      </div>

      <div class="result-stats">
        <div class="result-stat">
          <span class="stat-val">{{ result.correct_count }}</span>
          <span class="stat-lbl">答对</span>
        </div>
        <div class="result-stat">
          <span class="stat-val">{{ result.total_count - result.correct_count }}</span>
          <span class="stat-lbl">答错</span>
        </div>
        <div class="result-stat">
          <span class="stat-val">{{ Math.round(result.accuracy * 100) }}%</span>
          <span class="stat-lbl">正确率</span>
        </div>
      </div>

      <!-- 逐题回顾 -->
      <div class="review-list">
        <h3 class="review-title">逐题回顾</h3>
        <div
          v-for="(d, i) in result.details"
          :key="i"
          class="review-item"
          :class="{ correct: d.is_correct, wrong: !d.is_correct }"
        >
          <div class="review-status">{{ d.is_correct ? '✓' : '✗' }}</div>
          <div class="review-body">
            <div class="review-question">第{{ i + 1 }}题：{{ getQuestionText(d.question_id) }}</div>
            <div class="review-answers">
              <span>你的答案：<b>{{ d.student_answer || '未作答' }}</b></span>
              <span v-if="!d.is_correct">正确答案：<b>{{ d.correct_answer }}</b></span>
            </div>
            <div v-if="d.explanation" class="review-explain">💡 {{ d.explanation }}</div>
          </div>
        </div>
      </div>

      <div class="result-actions">
        <el-button type="primary" @click="resetPhase">再来一次</el-button>
        <el-button @click="router.push('/student/dialogue')">返回情景对话</el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, reactive, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Trophy } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { getDialogueTree, startDialogueChallenge, submitDialogueChallenge } from '@/api/dialogue'
import type { TreeResponse, ChallengeQuestion, ChallengeResult } from '@/api/dialogue'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'
import { useAnswerFeedback } from '@/composables/useAnswerFeedback'

const router = useRouter()
const route = useRoute()
const phase = ref<'setup' | 'playing' | 'result'>('setup')
const loading = ref(false)
const starting = ref(false)
const tree = ref<TreeResponse | null>(null)

// 设置
const scope = ref<'all' | 'selected' | 'scene'>('all')
const selectedBoards = reactive(new Set<string>())
const questionCount = ref(8)
// 从场景/板块详情页「去闯关」带入的 ?scenes=code1,code2&label=xxx
const presetScenes = ref<string[]>([])
const scopeLabel = ref('')

// 答题
const sessionId = ref('')
const questions = ref<ChallengeQuestion[]>([])
const currentIndex = ref(0)
const selectedAnswer = ref('')
const answered = ref(false)
const answers = ref<Array<{ question_id: string; answer: string }>>([])
/** 刚点中的选项元素，作为即时反馈特效的锚点 */
let optionEl: HTMLElement | null = null
const fb = useAnswerFeedback()

// 结果
const result = ref<ChallengeResult | null>(null)

const currentQuestion = computed(() => questions.value[currentIndex.value] || null)

// 渲染用选项：选择题用 content.options；判断题（无 options）用「正确/错误」
const renderOptions = computed<Array<{ key: string; text: string; badge: string }>>(() => {
  const q = currentQuestion.value
  if (!q) return []
  const opts = q.content?.options
  if (opts && Object.keys(opts).length > 0) {
    return Object.entries(opts).map(([key, text]) => ({ key, text: String(text), badge: key }))
  }
  return [
    { key: '正确', text: '正确', badge: '✓' },
    { key: '错误', text: '错误', badge: '✗' },
  ]
})

function toggleBoardSelect(code: string) {
  if (selectedBoards.has(code)) {
    selectedBoards.delete(code)
  } else {
    selectedBoards.add(code)
  }
}

function selectOption(key: string, e?: MouseEvent) {
  if (answered.value) return
  selectedAnswer.value = key
  if (e && e.currentTarget) optionEl = e.currentTarget as HTMLElement
}

function confirmAnswer() {
  if (!selectedAnswer.value) return
  answered.value = true
  const isCorrect = selectedAnswer.value === currentQuestion.value?.content?.answer
  fb.judge(isCorrect, { anchor: optionEl })
  answers.value.push({
    question_id: currentQuestion.value!.id,
    answer: selectedAnswer.value,
  })
}

function nextQuestion() {
  if (currentIndex.value < questions.value.length - 1) {
    currentIndex.value++
    selectedAnswer.value = ''
    answered.value = false
  } else {
    submitResult()
  }
}

async function startChallenge() {
  starting.value = true
  try {
    let sceneCodes: string[] | undefined = undefined
    if (scope.value === 'scene' && presetScenes.value.length) {
      sceneCodes = presetScenes.value
    } else if (scope.value === 'selected' && selectedBoards.size > 0 && tree.value) {
      sceneCodes = []
      for (const board of tree.value.boards) {
        if (selectedBoards.has(board.code)) {
          for (const scene of board.children) {
            sceneCodes.push(scene.code)
          }
        }
      }
    }

    const res = await startDialogueChallenge(sceneCodes, questionCount.value)
    if (!res.questions || res.questions.length === 0) {
      ElMessage.warning('所选范围暂无可练习的对话题，请先放量导入或换场景')
      return
    }
    sessionId.value = res.session_id
    questions.value = res.questions
    currentIndex.value = 0
    selectedAnswer.value = ''
    answered.value = false
    answers.value = []
    fb.reset()
    phase.value = 'playing'
  } catch (e) {
    ElMessage.error('闯关开始失败，请稍后重试')
  } finally {
    starting.value = false
  }
}

async function submitResult() {
  try {
    const res = await submitDialogueChallenge(sessionId.value, answers.value)
    result.value = res
    phase.value = 'result'
    fb.finish(res.passed)
  } catch (e) {
    ElMessage.error('提交失败')
  }
}

function getQuestionText(qid: string): string {
  const q = questions.value.find(q => q.id === qid)
  return q?.content?.text || ''
}

function resetPhase() {
  phase.value = 'setup'
  result.value = null
  questions.value = []
  answers.value = []
  currentIndex.value = 0
  selectedAnswer.value = ''
  answered.value = false
  optionEl = null
  fb.reset()
}

onMounted(async () => {
  // 从场景/板块详情页跳转时携带 ?scenes=code1,code2&label=xxx → 预选该范围
  const scenesParam = (route.query.scenes as string) || ''
  const codes = scenesParam.split(',').map((c) => c.trim()).filter(Boolean)
  if (codes.length) {
    presetScenes.value = codes
    scopeLabel.value = (route.query.label as string) || `${codes.length} 个场景`
    scope.value = 'scene'
    // 单场景题量有限，默认题数收一档，避免一直触发“暂无可练习的题”
    if (codes.length <= 2 && questionCount.value > 5) questionCount.value = 5
  }
  loading.value = true
  try {
    tree.value = await getDialogueTree().catch(() => null)
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.dialogue-challenge {
  max-width: 680px;
  margin: 0 auto;
  padding: 4px 0 16px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

/* 设置阶段 */
.setup-form {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.form-item label {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 8px;
}

.scope-options, .count-select {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.scope-btn, .count-btn {
  min-height: var(--touch-target);
  padding: 0 16px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-light);
  background: var(--bg-primary);
  font-size: 14px;
  color: var(--text-primary);
  cursor: pointer;
  transition: all 0.15s;
}

.scope-btn.active, .count-btn.active {
  background: var(--color-primary);
  border-color: var(--color-primary);
  color: #fff;
}

/* 从详情页带入范围时的提示条 */
.scope-lock {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  padding: 7px 10px;
  border-radius: 10px;
  background: color-mix(in srgb, var(--color-primary) 10%, var(--bg-primary));
  border: 1px solid color-mix(in srgb, var(--color-primary) 28%, transparent);
}

.lock-tag {
  flex-shrink: 0;
  padding: 1px 7px;
  border-radius: 8px;
  font-size: 11px;
  font-weight: 600;
  color: #fff;
  background: var(--color-primary);
}

.lock-text {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.board-select {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.board-btn {
  padding: 8px 14px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-light);
  background: var(--bg-primary);
  font-size: 13px;
  color: var(--text-primary);
  cursor: pointer;
  transition: all 0.15s;
}

.board-btn.active {
  background: color-mix(in srgb, var(--color-primary) 15%, var(--bg-primary));
  border-color: var(--color-primary);
  color: var(--color-primary);
}

.start-btn {
  width: 100%;
  margin-top: 8px;
}

/* 答题阶段 */
.play-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.play-progress {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.play-topic {
  font-size: 12px;
  color: var(--text-tertiary);
  background: var(--bg-secondary);
  padding: 2px 8px;
  border-radius: 10px;
}

.progress-track {
  height: 6px;
  background: var(--bg-secondary);
  border-radius: 3px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: var(--color-primary);
  border-radius: 3px;
  transition: width 0.3s;
}

.question-card {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  padding: 20px;
}

.question-text {
  font-size: 16px;
  line-height: 1.6;
  color: var(--text-primary);
  white-space: pre-wrap;
}

.options-grid {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.option-btn {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 14px;
  border-radius: var(--radius-lg);
  border: 1px solid var(--border-light);
  background: var(--bg-primary);
  text-align: left;
  cursor: pointer;
  transition: all 0.15s;
}

.option-btn:hover:not(:disabled) {
  border-color: var(--color-primary);
}

.option-btn.selected {
  border-color: var(--color-primary);
  background: color-mix(in srgb, var(--color-primary) 8%, var(--bg-primary));
}

.option-btn.correct {
  border-color: var(--color-success);
  background: color-mix(in srgb, var(--color-success) 12%, var(--bg-primary));
}

.option-btn.wrong {
  border-color: var(--color-danger);
  background: color-mix(in srgb, var(--color-danger) 10%, var(--bg-primary));
}

.option-key {
  min-width: 24px;
  height: 24px;
  padding: 0 6px;
  border-radius: 12px;
  background: var(--bg-secondary);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
  flex-shrink: 0;
}

.option-btn.correct .option-key {
  background: var(--color-success);
  color: #fff;
}

.option-btn.wrong .option-key {
  background: var(--color-danger);
  color: #fff;
}

.option-text {
  font-size: 14px;
  color: var(--text-primary);
  line-height: 1.5;
}

.explanation-box {
  padding: 12px 14px;
  background: color-mix(in srgb, var(--color-warning) 8%, var(--bg-primary));
  border: 1px solid color-mix(in srgb, var(--color-warning) 25%, var(--border-light));
  border-radius: var(--radius-lg);
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.6;
}

.explanation-label {
  font-weight: 600;
  color: var(--text-primary);
}

.play-actions {
  display: flex;
  justify-content: center;
}

/* 结果阶段 */
.result-header {
  text-align: center;
  padding: 20px;
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
}

.result-stars {
  margin-bottom: 8px;
}

.star {
  font-size: 32px;
  color: var(--text-quaternary, #d0d0d0);
}

.star.on {
  color: #f5a623;
}

.result-title {
  margin: 0 0 4px;
  font-size: 20px;
  color: var(--text-primary);
}

.result-subtitle {
  margin: 0;
  font-size: 14px;
  color: var(--text-secondary);
}

.result-stats {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}

.result-stat {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  padding: 12px;
  text-align: center;
}

.stat-val {
  display: block;
  font-size: 22px;
  font-weight: 700;
  color: var(--color-primary);
}

.stat-lbl {
  font-size: 12px;
  color: var(--text-tertiary);
}

.review-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.review-title {
  margin: 0;
  font-size: 15px;
  color: var(--text-primary);
}

.review-item {
  display: flex;
  gap: 10px;
  padding: 12px;
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
}

.review-status {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  font-weight: 700;
  flex-shrink: 0;
}

.review-item.correct .review-status {
  background: var(--color-success);
  color: #fff;
}

.review-item.wrong .review-status {
  background: var(--color-danger);
  color: #fff;
}

.review-body {
  flex: 1;
  min-width: 0;
}

.review-question {
  font-size: 13px;
  color: var(--text-primary);
  margin-bottom: 4px;
}

.review-answers {
  font-size: 12px;
  color: var(--text-secondary);
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.review-explain {
  margin-top: 4px;
  font-size: 12px;
  color: var(--text-tertiary);
}

.result-actions {
  display: flex;
  gap: 10px;
  justify-content: center;
}
</style>
