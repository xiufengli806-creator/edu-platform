<template>
  <div class="do-assignment">
    <el-card v-if="loading" v-loading="loading" style="min-height: 400px" />
    
    <template v-else-if="submission">
      <!-- 顶部信息栏 -->
      <div class="assignment-header">
        <div class="header-left">
          <h2>{{ submission.assignment_title }}</h2>
          <el-tag :type="statusTag.type" size="small">
            {{ statusTag.text }}
          </el-tag>
        </div>
        <div class="header-right">
          <div class="progress-info">
            <span class="progress-text">第 {{ currentIndex + 1 }} / {{ totalCount }} 题 · 已答 {{ answeredCount }}</span>
            <el-progress 
              :percentage="progressPercent" 
              :stroke-width="8"
              :color="progressColor"
              style="width: 150px"
            />
          </div>
          <div class="timer">
            <el-icon><Clock /></el-icon>
            <span>{{ formatTime(elapsedSeconds) }}</span>
          </div>
        </div>
      </div>
      
      <!-- 主体区域 -->
      <div class="main-content">
        <!-- 左侧导航面板 -->
        <div class="nav-panel" :class="{ collapsed: navCollapsed }">
          <div class="nav-header">
            <span v-if="!navCollapsed">题目导航</span>
            <el-button link @click="navCollapsed = !navCollapsed">
              <el-icon v-if="navCollapsed"><Expand /></el-icon>
              <el-icon v-else><Fold /></el-icon>
            </el-button>
          </div>
          <div v-if="!navCollapsed" class="nav-grid">
            <div
              v-for="(question, index) in submission.questions"
              :key="question.id"
              class="nav-item"
              :class="{
                active: currentIndex === index,
                answered: answers[question.id] !== undefined && answers[question.id] !== '',
                marked: markedQuestions.has(question.id),
                hesitant: confidences[question.id] === 'hesitant',
                unsure: confidences[question.id] === 'unsure',
                unknown: confidences[question.id] === 'unknown'
              }"
              @click="scrollToQuestion(index)"
            >
              <span class="nav-num">{{ index + 1 }}</span>
              <el-icon v-if="markedQuestions.has(question.id)" class="mark-icon"><Star /></el-icon>
              <el-icon v-else-if="answers[question.id]" class="check-icon"><Check /></el-icon>
            </div>
          </div>
          <div v-if="!navCollapsed" class="nav-legend">
            <span><i class="dot answered"></i>已答</span>
            <span><i class="dot hesitant"></i>犹豫</span>
            <span><i class="dot unsure"></i>没底</span>
            <span><i class="dot unknown"></i>不会</span>
          </div>
        </div>
        
        <!-- 右侧题目区域：一屏一题，v-show 切题保留各题作答状态 -->
        <div class="questions-area">
          <div
            v-for="(question, index) in submission.questions"
            v-show="currentIndex === index"
            :key="question.id"
            :ref="el => questionRefs[index] = el"
            class="question-card single"
            :class="{ marked: markedQuestions.has(question.id) }"
          >
            <!-- 题目头部 -->
            <div class="question-header">
              <div class="question-info">
                <span class="question-number">第 {{ index + 1 }} 题</span>
                <el-tag size="small" :type="getQuestionTypeTag(question.question_type)">
                  {{ getQuestionTypeText(question.question_type) }}
                </el-tag>
                <span class="question-score">({{ question.max_score }}分)</span>
              </div>
              <el-button 
                v-if="!isSubmitted"
                link 
                :type="markedQuestions.has(question.id) ? 'warning' : 'default'"
                @click="toggleMark(question.id)"
              >
                <el-icon><Star /></el-icon>
                {{ markedQuestions.has(question.id) ? '取消标记' : '标记' }}
              </el-button>
            </div>
            
            <!-- 题目内容 -->
            <div class="question-content">
              <!-- 填空题不显示原始题干（由下方fill-blank-content带输入框渲染） -->
              <p v-if="question.question_type !== 'fill_blank'" class="question-text" v-html="formatQuestionText(question.content)"></p>
              
              <img v-for="src in assignmentImages(question.content)" :key="src"
                :src="src" alt="题目配图" style="display: block; max-width: 100%; max-height: 460px" />
              <!-- 选择题 -->
              <div v-if="question.question_type === 'choice'" class="options">
                <div
                  v-for="(option, optIndex) in question.content.options"
                  :key="optIndex"
                  class="option-item"
                  :class="{ 
                    selected: answers[question.id] === String.fromCharCode(65 + optIndex),
                    correct: isSubmitted && question.correct_answer?.correct === String.fromCharCode(65 + optIndex),
                    wrong: isSubmitted && answers[question.id] === String.fromCharCode(65 + optIndex) && question.is_correct === 0
                  }"
                  @click="!isSubmitted && selectOption(question.id, String.fromCharCode(65 + optIndex))"
                >
                  <span class="option-label">{{ String.fromCharCode(65 + optIndex) }}</span>
                  <span class="option-text">{{ formatOption(option, optIndex, question.content.options) }}</span>
                </div>
              </div>
              
              <!-- 判断题 -->
              <div v-else-if="question.question_type === 'judgment'" class="judgment-options">
                <div
                  class="judgment-btn"
                  :class="{ 
                    selected: answers[question.id] === true,
                    correct: isSubmitted && question.correct_answer?.correct === true,
                    wrong: isSubmitted && answers[question.id] === true && question.is_correct === 0
                  }"
                  @click="!isSubmitted && selectJudgment(question.id, true)"
                >
                  <el-icon :size="32"><Check /></el-icon>
                  <span>正确</span>
                </div>
                <div
                  class="judgment-btn wrong-btn"
                  :class="{ 
                    selected: answers[question.id] === false,
                    correct: isSubmitted && question.correct_answer?.correct === false,
                    wrong: isSubmitted && answers[question.id] === false && question.is_correct === 0
                  }"
                  @click="!isSubmitted && selectJudgment(question.id, false)"
                >
                  <el-icon :size="32"><Close /></el-icon>
                  <span>错误</span>
                </div>
              </div>
              
              <!-- 填空题 -->
              <div v-else-if="question.question_type === 'fill_blank'" class="fill-blank">
                <div class="fill-blank-content">
                  <template v-for="(part, pIdx) in parseFillBlankParts((question.content?.text as string) || '')" :key="pIdx">
                    <span v-if="part.type === 'text'">{{ part.content }}</span>
                    <el-input
                      v-else
                      :model-value="getFillBlankAnswer(question.id, part.index ?? 0)"
                      @update:model-value="setFillBlankAnswer(question.id, part.index ?? 0, $event)"
                      :placeholder="`第${(part.index ?? 0) + 1}空`"
                      :disabled="!!isSubmitted"
                      class="fill-input"
                    />
                  </template>
                </div>
                <div v-if="isSubmitted" class="correct-answer-box">
                  <span class="label">正确答案：</span>
                  <span class="answer">{{ formatCorrectAnswer(question.correct_answer) }}</span>
                </div>
              </div>
              
              <!-- 简答题 -->
              <div v-else-if="question.question_type === 'short_answer' || question.question_type === 'essay'" class="short-answer">
                <el-input
                  v-model="answers[question.id]"
                  type="textarea"
                  :rows="6"
                  :placeholder="question.question_type === 'essay' ? '请输入作品或课堂表现记录' : '请输入答案'"
                  :disabled="!!isSubmitted"
                  show-word-limit
                  :maxlength="1000"
                />
                <div class="word-count">{{ getWordCount(answers[question.id]) }} 字</div>
              </div>
            </div>
            
            <!-- 自信度标记（可选） -->
            <div v-if="!isSubmitted" class="confidence-bar">
              <span class="confidence-label">这道题我：</span>
              <div class="confidence-options">
                <div
                  class="confidence-btn sure"
                  :class="{ active: confidences[question.id] === 'sure' }"
                  @click="toggleConfidence(question.id, 'sure')"
                >确定</div>
                <div
                  class="confidence-btn hesitant"
                  :class="{ active: confidences[question.id] === 'hesitant' }"
                  @click="toggleConfidence(question.id, 'hesitant')"
                >犹豫</div>
                <div
                  class="confidence-btn unsure"
                  :class="{ active: confidences[question.id] === 'unsure' }"
                  @click="toggleConfidence(question.id, 'unsure')"
                >没底</div>
                <div
                  class="confidence-btn unknown"
                  :class="{ active: confidences[question.id] === 'unknown' }"
                  @click="toggleConfidence(question.id, 'unknown')"
                >不会</div>
              </div>
              <span class="confidence-tip">（可不选，帮助交卷前优先检查和课后针对性复习）</span>
            </div>
            
            <!-- 已提交显示批改结果 -->
            <div v-if="isSubmitted && question.is_correct !== undefined" class="grading-result">
              <div class="result-header" :class="getResultClass(question.is_correct)">
                <span class="result-icon">
                  <el-icon v-if="question.is_correct === 1"><CircleCheck /></el-icon>
                  <el-icon v-else-if="question.is_correct === 0"><CircleClose /></el-icon>
                  <el-icon v-else><Remove /></el-icon>
                </span>
                <span class="result-text">
                  {{ question.is_correct === 1 ? '正确' : question.is_correct === 0 ? '错误' : '部分正确' }}
                </span>
                <span class="result-score">{{ question.score }} / {{ question.max_score }}分</span>
              </div>
              <div v-if="question.feedback" class="feedback">
                <el-icon><InfoFilled /></el-icon>
                {{ question.feedback }}
              </div>
              <div v-if="question.question_type === 'choice' || question.question_type === 'judgment'" class="correct-answer-box">
                <span class="label">正确答案：</span>
                <span class="answer">{{ formatCorrectAnswer(question.correct_answer) }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
      
      <!-- 底部操作栏 -->
      <div class="action-bar">
        <div class="action-left">
          <el-button v-if="!isSubmitted" @click="() => saveProgress()" :loading="saving">
            <el-icon><FolderChecked /></el-icon>
            保存进度
          </el-button>
          <el-button
            v-if="!isSubmitted && uncertainCount > 0"
            type="warning"
            plain
            @click="checkUncertain"
          >
            优先检查存疑题 ({{ uncertainCount }})
          </el-button>
          <span v-if="lastSaveTime" class="save-time">上次保存: {{ lastSaveTime }}</span>
        </div>
        <div class="action-center">
          <el-button v-if="currentIndex > 0" @click="prevQuestion">
            <el-icon><ArrowLeft /></el-icon>
            上一题
          </el-button>
          <span class="center-progress">{{ currentIndex + 1 }} / {{ totalCount }}</span>
          <el-button v-if="currentIndex < totalCount - 1" type="primary" @click="nextQuestion">
            下一题
            <el-icon><ArrowRight /></el-icon>
          </el-button>
        </div>
        <div class="action-right">
          <el-button v-if="!isSubmitted" type="success" @click="confirmSubmit" :loading="submitting">
            <el-icon><Select /></el-icon>
            提交作业
          </el-button>
          <el-button v-else type="primary" @click="goBack">
            返回列表
          </el-button>
        </div>
      </div>
      
      <!-- 移动端底部导航 -->
      <div class="mobile-nav" @click="showMobileNav = true">
        <el-badge :value="answeredCount" :max="99">
          <el-button circle>
            <el-icon><Grid /></el-icon>
          </el-button>
        </el-badge>
        <span>{{ currentIndex + 1 }}/{{ totalCount }}</span>
      </div>
      
      <!-- 移动端导航弹窗 -->
      <el-drawer
        v-model="showMobileNav"
        direction="btt"
        title="题目导航"
        size="50%"
      >
        <div class="nav-grid mobile">
          <div
            v-for="(question, index) in submission.questions"
            :key="question.id"
            class="nav-item"
            :class="{
              active: currentIndex === index,
              answered: answers[question.id] !== undefined && answers[question.id] !== '',
              marked: markedQuestions.has(question.id)
            }"
            @click="scrollToQuestion(index); showMobileNav = false"
          >
            <span>{{ index + 1 }}</span>
            <el-icon v-if="markedQuestions.has(question.id)" class="mark-icon"><Star /></el-icon>
          </div>
        </div>
      </el-drawer>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter, onBeforeRouteLeave } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { 
  ArrowLeft, ArrowRight, Check, Close, Clock, Star, FolderChecked, 
  Select, Grid, Expand, Fold, CircleCheck, CircleClose, Remove, InfoFilled 
} from '@element-plus/icons-vue'
import { getSubmission, saveAnswers, submitAssignment as submitApi, type SubmissionDetail, type AnswerSubmit } from '@/api/submissions'

const route = useRoute()
const router = useRouter()

// 状态
const submission = ref<SubmissionDetail | null>(null)
const answers = ref<Record<string, any>>({})
const confidences = ref<Record<string, string>>({})  // 自信度标记: sure/unsure/unknown
const fillBlankAnswers = ref<Record<string, string[]>>({})
const markedQuestions = ref<Set<string>>(new Set())
const loading = ref(true)
const saving = ref(false)
const submitting = ref(false)
const navCollapsed = ref(false)
const showMobileNav = ref(false)
const currentIndex = ref(0)
const questionRefs = ref<any[]>([])

// 计时相关
const elapsedSeconds = ref(0)
let timer: ReturnType<typeof setInterval> | null = null

// 自动保存
const lastSaveTime = ref<string | null>(null)
let autoSaveTimer: ReturnType<typeof setInterval> | null = null

// 计算属性
const isSubmitted = computed(() => {
  return submission.value && submission.value.status !== 'draft'
})

const totalCount = computed(() => submission.value?.questions?.length || 0)

const answeredCount = computed(() => {
  return Object.values(answers.value).filter(v => {
    if (v === undefined || v === '' || v === null) return false
    if (Array.isArray(v)) return v.some(item => item !== '')
    return true
  }).length
})

const progressPercent = computed(() => {
  if (totalCount.value === 0) return 0
  return Math.round((answeredCount.value / totalCount.value) * 100)
})

const progressColor = computed(() => {
  if (progressPercent.value < 30) return '#f56c6c'
  if (progressPercent.value < 70) return '#e6a23c'
  return '#67c23a'
})

const statusTag = computed(() => {
  if (isSubmitted.value) return { type: 'success' as const, text: '已提交' }
  return { type: 'warning' as const, text: '答题中' }
})

// 题型相关
function getQuestionTypeTag(type: string): 'primary' | 'success' | 'warning' | 'info' | 'danger' {
  const map: Record<string, 'primary' | 'success' | 'warning' | 'info' | 'danger'> = {
    choice: 'primary',
    judgment: 'success',
    fill_blank: 'warning',
    short_answer: 'info',
    essay: 'info',
  }
  return map[type] || 'info'
}

function getQuestionTypeText(type: string) {
  const map: Record<string, string> = {
    choice: '选择题',
    judgment: '判断题',
    fill_blank: '填空题',
    short_answer: '简答题',
    essay: '论述题',
  }
  return map[type] || type
}

// 格式化题目文本（处理换行等）
function assignmentImages(content: { images?: unknown }): string[] {
  if (!Array.isArray(content?.images)) return []
  return content.images.filter((src): src is string =>
    typeof src === 'string' && (
      /^\/atlas-construction\/[a-z-]+\.png$/.test(src) ||
      /^\/uploads\/question-images\/(?:[\w-]+\/)*[\w.-]+\.(?:png|jpe?g|webp|gif)$/i.test(src) ||
      /^data:image\/(?:png|jpe?g|webp|gif);base64,[a-z0-9+/]+=*$/i.test(src)
    ))
}

function formatQuestionText(content: any) {
  if (!content) return ''
  const text = content.text || content
  return text.replace(/\n/g, '<br>')
}

// 只在整组选项都带顺序编号时移除编号。
function formatOption(option: string, index: number, options: string[] = []): string {
  const label = (position: number) => new RegExp(`^${String.fromCharCode(65 + position)}[.．、]\\s*`)
  return options.length > 1 && options.every((text, position) => label(position).test(text))
    ? option.replace(label(index), '')
    : option
}

function parseFillBlankParts(text: string) {
  const parts: Array<{ type: string; content?: string; index?: number }> = []
  const regex = /[_＿]{2,}|□+/g
  let lastIndex = 0
  let blankIndex = 0
  let match
  
  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push({ type: 'text', content: text.slice(lastIndex, match.index) })
    }
    parts.push({ type: 'blank', index: blankIndex })
    blankIndex++
    lastIndex = match.index + match[0].length
  }
  
  if (lastIndex < text.length) {
    parts.push({ type: 'text', content: text.slice(lastIndex) })
  }
  
  if (blankIndex === 0) parts.push({ type: 'blank', index: 0 })
  return parts
}

// 初始化填空题答案数组
function initFillBlankAnswers() {
  submission.value?.questions?.forEach(q => {
    if (q.question_type === 'fill_blank') {
      const blankCount = parseFillBlankParts(q.content?.text || '').filter(part => part.type === 'blank').length
      if (blankCount > 0) {
        // 恢复已保存的答案
        if (answers.value[q.id] && Array.isArray(answers.value[q.id])) {
          fillBlankAnswers.value[q.id] = answers.value[q.id]
        } else {
          const saved = answers.value[q.id]
          fillBlankAnswers.value[q.id] = Array.from({ length: blankCount }, (_, index) =>
            index === 0 && typeof saved === 'string' ? saved : '')
        }
      }
    }
  })
}

// 获取填空题单个空的答案
function getFillBlankAnswer(questionId: string, index: number): string {
  const arr = fillBlankAnswers.value[questionId]
  return arr?.[index] || ''
}

// 设置填空题单个空的答案
function setFillBlankAnswer(questionId: string, index: number, value: string) {
  if (!fillBlankAnswers.value[questionId]) {
    fillBlankAnswers.value[questionId] = []
  }
  fillBlankAnswers.value[questionId][index] = value
  // 同步到 answers
  answers.value[questionId] = [...fillBlankAnswers.value[questionId]]
}


// 格式化正确答案
function formatCorrectAnswer(answer: any) {
  if (!answer) return ''
  if (answer.correct !== undefined) {
    if (typeof answer.correct === 'boolean') {
      return answer.correct ? '正确' : '错误'
    }
    return answer.correct
  }
  if (Array.isArray(answer)) {
    return answer.join('、')
  }
  return JSON.stringify(answer)
}

// 获取结果样式类
function getResultClass(isCorrect: number) {
  if (isCorrect === 1) return 'correct'
  if (isCorrect === 0) return 'wrong'
  return 'partial'
}

// 获取字数
function getWordCount(text: string) {
  return text?.length || 0
}

// 选择题选择
function selectOption(questionId: string, option: string) {
  answers.value[questionId] = option
}

// 判断题选择
function selectJudgment(questionId: string, value: boolean) {
  answers.value[questionId] = value
}

// 标记切换
function toggleMark(questionId: string) {
  if (markedQuestions.value.has(questionId)) {
    markedQuestions.value.delete(questionId)
  } else {
    markedQuestions.value.add(questionId)
  }
}

// 自信度标记切换（再次点击取消）
function toggleConfidence(questionId: string, level: string) {
  if (confidences.value[questionId] === level) {
    delete confidences.value[questionId]
  } else {
    confidences.value[questionId] = level
  }
}

// 存疑题（不会/模糊）统计与优先检查
const uncertainCount = computed(() => {
  const qs = submission.value?.questions || []
  return qs.filter(q =>
    confidences.value[q.id] === 'unknown'
    || confidences.value[q.id] === 'unsure'
    || confidences.value[q.id] === 'hesitant'
  ).length
})

// 按优先级跳转到下一道存疑题（不会 → 模糊）
function checkUncertain() {
  const qs = submission.value?.questions || []
  const unknownIdx = qs.map((q, i) => confidences.value[q.id] === 'unknown' ? i : -1).filter(i => i >= 0)
  const unsureIdx = qs.map((q, i) => confidences.value[q.id] === 'unsure' ? i : -1).filter(i => i >= 0)
  const hesitantIdx = qs.map((q, i) => confidences.value[q.id] === 'hesitant' ? i : -1).filter(i => i >= 0)
  const order = [...unknownIdx, ...unsureIdx, ...hesitantIdx]
  if (order.length === 0) return
  // 找到当前位置之后的下一个（按优先级序列循环）
  const pos = order.findIndex(i => i === currentIndex.value)
  const next = pos >= 0 ? order[(pos + 1) % order.length] : order[0]
  scrollToQuestion(next)
  const level = confidences.value[qs[next].id]
  const levelLabel = level === 'unknown' ? '不会' : level === 'hesitant' ? '犹豫' : '没底'
  ElMessage.info(`第 ${next + 1} 题（标记为「${levelLabel}」）`)
}

// 切到指定题目（一屏一题：切 index 并回到页顶，无需滚动定位）
function scrollToQuestion(index: number) {
  currentIndex.value = index
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

// 上一题/下一题
function prevQuestion() {
  if (currentIndex.value > 0) {
    scrollToQuestion(currentIndex.value - 1)
  }
}

function nextQuestion() {
  if (currentIndex.value < totalCount.value - 1) {
    scrollToQuestion(currentIndex.value + 1)
  }
}

// 格式化时间
function formatTime(seconds: number) {
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = seconds % 60
  if (h > 0) {
    return `${h}:${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`
  }
  return `${m}:${s.toString().padStart(2, '0')}`
}

// 启动计时器
function startTimer() {
  timer = setInterval(() => {
    elapsedSeconds.value++
  }, 1000)
}

// 停止计时器
function stopTimer() {
  if (timer) {
    clearInterval(timer)
    timer = null
  }
}

// 启动自动保存
function startAutoSave() {
  autoSaveTimer = setInterval(() => {
    if (!isSubmitted.value) {
      saveProgress(true)
    }
  }, 30000) // 30秒
}

// 停止自动保存
function stopAutoSave() {
  if (autoSaveTimer) {
    clearInterval(autoSaveTimer)
    autoSaveTimer = null
  }
}

// 保存进度
async function saveProgress(silent = false) {
  if (!submission.value || isSubmitted.value) return
  
  saving.value = true
  try {
    const answerList: AnswerSubmit[] = Object.entries(answers.value).map(([questionId, answer]) => ({
      question_id: questionId,
      answer,
      confidence: confidences.value[questionId] || null,
    }))
    
    await saveAnswers(submission.value.id, answerList)
    lastSaveTime.value = new Date().toLocaleTimeString()
    if (!silent) {
      ElMessage.success('保存成功')
    }
  } catch (error) {
    console.error('Failed to save:', error)
    if (!silent) {
      ElMessage.error('保存失败')
    }
  } finally {
    saving.value = false
  }
}

// 确认提交
async function confirmSubmit() {
  if (!submission.value) return
  
  const unanswered = totalCount.value - answeredCount.value
  let message = '确定要提交作业吗？提交后将无法修改。'
  if (unanswered > 0) {
    message = `还有 ${unanswered} 道题未作答，确定要提交吗？`
  } else if (uncertainCount.value > 0) {
    message = `还有 ${uncertainCount.value} 道题标记为「不会/模棱两可」，建议先点击「优先检查存疑题」复查，确定要提交吗？`
  }
  
  try {
    await ElMessageBox.confirm(message, '提示', {
      type: 'warning',
      confirmButtonText: '确定提交',
      cancelButtonText: '继续答题',
    })
    await submitAssignment()
  } catch {
    // 用户取消
  }
}

// 提交作业
async function submitAssignment() {
  if (!submission.value) return
  
  submitting.value = true
  stopTimer()
  stopAutoSave()
  
  try {
    const answerList: AnswerSubmit[] = Object.entries(answers.value).map(([questionId, answer]) => ({
      question_id: questionId,
      answer,
      confidence: confidences.value[questionId] || null,
    }))
    
    const result = await submitApi(submission.value.id, answerList)
    submission.value = result
    ElMessage.success('提交成功！')
    router.push(`/student/result/${submission.value.id}`)
  } catch (error) {
    console.error('Failed to submit:', error)
    ElMessage.error('提交失败')
    startTimer()
    startAutoSave()
  } finally {
    submitting.value = false
  }
}

// 返回
function goBack() {
  router.push('/student/assignments')
}

// 加载答题数据
async function loadSubmission() {
  loading.value = true
  try {
    submission.value = await getSubmission(route.params.id as string)
    
    // 恢复已保存的答案
    if (submission.value.answers) {
      for (const ans of submission.value.answers) {
        if (Array.isArray(ans.answer)) {
          fillBlankAnswers.value[ans.question_id] = ans.answer
        }
        answers.value[ans.question_id] = ans.answer
        // 恢复自信度标记
        if (ans.confidence) {
          confidences.value[ans.question_id] = ans.confidence
        }
      }
    }
    
    // 初始化填空题答案数组
    initFillBlankAnswers()
    
    // 恢复计时
    if (submission.value.time_spent) {
      elapsedSeconds.value = submission.value.time_spent
    }
    
    // 如果未提交，启动计时和自动保存
    if (!isSubmitted.value) {
      startTimer()
      startAutoSave()
    }
  } catch (error) {
    console.error('Failed to load submission:', error)
    ElMessage.error('加载作业失败')
  } finally {
    loading.value = false
  }
}

// 离开确认
onBeforeRouteLeave(async (_to, _from, next) => {
  if (isSubmitted.value) {
    next()
    return
  }
  
  try {
    await ElMessageBox.confirm(
      '作业尚未提交，离开后进度将保留，确定要离开吗？',
      '提示',
      {
        type: 'warning',
        confirmButtonText: '离开',
        cancelButtonText: '继续答题',
      }
    )
    await saveProgress(true)
    next()
  } catch {
    next(false)
  }
})

// 浏览器关闭前提示
function handleBeforeUnload(e: BeforeUnloadEvent) {
  if (!isSubmitted.value) {
    e.preventDefault()
    e.returnValue = ''
  }
}

// 监听滚动更新当前题目
function handleScroll() {
  const container = document.querySelector('.questions-area')
  if (!container) return
  
  const cards = document.querySelectorAll('.question-card')
  let found = false
  
  cards.forEach((card, index) => {
    const rect = card.getBoundingClientRect()
    if (!found && rect.top <= 200 && rect.bottom > 200) {
      currentIndex.value = index
      found = true
    }
  })
}

onMounted(() => {
  loadSubmission()
  window.addEventListener('beforeunload', handleBeforeUnload)
  window.addEventListener('scroll', handleScroll, true)
})

onUnmounted(() => {
  stopTimer()
  stopAutoSave()
  window.removeEventListener('beforeunload', handleBeforeUnload)
  window.removeEventListener('scroll', handleScroll)
})
</script>

<style scoped>
.do-assignment {
  min-height: 100vh;
  background: var(--bg-secondary);
}

.assignment-header {
  position: sticky;
  top: 0;
  z-index: 100;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 24px;
  background: var(--bg-primary);
  border-bottom: 1px solid var(--border-light);
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
}

.header-left {
  display: flex;
  align-items: center;
  gap: 16px;
}

.header-left h2 {
  margin: 0;
  font-size: 18px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 24px;
}

.progress-info {
  display: flex;
  align-items: center;
  gap: 12px;
}

.progress-text {
  font-size: 14px;
  color: var(--text-secondary);
}

.timer {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 16px;
  font-weight: 500;
  color: var(--color-primary);
}

.main-content {
  display: flex;
  padding: 20px;
  gap: 20px;
  max-width: 1400px;
  margin: 0 auto;
}

/* 导航面板 */
.nav-panel {
  width: 200px;
  background: var(--bg-primary);
  border-radius: 8px;
  padding: 16px;
  height: fit-content;
  position: sticky;
  top: 80px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
  transition: width 0.3s;
}

.nav-panel.collapsed {
  width: 48px;
  padding: 8px;
}

.nav-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  font-weight: 500;
  color: var(--text-primary);
}

.nav-grid {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 8px;
}

.nav-grid.mobile {
  grid-template-columns: repeat(6, 1fr);
}

.nav-item {
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  background: var(--bg-secondary);
  cursor: pointer;
  font-size: 14px;
  color: var(--text-secondary);
  position: relative;
  transition: all 0.2s;
}

.nav-item:hover {
  background: #e6e8eb;
}

.nav-item.active {
  background: var(--color-primary);
  color: #fff;
}

.nav-item.answered {
  background: #67c23a;
  color: #fff;
}

.nav-item.marked {
  background: #e6a23c;
  color: #fff;
}

.nav-item.unsure {
  background: #e6a23c;
  color: #fff;
}

.nav-item.unknown {
  background: #f56c6c;
  color: #fff;
}

.nav-item .mark-icon,
.nav-item .check-icon {
  position: absolute;
  font-size: 10px;
  top: -2px;
  right: -2px;
}

.nav-legend {
  display: flex;
  justify-content: space-between;
  margin-top: 12px;
  font-size: 12px;
  color: var(--text-secondary);
}

.nav-legend .dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-right: 4px;
  background: var(--bg-secondary);
}

.nav-legend .dot.answered {
  background: #67c23a;
}

.nav-legend .dot.marked {
  background: #e6a23c;
}

.nav-legend .dot.unsure {
  background: #e6a23c;
}

.nav-legend .dot.unknown {
  background: #f56c6c;
}

/* 自信度标记条 */
.confidence-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 4px;
  padding: 10px 14px;
  background: #f8f9fb;
  border-radius: 8px;
}

.confidence-label {
  font-size: 13px;
  color: var(--text-secondary);
  font-weight: 500;
}

.confidence-options {
  display: flex;
  gap: 8px;
}

.confidence-btn {
  padding: 4px 14px;
  border-radius: 14px;
  font-size: 13px;
  cursor: pointer;
  border: 1px solid #dcdfe6;
  color: var(--text-secondary);
  background: var(--bg-primary);
  transition: all 0.15s;
  user-select: none;
}

.confidence-btn:hover {
  border-color: var(--text-tertiary);
}

.confidence-btn.sure.active {
  background: #67c23a;
  border-color: #67c23a;
  color: #fff;
}

.confidence-btn.hesitant.active {
  background: #f0c040;
  border-color: #f0c040;
  color: #333;
}

.confidence-btn.unsure.active {
  background: #e6a23c;
  border-color: #e6a23c;
  color: #fff;
}

.confidence-btn.unknown.active {
  background: #f56c6c;
  border-color: #f56c6c;
  color: #fff;
}

.confidence-tip {
  font-size: 12px;
  color: var(--text-tertiary);
}

/* 题目区域 */
.questions-area {
  flex: 1;
  min-width: 0;
}

.question-card {
  background: var(--bg-primary);
  border-radius: 12px;
  padding: 24px;
  margin-bottom: 20px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
  transition: box-shadow 0.2s;
}

/* 一屏一题：单题卡片撑起最小高度，避免短题目时页面发空 */
.question-card.single {
  min-height: 420px;
}

.question-card:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.12);
}

.question-card.marked {
  border-left: 4px solid #e6a23c;
}

.question-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  padding-bottom: 12px;
  border-bottom: 1px solid #f0f2f5;
}

.question-info {
  display: flex;
  align-items: center;
  gap: 12px;
}

.question-number {
  font-weight: 600;
  font-size: 16px;
  color: var(--text-primary);
}

.question-score {
  color: var(--text-secondary);
  font-size: 14px;
}

.question-content {
  margin-bottom: 16px;
}

.question-text {
  font-size: 16px;
  line-height: 1.8;
  color: var(--text-primary);
  margin-bottom: 20px;
}

/* 选择题选项 */
.options {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.option-item {
  display: flex;
  align-items: center;
  padding: 14px 18px;
  border: 2px solid var(--border-light);
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.2s;
}

.option-item:hover {
  border-color: var(--text-tertiary);
  background: var(--bg-secondary);
}

.option-item.selected {
  border-color: var(--color-primary);
  background: #ecf5ff;
}

.option-item.correct {
  border-color: #67c23a;
  background: #f0f9eb;
}

.option-item.wrong {
  border-color: #f56c6c;
  background: #fef0f0;
}

.option-label {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--bg-secondary);
  margin-right: 14px;
  font-weight: 600;
  font-size: 14px;
}

.option-item.selected .option-label {
  background: var(--color-primary);
  color: #fff;
}

.option-text {
  flex: 1;
  font-size: 15px;
}

/* 判断题 */
.judgment-options {
  display: flex;
  gap: 24px;
}

.judgment-btn {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 32px;
  border: 2px solid #67c23a;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.2s;
  color: #67c23a;
}

.judgment-btn:hover {
  background: #f0f9eb;
}

.judgment-btn.wrong-btn {
  border-color: #f56c6c;
  color: #f56c6c;
}

.judgment-btn.wrong-btn:hover {
  background: #fef0f0;
}

.judgment-btn.selected {
  background: #67c23a;
  color: #fff;
}

.judgment-btn.wrong-btn.selected {
  background: #f56c6c;
  color: #fff;
}

.judgment-btn.correct {
  background: #67c23a;
  color: #fff;
}

.judgment-btn.wrong {
  background: #f56c6c;
  color: #fff;
}

.judgment-btn span {
  margin-top: 8px;
  font-size: 16px;
  font-weight: 500;
}

/* 填空题 */
.fill-blank-content {
  font-size: 16px;
  line-height: 2.2;
}

.fill-input {
  display: inline-block;
  width: 120px;
  margin: 0 4px;
  vertical-align: middle;
}

.correct-answer-box {
  margin-top: 16px;
  padding: 12px 16px;
  background: #f0f9eb;
  border-radius: 8px;
  font-size: 14px;
}

.correct-answer-box .label {
  color: var(--text-secondary);
}

.correct-answer-box .answer {
  color: #67c23a;
  font-weight: 500;
}

/* 简答题 */
.short-answer .word-count {
  text-align: right;
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 8px;
}

/* 批改结果 */
.grading-result {
  margin-top: 20px;
  padding: 16px;
  background: var(--bg-secondary);
  border-radius: 8px;
}

.result-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 500;
}

.result-header.correct {
  color: #67c23a;
}

.result-header.wrong {
  color: #f56c6c;
}

.result-header.partial {
  color: #e6a23c;
}

.result-score {
  margin-left: auto;
}

.feedback {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-top: 12px;
  padding: 12px;
  background: var(--bg-primary);
  border-radius: 6px;
  font-size: 14px;
  color: var(--text-secondary);
}

/* 底部操作栏 */
.action-bar {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 24px;
  background: var(--bg-primary);
  border-top: 1px solid var(--border-light);
  box-shadow: 0 -2px 8px rgba(0, 0, 0, 0.08);
  z-index: 100;
}

.action-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.save-time {
  font-size: 12px;
  color: var(--text-secondary);
}

.action-center {
  display: flex;
  align-items: center;
  gap: 12px;
}

.center-progress {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-secondary);
  min-width: 56px;
  text-align: center;
}

/* 移动端导航 */
.mobile-nav {
  display: none;
  position: fixed;
  bottom: 80px;
  right: 20px;
  z-index: 99;
  align-items: center;
  gap: 8px;
  padding: 8px 16px;
  background: var(--bg-primary);
  border-radius: 20px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.15);
}

/* 响应式 */
@media (max-width: 768px) {
  .nav-panel {
    display: none;
  }
  
  .mobile-nav {
    display: flex;
    bottom: calc(88px + env(safe-area-inset-bottom));
  }
  
  .main-content {
    padding: 12px;
    padding-bottom: calc(140px + env(safe-area-inset-bottom));
  }
  
  .question-card {
    padding: 16px;
  }
  
  .action-bar {
    padding: 10px 12px;
    padding-bottom: calc(10px + env(safe-area-inset-bottom));
    flex-wrap: wrap;
    gap: 8px;
  }
  
  .action-center {
    display: none;
  }
  
  .header-right .progress-info .el-progress {
    display: none;
  }

  /* 顶部信息栏压缩 */
  .assignment-header {
    padding: 8px 12px;
    flex-wrap: wrap;
    gap: 4px;
  }

  .header-left {
    gap: 8px;
  }

  .header-left h2 {
    font-size: 15px;
    max-width: 45vw;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .header-right {
    gap: 12px;
  }

  .timer {
    font-size: 14px;
  }

  /* 保存时间提示隐藏，节省空间 */
  .save-time {
    display: none;
  }

  .action-left {
    gap: 8px;
  }

  /* 选项触控优化 */
  .option-item {
    padding: 12px 14px;
  }

  .judgment-options {
    gap: 12px;
  }

  .judgment-btn {
    padding: 20px;
  }

  .question-text {
    font-size: 15px;
  }

  .fill-input {
    width: 100px;
  }

  .confidence-tip {
    display: none;
  }
}
</style>
