<template>
  <div class="grammar-challenge">
    <!-- 阶段一：设置 -->
    <div v-if="phase === 'setup'" class="setup-phase">
      <LearnHubHeader title="语法闯关" description="混合出题，检验你的语法掌握程度">
        <template #icon><el-icon><Trophy /></el-icon></template>
      </LearnHubHeader>

      <div class="setup-form">
        <div class="form-item">
          <label>练习范围</label>
          <div class="scope-options">
            <button
              :class="['scope-btn', { active: scope === 'all' }]"
              @click="scope = 'all'"
            >全部语法</button>
            <button
              :class="['scope-btn', { active: scope === 'selected' }]"
              @click="scope = 'selected'"
            >自选知识点</button>
          </div>
        </div>

        <!-- 自选知识点：按 板块 → 分类 展开到 L3 知识点逐个多选 -->
        <div v-if="scope === 'selected'" class="form-item">
          <label class="pick-label">
            <span>选择知识点</span>
            <span class="pick-count">已选 {{ selectedTopics.size }} 个</span>
            <button v-if="selectedTopics.size" class="clear-link" @click="selectedTopics.clear()">清空</button>
          </label>
          <MobileTreeFilter v-if="isMobile && tree" :boards="tree.boards" :categories="scopeBoard?.children || []" :board="scopeBoard?.code" :category="scopeCategory?.code" @update:board="boardCode = $event" @update:category="categoryCode = $event" />
          <div v-if="tree" class="topic-picker" :class="{ 'mobile-scoped-picker': isMobile }">
            <div v-for="board in visibleBoards" :key="board.code" class="picker-board">
              <div class="picker-board-title">{{ board.icon }} {{ board.name }}</div>
              <div v-for="cat in board.children" :key="cat.code" class="picker-cat">
                <div class="picker-cat-name">{{ cat.name }}</div>
                <div class="picker-chips">
                  <button
                    v-for="topic in cat.children"
                    :key="topic.code"
                    :class="['topic-chip', { active: selectedTopics.has(topic.code) }]"
                    :aria-pressed="selectedTopics.has(topic.code)"
                    @click="toggleTopic(topic.code)"
                  >{{ topic.name }}</button>
                </div>
              </div>
            </div>
          </div>
          <div v-else class="picker-empty">知识树加载中…</div>
          <el-pagination v-if="isMobile && topicTotal > 6" v-model:current-page="catalogPage" :total="topicTotal" :page-size="6" layout="prev, pager, next" />
        </div>

        <div class="form-item">
          <label>题目数量</label>
          <div class="count-select">
            <button
              v-for="c in [5, 8, 10, 15]" :key="c"
              :class="['count-btn', { active: questionCount === c }]"
              @click="questionCount = c"
            >{{ c }}题</button>
          </div>
        </div>

        <el-button
          type="primary"
          size="large"
          class="start-btn"
          :loading="starting"
          :disabled="scope === 'selected' && selectedTopics.size === 0"
          @click="startChallenge"
        >开始闯关</el-button>
      </div>
    </div>

    <!-- 阶段二：答题 -->
    <div v-else-if="phase === 'playing'" class="playing-phase">
      <div class="play-header">
        <div class="play-progress">{{ currentIndex + 1 }} / {{ questions.length }}</div>
        <div class="play-topic" v-if="currentQuestion?.topic_name">{{ currentQuestion.topic_name }}</div>
      </div>

      <div class="progress-track">
        <div class="progress-fill" :style="{ width: ((currentIndex + 1) / questions.length * 100) + '%' }"></div>
      </div>

      <!-- 题目 -->
      <div class="question-card">
        <div class="question-text">{{ currentQuestion?.content?.text }}</div>
      </div>

      <!-- 选项（选择题选项 / 判断题无选项时给“正确・错误”两按钮） -->
      <div v-if="currentQuestion?.question_type === 'fill_blank'" class="question-card">
        <el-input v-model="selectedAnswer" :disabled="answered" placeholder="输入答案" aria-label="填空答案" @keyup.enter="!answered && selectedAnswer.trim() && confirmAnswer()" />
        <p v-if="answered">{{ answerIsCorrect ? '回答正确' : `正确答案：${currentQuestion.content.answer}` }}</p>
      </div>
      <div v-else class="options-grid">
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
        <el-button v-if="!answered" type="primary" :disabled="!selectedAnswer" @click="confirmAnswer">
          确认
        </el-button>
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

      <!-- 本场考到的知识点：掌握度只按实际考到的知识点累计 -->
      <div v-if="result.topics && result.topics.length" class="topic-breakdown">
        <h3 class="review-title">本场考到的知识点</h3>
        <div v-for="t in result.topics" :key="t.topic_code" class="topic-row">
          <span class="topic-name">{{ t.topic_name }}</span>
          <span class="topic-num">本场 {{ t.session_correct }}/{{ t.session_total }}</span>
          <span class="topic-num">累计 {{ t.correct_count }}/{{ t.practice_count }}</span>
          <span :class="['topic-status', `status-${t.status}`]">{{ statusLabel(t.status) }}</span>
        </div>
        <p class="topic-note">没考到的知识点本次不更新；答够一定题量且正确率达标才计为“已掌握”。</p>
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
        <el-button @click="router.push('/student/grammar')">返回语法</el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, reactive, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter, onBeforeRouteLeave } from 'vue-router'
import { Trophy } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { getGrammarTree, startGrammarChallenge, submitGrammarChallenge } from '@/api/grammar'
import type { TreeResponse, ChallengeQuestion, ChallengeResult } from '@/api/grammar'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'
import MobileTreeFilter from '@/components/common/MobileTreeFilter.vue'
import { useMobileTreeScope } from '@/composables/useMobileTreeScope'
import { useAnswerFeedback } from '@/composables/useAnswerFeedback'
import { confirmAction } from '@/composables/useConfirmAction'
import { saveFlowDraft, loadFlowDraft, clearFlowDraft, formatDraftAge } from '@/composables/useFlowDraft'

const router = useRouter()
const route = useRoute()
const phase = ref<'setup' | 'playing' | 'result'>('setup')
const loading = ref(false)
const starting = ref(false)
const tree = ref<TreeResponse | null>(null)
const { isMobile, boardCode, categoryCode, page: catalogPage, board: scopeBoard, category: scopeCategory, total: topicTotal, visibleBoards } = useMobileTreeScope(computed(() => tree.value?.boards || []))

// 设置
const scope = ref<'all' | 'selected'>('all')
const selectedTopics = reactive(new Set<string>())
const questionCount = ref(8)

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

// F14：未完成离开的本地草稿（已答内容 + 当前进度）；完整提交或重新开始后清除
const GRAMMAR_DRAFT = 'grammar-challenge'

interface GrammarFlowDraft {
  sessionId: string
  questions: ChallengeQuestion[]
  currentIndex: number
  answers: Array<{ question_id: string; answer: string }>
}

function saveGrammarDraft() {
  if (phase.value !== 'playing' || questions.value.length === 0) return
  saveFlowDraft<GrammarFlowDraft>(GRAMMAR_DRAFT, {
    sessionId: sessionId.value,
    questions: questions.value,
    currentIndex: currentIndex.value,
    answers: answers.value,
  })
}

// 有未完成草稿时问「继续 / 重新开始」；服务端会话仍是 in_progress，续答后提交有效
async function maybeResumeDraft() {
  const draft = loadFlowDraft<GrammarFlowDraft>(GRAMMAR_DRAFT)
  if (!draft) return
  const d = draft.data
  if (!d?.sessionId || !d.questions?.length) {
    clearFlowDraft(GRAMMAR_DRAFT)
    return
  }
  const done = d.answers?.length || 0
  try {
    await confirmAction({
      title: '继续上次闯关',
      message: `上次的闯关还没做完（${formatDraftAge(draft.savedAt)}停在第 ${d.currentIndex + 1}/${d.questions.length} 题，已答 ${done} 题），继续吗？选「重新开始」将放弃上次进度。`,
      confirmButtonText: '继续闯关',
      cancelButtonText: '重新开始',
    })
  } catch {
    clearFlowDraft(GRAMMAR_DRAFT)
    return
  }
  sessionId.value = d.sessionId
  questions.value = d.questions
  currentIndex.value = Math.min(d.currentIndex, d.questions.length - 1)
  answers.value = d.answers || []
  // 恢复到离开时的状态：当前题已确认则直接展示判分与解析
  const prev = answers.value.find(a => a.question_id === currentQuestion.value?.id)
  selectedAnswer.value = prev?.answer || ''
  answered.value = !!prev
  optionEl = null
  fb.reset()
  phase.value = 'playing'
}

const currentQuestion = computed(() => questions.value[currentIndex.value] || null)
const normalizeAnswer = (value: string) => value.normalize('NFKC').replace(/[\s\u3000]+/g, '').toLowerCase()
const answerIsCorrect = computed(() => normalizeAnswer(selectedAnswer.value) === normalizeAnswer(currentQuestion.value?.content?.answer || ''))

/** 掌握度状态文案（与后端 grammar_progress.status 一致） */
function statusLabel(status: string): string {
  if (status === 'mastered') return '已掌握'
  if (status === 'learning') return '学习中'
  return '未开始'
}

/** 判断题（error_judgment / vocab_judgment 等）题库里 options 为空，答案直接是“正确/错误” */
const renderOptions = computed<Array<{ key: string; text: string; badge: string }>>(() => {
  const opts = currentQuestion.value?.content?.options
  if (opts && Object.keys(opts).length > 0) {
    return Object.entries(opts).map(([key, text]) => ({ key, text: String(text), badge: key }))
  }
  return [
    { key: '正确', text: '正确', badge: '✓' },
    { key: '错误', text: '错误', badge: '✗' },
  ]
})

function toggleTopic(code: string) {
  if (selectedTopics.has(code)) {
    selectedTopics.delete(code)
  } else {
    selectedTopics.add(code)
  }
}

function selectOption(key: string, e?: MouseEvent) {
  if (answered.value) return
  selectedAnswer.value = key
  if (e && e.currentTarget) optionEl = e.currentTarget as HTMLElement
}

function confirmAnswer() {
  if (!selectedAnswer.value.trim()) return
  answered.value = true
  const isCorrect = answerIsCorrect.value
  fb.judge(isCorrect, { anchor: optionEl })
  answers.value.push({
    question_id: currentQuestion.value!.id,
    answer: selectedAnswer.value,
  })
  saveGrammarDraft()
}

function nextQuestion() {
  if (currentIndex.value < questions.value.length - 1) {
    currentIndex.value++
    selectedAnswer.value = ''
    answered.value = false
    saveGrammarDraft()
  } else {
    submitResult()
  }
}

async function startChallenge() {
  starting.value = true
  try {
    // 收集选中的 L3 知识点 code（未选则传 undefined → 后端按全部语法抽题）
    let topicCodes: string[] | undefined = undefined
    if (scope.value === 'selected' && selectedTopics.size > 0) {
      topicCodes = Array.from(selectedTopics)
    }

    const res = await startGrammarChallenge(topicCodes, questionCount.value)
    sessionId.value = res.session_id
    questions.value = res.questions
    currentIndex.value = 0
    selectedAnswer.value = ''
    answered.value = false
    answers.value = []
    fb.reset()
    phase.value = 'playing'
    saveGrammarDraft() // 开始即落一份草稿，中途被杀也能续答
  } catch (e: any) {
    // 题库无题时后端返回 400，透出具体提示（请先走审核入库流程）
    ElMessage.error(e?.response?.data?.detail || '闯关开始失败，请稍后重试')
  } finally {
    starting.value = false
  }
}

async function submitResult() {
  try {
    const res = await submitGrammarChallenge(sessionId.value, answers.value)
    clearFlowDraft(GRAMMAR_DRAFT) // 完整提交：分数已结算，草稿不再需要
    result.value = res
    phase.value = 'result'
    fb.finish(res.passed)
  } catch (e: any) {
    const status = e?.response?.status
    if (status === 400 || status === 404) {
      // 服务端会话已结束/不存在（例如上次其实已提交）：草稿失效，回设置重新开始
      clearFlowDraft(GRAMMAR_DRAFT)
      ElMessage.error('这次闯关已在服务端结束，请重新开始')
      resetPhase()
      return
    }
    ElMessage.error('提交失败')
  }
}

function getQuestionText(qid: string): string {
  const q = questions.value.find(q => q.id === qid)
  return q?.content?.text || ''
}

function resetPhase() {
  clearFlowDraft(GRAMMAR_DRAFT)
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
  // 从知识点详情页跳转时携带 ?topics=code1,code2 → 预选"自选知识点"范围
  const topicsParam = (route.query.topics as string) || ''
  const presetCodes = topicsParam.split(',').map((c) => c.trim()).filter(Boolean)
  if (presetCodes.length) {
    scope.value = 'selected'
    presetCodes.forEach((c) => selectedTopics.add(c))
  }
  loading.value = true
  try {
    tree.value = await getGrammarTree().catch(() => null)
  } finally {
    loading.value = false
  }
  maybeResumeDraft()
})

// F14：未完成离开（顶栏返回 / 安卓返回键 / 页内跳转）先确认，选「继续答题」则取消导航
onBeforeRouteLeave(async (_to, _from, next) => {
  if (phase.value !== 'playing' || questions.value.length === 0) {
    next()
    return
  }
  saveGrammarDraft()
  const done = answers.value.length
  try {
    await confirmAction({
      title: '退出闯关',
      message: done > 0
        ? `还没做完（已答 ${done}/${questions.value.length} 题）。先离开会保留进度，下次可继续；分数只在完整提交后计入。`
        : '还没开始作答。先离开会保留这次闯关，下次可继续。',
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
  saveGrammarDraft()
}

onMounted(() => {
  window.addEventListener('beforeunload', onPageHide)
  document.addEventListener('visibilitychange', onPageHide)
})

onUnmounted(() => {
  window.removeEventListener('beforeunload', onPageHide)
  document.removeEventListener('visibilitychange', onPageHide)
})
</script>

<style scoped>
.grammar-challenge {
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

/* 自选知识点选择器 */
.pick-label {
  display: flex;
  align-items: center;
  gap: 10px;
}

.pick-count {
  font-size: 12px;
  font-weight: 400;
  color: var(--color-primary);
}

.clear-link {
  border: none;
  background: none;
  color: var(--text-tertiary);
  font-size: 12px;
  cursor: pointer;
  text-decoration: underline;
}

.topic-picker {
  /* 固定高度内滚动，避免 113 个知识点把页面拉得很长 */
  max-height: 320px;
  overflow-y: auto;
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  padding: 10px 12px;
  -webkit-overflow-scrolling: touch;
}
.topic-picker.mobile-scoped-picker { max-height: none; overflow: visible; }

.picker-board + .picker-board {
  margin-top: 12px;
}

.picker-board-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 6px;
}

.picker-cat {
  margin-bottom: 8px;
}

.picker-cat-name {
  font-size: 12px;
  color: var(--text-tertiary);
  margin-bottom: 4px;
}

.picker-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.topic-chip {
  padding: 5px 12px;
  border-radius: 14px;
  border: 1px solid var(--border-light);
  background: var(--bg-secondary);
  font-size: 13px;
  color: var(--text-primary);
  cursor: pointer;
  transition: all 0.15s;
}

.topic-chip.active {
  background: var(--color-primary);
  border-color: var(--color-primary);
  color: #fff;
}

.picker-empty {
  font-size: 13px;
  color: var(--text-tertiary);
  padding: 12px 0;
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
  width: 24px;
  height: 24px;
  border-radius: 50%;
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

.topic-breakdown {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
}

.topic-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--text-secondary);
}

.topic-name {
  flex: 1 1 auto;
  min-width: 0;
  color: var(--text-primary);
}

.topic-num {
  white-space: nowrap;
}

.topic-status {
  padding: 2px 8px;
  border-radius: var(--radius-sm);
  font-size: 12px;
  background: var(--bg-secondary);
}

.topic-status.status-mastered {
  color: var(--color-success, #2e7d32);
}

.topic-status.status-learning {
  color: var(--color-primary, #1565c0);
}

.topic-note {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-tertiary);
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
