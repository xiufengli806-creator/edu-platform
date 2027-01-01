<template>
  <div class="assignment-result">
    <el-card v-if="loading" v-loading="loading" style="min-height: 400px" />
    
    <template v-else-if="submission">
      <!-- 结果概览 -->
      <el-card class="result-overview">
        <div class="score-section">
          <div v-if="submission.status === 'graded'" class="score-circle" :class="scoreClass">
            <span class="score-value">{{ submission.total_score }}</span>
            <span class="score-max">/ {{ submission.max_score }}</span>
          </div>
          <div class="score-info">
            <h2>{{ submission.assignment_title }}</h2>
            <p>{{ submission.exam_title }}</p>
            <p v-if="submission.status === 'submitted'">
              {{ submission.teacher_comment ? '教师已反馈' : '已提交，等待教师批阅' }}
            </p>
            <p class="submit-time">提交时间: {{ formatTime(submission.submitted_at) }}</p>
            <p class="time-spent" v-if="submission.time_spent">
              答题用时: {{ formatDuration(submission.time_spent) }}
            </p>
          </div>
        </div>
        
        <div class="stats-section">
          <div class="stat-item correct">
            <span class="stat-value">{{ correctCount }}</span>
            <span class="stat-label">正确</span>
          </div>
          <div class="stat-item wrong">
            <span class="stat-value">{{ wrongCount }}</span>
            <span class="stat-label">错误</span>
          </div>
          <div class="stat-item">
            <span class="stat-value">{{ partialCount }}</span>
            <span class="stat-label">部分正确</span>
          </div>
          <div class="stat-item false-mastery" v-if="falseMasteryCount > 0">
            <span class="stat-value">{{ falseMasteryCount }}</span>
            <span class="stat-label">自信但答错</span>
          </div>
          <div class="stat-item lucky" v-if="luckyGuessCount > 0">
            <span class="stat-value">{{ luckyGuessCount }}</span>
            <span class="stat-label">蒙对</span>
          </div>
          <div class="stat-item">
            <span class="stat-value">{{ submission.attempt }}</span>
            <span class="stat-label">尝试次数</span>
          </div>
        </div>
        
        <!-- 认知诊断提示 -->
        <el-alert
          v-if="falseMasteryCount > 0"
          type="warning"
          :closable="false"
          show-icon
          style="margin-top: 16px"
        >
          有 {{ falseMasteryCount }} 道题你标记为「确认会」却答错了——这是最需要警惕的信号，可能存在概念混淆，强烈建议逐题查看AI分析。
        </el-alert>
      </el-card>
      
      <el-card v-if="submission.questions.filter(q => q.question_type === 'essay').length === 1 && submission.questions.some(q => q.oral_recording_enabled)">
        <template #header>朗读与口语录音</template>
        <OralRecording :submission-id="submission.id" editable />
        <OralRecording v-if="essayRevision" :submission-id="submission.id" revision editable />
      </el-card>

      <el-card v-if="submission.questions.filter(q => q.question_type === 'essay').length === 1 && submission.questions.some(q => q.artifact_attachment_enabled)">
        <template #header>作品附件</template>
        <SubmissionArtifact :submission-id="submission.id" editable />
        <SubmissionArtifact v-if="essayRevision" :submission-id="submission.id" revision editable />
      </el-card>

      <el-card v-if="submission.teacher_comment">
        <template #header>教师反馈</template>
        <p style="white-space: pre-wrap">{{ submission.teacher_comment }}</p>
        <template v-if="essayRevision">
          <h3>已提交的修改稿</h3>
          <p style="white-space: pre-wrap">{{ essayRevision.text }}</p>
          <h3 v-if="essayRevision.feedback">修改稿复评</h3>
          <p v-if="essayRevision.feedback" style="white-space: pre-wrap">{{ essayRevision.feedback }}</p>
        </template>
        <el-form v-else-if="essayAnswer && submission.status === 'submitted'" label-position="top">
          <el-form-item label="修改稿">
            <el-input v-model="revisionText" type="textarea" :rows="8" maxlength="4000" show-word-limit />
          </el-form-item>
          <el-button type="primary" :loading="savingRevision"
            :disabled="!revisionText.trim() || revisionText.trim() === String(essayAnswer.answer).trim()"
            @click="saveRevision">提交修改稿</el-button>
        </el-form>

      </el-card>

      <!-- 错题汇总 -->
      <el-card v-if="wrongQuestions.length > 0" class="wrong-summary">
        <template #header>
          <div class="card-header">
            <span class="title">
              <el-icon><Warning /></el-icon>
              错题汇总
            </span>
            <el-button type="primary" size="small" @click="retryWrongQuestions">
              <el-icon><Refresh /></el-icon>
              错题重练
            </el-button>
          </div>
        </template>
        
        <div class="wrong-list">
          <div
            v-for="question in wrongQuestions"
            :key="question.id"
            class="wrong-item"
          >
            <div class="wrong-header">
              <span class="question-number">第 {{ question.order_num }} 题</span>
              <el-tag size="small" :type="getQuestionTypeTag(question.question_type)">
                {{ getQuestionTypeText(question.question_type) }}
              </el-tag>
              <span class="score-loss">-{{ question.max_score - (question.score || 0) }}分</span>
            </div>
            <div class="wrong-content">
              {{ truncateText((question.content?.text as string) || '', 100) }}
            </div>
            <div class="wrong-answers">
              <div class="answer-row">
                <span class="label your-answer">你的答案:</span>
                <span class="value wrong-text">{{ formatStudentAnswer(question) }}</span>
              </div>
              <div class="answer-row">
                <span class="label correct-answer">正确答案:</span>
                <span class="value correct-text">{{ formatCorrectAnswer(question.correct_answer) }}</span>
              </div>
            </div>
            <el-button link type="primary" @click="viewQuestionDetail(question)">
              查看详情
            </el-button>
          </div>
        </div>
      </el-card>
      
      <!-- 题目详情 -->
      <el-card class="questions-detail">
        <template #header>
          <div class="card-header">
            <span>全部题目</span>
            <el-radio-group v-model="filterType" size="small">
              <el-radio-button value="all">全部</el-radio-button>
              <el-radio-button value="wrong">只看错题</el-radio-button>
              <el-radio-button value="correct">只看正确</el-radio-button>
              <el-radio-button value="false_mastery">自信但错</el-radio-button>
              <el-radio-button value="uncertain">存疑题</el-radio-button>
            </el-radio-group>
          </div>
        </template>
        
        <div
          v-for="(question, index) in filteredQuestions"
          :key="question.id"
          class="question-result"
          :class="{ 
            correct: question.is_correct === 1, 
            wrong: question.is_correct === 0,
            partial: question.is_correct === 2
          }"
        >
          <div class="question-header">
            <span class="question-number">{{ index + 1 }}.</span>
            <el-tag size="small" :type="getQuestionTypeTag(question.question_type)">
              {{ getQuestionTypeText(question.question_type) }}
            </el-tag>
            <el-tag
              v-if="question.confidence"
              size="small"
              :type="confTagType(question.confidence)"
              effect="plain"
            >
              {{ confLabel(question.confidence) }}
            </el-tag>
            <el-tag
              v-if="matrixLabel(question)"
              size="small"
              :type="matrixTagType(question)"
              effect="dark"
            >
              {{ matrixLabel(question) }}
            </el-tag>
            <el-button
              size="small"
              :type="needDiagnosisHint(question) ? 'warning' : 'primary'"
              link
              @click="openDiagnosis(question)"
            >
              <el-icon><MagicStick /></el-icon>
              AI分析{{ needDiagnosisHint(question) ? '（建议查看）' : '' }}
            </el-button>
            <span class="score-tag" :class="{ 'score-wrong': question.is_correct === 0 }">
              {{ question.question_type === 'essay' && submission.status === 'submitted' ? '待批阅' : `${question.score} / ${question.max_score}分` }}
            </span>
            <el-icon v-if="question.is_correct === 1" class="result-icon correct"><CircleCheck /></el-icon>
            <el-icon v-else-if="question.is_correct === 0" class="result-icon wrong"><CircleClose /></el-icon>
            <el-icon v-else class="result-icon partial"><Remove /></el-icon>
          </div>
          
          <div class="question-content">
            <p v-if="question.content?.text" v-html="formatQuestionText((question.content?.text as string) || '')"></p>
            
            <!-- 选择题选项 -->
            <div v-if="question.question_type === 'choice'" class="options-review">
              <div
                v-for="(option, optIndex) in question.content.options"
                :key="optIndex"
                class="option-review"
                :class="{
                  selected: question.student_answer === String.fromCharCode(65 + optIndex),
                  correct: question.correct_answer?.correct === String.fromCharCode(65 + optIndex),
                  wrong: question.student_answer === String.fromCharCode(65 + optIndex) && question.is_correct === 0
                }"
              >
                <span class="option-label">{{ String.fromCharCode(65 + optIndex) }}.</span>
                <span class="option-text">{{ option }}</span>
              </div>
            </div>
            
            <!-- 判断题 -->
            <div v-else-if="question.question_type === 'judgment'" class="judgment-review">
              <div class="judgment-result" :class="{ correct: question.is_correct === 1, wrong: question.is_correct === 0 }">
                你的答案: {{ formatJudgmentAnswer(question.student_answer) }}
              </div>
              <div class="judgment-correct">
                正确答案: {{ question.correct_answer?.correct === true ? '正确' : '错误' }}
              </div>
            </div>
          </div>
          
          <div class="answer-section">
            <div v-if="question.question_type !== 'choice' && question.question_type !== 'judgment'" class="student-answer">
              <span class="label">你的答案:</span>
              <span :class="{ wrong: question.is_correct === 0 }">
                {{ question.student_answer || '未作答' }}
              </span>
            </div>
            <div v-if="question.is_correct !== 1 && question.question_type !== 'judgment' && question.question_type !== 'essay'" class="correct-answer">
              <span class="label">正确答案:</span>
              <span>{{ formatCorrectAnswer(question.correct_answer) }}</span>
            </div>
            <div v-if="question.feedback" class="feedback">
              <el-icon><InfoFilled /></el-icon>
              <span>{{ question.feedback }}</span>
            </div>
          </div>
        </div>
      </el-card>
      
      <!-- 定卡点闭环入口 -->
      <el-card class="checkpoint-card" shadow="never">
        <template #header>定一个可验证卡点（作业复盘）</template>
        <el-input
          v-model="checkpointStatement"
          type="textarea"
          :rows="2"
          maxlength="200"
          show-word-limit
          placeholder="例如：应用题不会设未知数；这道对了但是没底"
        />
        <div style="margin-top: 10px; display: flex; gap: 10px; justify-content: flex-end; align-items: center">
          <el-select v-model="checkpointSubject" clearable placeholder="学科" style="width: 120px">
            <el-option label="数学" value="MA" />
            <el-option label="英语" value="EN" />
            <el-option label="语文" value="ZH" />
            <el-option label="物理" value="PH" />
            <el-option label="化学" value="CH" />
          </el-select>
          <el-button type="success" :loading="startingLoop" @click="startCheckpointLoop">
            定卡点并启动闭环
          </el-button>
        </div>
      </el-card>

      <!-- 操作按钮 -->
      <div class="action-section">
        <el-button @click="goBack">返回列表</el-button>
        <el-button type="primary" @click="viewMistakes">查看错题本</el-button>
        <el-button v-if="wrongQuestions.length > 0" type="warning" @click="retryWrongQuestions">
          错题重练
        </el-button>
      </div>
    </template>
    
    <!-- 题目详情弹窗 -->
    <el-dialog v-model="showDetailDialog" title="题目详情" width="600px">
      <div v-if="selectedQuestion" class="detail-content">
        <div class="detail-header">
          <el-tag :type="getQuestionTypeTag(selectedQuestion.question_type)">
            {{ getQuestionTypeText(selectedQuestion.question_type) }}
          </el-tag>
          <span class="detail-score">{{ selectedQuestion.score }} / {{ selectedQuestion.max_score }}分</span>
        </div>
        <div class="detail-question">
          {{ selectedQuestion.content?.text }}
        </div>
        <div class="detail-answers">
          <div class="detail-row">
            <span class="label">你的答案:</span>
            <span class="value wrong">{{ formatStudentAnswer(selectedQuestion) }}</span>
          </div>
          <div class="detail-row">
            <span class="label">正确答案:</span>
            <span class="value correct">{{ formatCorrectAnswer(selectedQuestion.correct_answer) }}</span>
          </div>
        </div>
        <div v-if="selectedQuestion.feedback" class="detail-feedback">
          <span class="label">解析:</span>
          <p>{{ selectedQuestion.feedback }}</p>
        </div>
      </div>
    </el-dialog>
    
    <!-- AI认知诊断弹窗 -->
    <el-dialog v-model="showDiagnosisDialog" title="AI认知诊断" width="720px" top="5vh">
      <div v-if="diagnosisQuestion" class="diagnosis-content">
        <!-- 题目回顾 -->
        <div class="diag-question-box">
          <div class="diag-q-header">
            <el-tag size="small" :type="getQuestionTypeTag(diagnosisQuestion.question_type)">
              {{ getQuestionTypeText(diagnosisQuestion.question_type) }}
            </el-tag>
            <el-tag v-if="diagnosisQuestion.confidence" size="small" :type="confTagType(diagnosisQuestion.confidence)" effect="plain">
              当时标记：{{ confLabel(diagnosisQuestion.confidence) }}
            </el-tag>
            <el-tag size="small" :type="diagnosisQuestion.is_correct === 1 ? 'success' : 'danger'">
              {{ diagnosisQuestion.is_correct === 1 ? '答对' : diagnosisQuestion.is_correct === 2 ? '部分正确' : '答错' }}
            </el-tag>
          </div>
          <p class="diag-q-text">{{ diagnosisQuestion.content?.text }}</p>
        </div>
        
        <!-- 加载中 -->
        <div v-if="diagnosisLoading" class="diag-loading">
          <el-icon class="is-loading" :size="28"><Loading /></el-icon>
          <p>AI正在分析你的作答情况，预计需要10-20秒...</p>
        </div>
        
        <!-- 诊断报告 -->
        <div v-else-if="diagnosisContent" class="diag-report">
          <div v-if="diagnosisContent.cognitive_diagnosis" class="diag-section highlight">
            <h4>认知诊断</h4>
            <p>{{ diagnosisContent.cognitive_diagnosis }}</p>
          </div>
          <div v-if="diagnosisContent.reading_guide" class="diag-section">
            <h4>读题指导</h4>
            <p>{{ diagnosisContent.reading_guide }}</p>
          </div>
          <div v-if="diagnosisContent.solution_ideas" class="diag-section">
            <h4>解题思路</h4>
            <p>{{ diagnosisContent.solution_ideas }}</p>
          </div>
          <div v-if="diagnosisContent.standard_process" class="diag-section">
            <h4>标准解题过程</h4>
            <p>{{ diagnosisContent.standard_process }}</p>
          </div>
          <div v-if="diagnosisContent.knowledge_points?.length" class="diag-section">
            <h4>涉及知识点</h4>
            <el-tag
              v-for="kp in diagnosisContent.knowledge_points"
              :key="kp"
              size="small"
              style="margin-right: 8px"
            >{{ kp }}</el-tag>
          </div>
          <div v-if="diagnosisContent.suggestions" class="diag-section">
            <h4>后续建议</h4>
            <p>{{ diagnosisContent.suggestions }}</p>
          </div>
          <el-alert
            v-if="diagnosisContent.add_to_mistakes"
            type="warning"
            :closable="false"
            show-icon
          >
            AI建议将本题纳入错题本重点复习
          </el-alert>
        </div>
        
        <!-- 生成失败 -->
        <div v-else class="diag-error">
          <el-empty description="诊断报告生成失败，请重试" :image-size="80">
            <el-button type="primary" @click="loadDiagnosis(diagnosisQuestion, true)">重新生成</el-button>
          </el-empty>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import OralRecording from '@/components/assignments/OralRecording.vue'
import SubmissionArtifact from '@/components/assignments/SubmissionArtifact.vue'
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Warning, Refresh, CircleCheck, CircleClose, Remove, InfoFilled, MagicStick, Loading } from '@element-plus/icons-vue'
import { getSubmission, generateDiagnosis, submitEssayRevision, type SubmissionDetail, type DiagnosisContent } from '@/api/submissions'
import { createCheckpoint } from '@/api/learningLoops'

interface QuestionData {
  id: string
  order_num?: number
  question_type: string
  content: any
  student_answer: any
  correct_answer: any
  score?: number
  max_score: number
  is_correct?: number
  feedback?: string
  confidence?: string | null
}

const route = useRoute()
const router = useRouter()
const submission = ref<SubmissionDetail | null>(null)
const revisionText = ref('')
const savingRevision = ref(false)
const essayAnswer = computed(() => {
  const essays = submission.value?.questions.filter(question => question.question_type === 'essay')
  if (essays?.length !== 1) return undefined
  return submission.value?.answers?.find(answer => answer.question_id === essays[0].id)
})
const essayRevision = computed(() => essayAnswer.value?.essay_revision)

async function saveRevision() {
  const current = submission.value
  const answer = essayAnswer.value
  if (!current?.teacher_comment || !answer || savingRevision.value) return
  savingRevision.value = true
  try {
    answer.essay_revision = await submitEssayRevision(current.id, revisionText.value, current.teacher_comment)
    ElMessage.success('修改稿已提交')
  } catch {
    ElMessage.error('修改稿未提交，请检查反馈是否已更新')
  } finally {
    savingRevision.value = false
  }
}

const loading = ref(true)
const filterType = ref<'all' | 'wrong' | 'correct' | 'false_mastery' | 'uncertain'>('all')
const showDetailDialog = ref(false)
const selectedQuestion = ref<QuestionData | null>(null)
const checkpointStatement = ref('')
const checkpointSubject = ref<string | undefined>(undefined)

function mapExamSubject(raw: string | null | undefined): string | undefined {
  if (!raw) return undefined
  const s = raw.trim()
  const upper = s.toUpperCase()
  const table: Record<string, string> = {
    MA: 'MA', MATH: 'MA', MATHEMATICS: 'MA', 数学: 'MA',
    EN: 'EN', ENG: 'EN', ENGLISH: 'EN', 英语: 'EN', 外语: 'EN',
    ZH: 'ZH', CHINESE: 'ZH', 语文: 'ZH',
    PH: 'PH', PHYSICS: 'PH', 物理: 'PH',
    CH: 'CH', CHEMISTRY: 'CH', 化学: 'CH',
  }
  return table[upper] || table[s] || undefined
}
const startingLoop = ref(false)

// AI诊断相关
const showDiagnosisDialog = ref(false)
const diagnosisLoading = ref(false)
const diagnosisContent = ref<DiagnosisContent | null>(null)
const diagnosisQuestion = ref<QuestionData | null>(null)
const diagnosisCache = ref<Record<string, DiagnosisContent>>({})

const scoreClass = computed(() => {
  if (!submission.value) return ''
  const ratio = submission.value.total_score / submission.value.max_score
  if (ratio >= 0.8) return 'excellent'
  if (ratio >= 0.6) return 'good'
  return 'need-improve'
})

const correctCount = computed(() => {
  if (!submission.value) return 0
  return submission.value.questions.filter(q => q.is_correct === 1).length
})

const wrongCount = computed(() => {
  if (!submission.value) return 0
  return submission.value.questions.filter(q => q.is_correct === 0).length
})

const partialCount = computed(() => {
  if (!submission.value) return 0
  return submission.value.questions.filter(q => q.is_correct === 2).length
})

const wrongQuestions = computed(() => {
  if (!submission.value) return []
  return submission.value.questions.filter(q => q.is_correct === 0)
})

// 认知矩阵统计: 自信但答错（假会信号，仅统计明确标记"确认会"的）
const falseMasteryCount = computed(() => {
  if (!submission.value) return 0
  return submission.value.questions.filter(q =>
    q.is_correct === 0 && q.confidence === 'sure'
  ).length
})

// 蒙对: 标记"不会"但答对
const luckyGuessCount = computed(() => {
  if (!submission.value) return 0
  return submission.value.questions.filter(q =>
    q.is_correct === 1 && q.confidence === 'unknown'
  ).length
})

const filteredQuestions = computed(() => {
  if (!submission.value) return []
  if (filterType.value === 'wrong') {
    return submission.value.questions.filter(q => q.is_correct === 0)
  }
  if (filterType.value === 'correct') {
    return submission.value.questions.filter(q => q.is_correct === 1)
  }
  if (filterType.value === 'false_mastery') {
    return submission.value.questions.filter(q =>
      q.is_correct === 0 && q.confidence === 'sure'
    )
  }
  if (filterType.value === 'uncertain') {
    return submission.value.questions.filter(q =>
      q.confidence === 'unsure' || q.confidence === 'unknown'
    )
  }
  return submission.value.questions
})

// ============ 认知矩阵辅助 ============

function confLabel(conf: string | null | undefined): string {
  const map: Record<string, string> = {
    sure: '确定',
    hesitant: '犹豫',
    unsure: '没底',
    unknown: '不会',
  }
  return conf ? map[conf] || conf : ''
}

function confTagType(conf: string | null | undefined): 'success' | 'warning' | 'danger' | 'info' {
  const map: Record<string, 'success' | 'warning' | 'danger'> = {
    sure: 'success', unsure: 'warning', unknown: 'danger',
  }
  return conf ? map[conf] || 'info' : 'info'
}

// 认知矩阵标签: 结合对错和自信度
function matrixLabel(q: QuestionData): string {
  const conf = q.confidence || 'sure'
  if (q.is_correct === 0 && conf === 'sure') return q.confidence ? '自信但答错' : ''
  if (q.is_correct === 1 && conf === 'unknown') return '蒙对'
  if (q.is_correct === 1 && conf === 'unsure') return '答对但存疑'
  if (q.is_correct === 0 && conf === 'unknown') return '知识空白'
  if (q.is_correct === 0 && conf === 'unsure') return '模糊区'
  return ''
}

function matrixTagType(q: QuestionData): 'success' | 'warning' | 'danger' | 'info' {
  const label = matrixLabel(q)
  if (label === '自信但答错') return 'danger'
  if (label === '蒙对' || label === '知识空白') return 'danger'
  if (label === '答对但存疑' || label === '模糊区') return 'warning'
  return 'info'
}

// 是否提示"建议查看AI分析"（模糊/不会的题、或自信但答错）
function needDiagnosisHint(q: QuestionData): boolean {
  if (q.confidence === 'unsure' || q.confidence === 'hesitant' || q.confidence === 'unknown') return true
  if (q.is_correct === 0 && q.confidence === 'sure') return true
  return false
}

// 打开AI诊断弹窗
function openDiagnosis(q: QuestionData) {
  diagnosisQuestion.value = q
  showDiagnosisDialog.value = true
  loadDiagnosis(q)
}

// 加载诊断（前端缓存 → 后端缓存 → AI生成）
async function loadDiagnosis(q: QuestionData | null, force = false) {
  if (!q || !submission.value) return
  
  // 前端缓存
  if (!force && diagnosisCache.value[q.id]) {
    diagnosisContent.value = diagnosisCache.value[q.id]
    return
  }
  
  diagnosisLoading.value = true
  diagnosisContent.value = null
  try {
    const result = await generateDiagnosis(submission.value.id, q.id)
    if (result.exists && result.content) {
      diagnosisContent.value = result.content
      diagnosisCache.value[q.id] = result.content
    }
  } catch (error: any) {
    console.error('Failed to load diagnosis:', error)
    ElMessage.error(error?.response?.data?.detail || 'AI诊断生成失败')
  } finally {
    diagnosisLoading.value = false
  }
}

function formatTime(time: string | null) {
  if (!time) return '-'
  return new Date(time).toLocaleString('zh-CN')
}

function formatDuration(seconds: number) {
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = seconds % 60
  if (h > 0) {
    return `${h}小时${m}分${s}秒`
  }
  if (m > 0) {
    return `${m}分${s}秒`
  }
  return `${s}秒`
}

function formatQuestionText(text: string) {
  return text?.replace(/\n/g, '<br>') || ''
}

function truncateText(text: string, maxLength: number) {
  if (!text) return ''
  return text.length > maxLength ? text.slice(0, maxLength) + '...' : text
}

function getQuestionTypeTag(type: string): 'primary' | 'success' | 'warning' | 'info' | 'danger' {
  const map: Record<string, 'primary' | 'success' | 'warning' | 'info' | 'danger'> = {
    choice: 'primary',
    judgment: 'success',
    fill_blank: 'warning',
    short_answer: 'info',
  }
  return map[type] || 'info'
}

function getQuestionTypeText(type: string) {
  const map: Record<string, string> = {
    choice: '选择题',
    judgment: '判断题',
    fill_blank: '填空题',
    short_answer: '简答题',
  }
  return map[type] || type
}

function formatStudentAnswer(question: QuestionData): string {
  const answer = question.student_answer
  if (answer === undefined || answer === null) return '未作答'
  if (question.question_type === 'judgment') {
    return answer === true ? '正确' : '错误'
  }
  if (Array.isArray(answer)) {
    return answer.join('、') || '未作答'
  }
  return String(answer)
}

function formatJudgmentAnswer(answer: any): string {
  if (answer === true || answer === 'true') return '正确'
  if (answer === false || answer === 'false') return '错误'
  return '未作答'
}

function formatCorrectAnswer(answer: any): string {
  if (!answer) return ''
  if (answer.correct !== undefined) {
    if (typeof answer.correct === 'boolean') {
      return answer.correct ? '正确' : '错误'
    }
    return String(answer.correct)
  }
  if (Array.isArray(answer)) {
    return answer.join('、')
  }
  if (typeof answer === 'string') return answer
  return JSON.stringify(answer)
}

function viewQuestionDetail(question: QuestionData) {
  selectedQuestion.value = question
  showDetailDialog.value = true
}

function retryWrongQuestions() {
  // 跳转到错题重练页面，传递错题ID
  const wrongIds = wrongQuestions.value.map(q => q.id).join(',')
  router.push({
    path: '/student/mistakes',
    query: { retry: wrongIds }
  })
}

async function loadSubmission() {
  loading.value = true
  try {
    submission.value = await getSubmission(route.params.id as string)
    if (!checkpointSubject.value) {
      checkpointSubject.value = mapExamSubject(submission.value?.exam_subject)
    }
  } catch (error) {
    console.error('Failed to load submission:', error)
    ElMessage.error('加载结果失败')
  } finally {
    loading.value = false
  }
}

async function startCheckpointLoop() {
  const stmt = checkpointStatement.value.trim()
  if (!stmt) {
    ElMessage.warning('请先写清一个可验证的卡点')
    return
  }
  const subject =
    checkpointSubject.value ||
    mapExamSubject(submission.value?.exam_subject) ||
    undefined
  if (!subject) {
    ElMessage.warning('请选择学科，否则闭环入口会落到泛推荐页')
  }
  startingLoop.value = true
  try {
    await createCheckpoint({
      statement: stmt,
      subject,
      checkpoint_type: 'concept',
      source: 'assignment',
      source_ref: submission.value?.id,
    })
    ElMessage.success('卡点已创建，闭环已启动')
    checkpointStatement.value = ''
    router.push({ name: 'StudentLearningLoops' })
  } catch {
    ElMessage.error('创建卡点失败')
  } finally {
    startingLoop.value = false
  }
}

function goBack() {
  router.push('/student/assignments')
}

function viewMistakes() {
  router.push('/student/mistakes')
}

onMounted(() => {
  loadSubmission()
})
</script>

<style scoped>
.assignment-result {
  padding: 20px;
  max-width: 1000px;
  margin: 0 auto;
}

.result-overview {
  margin-bottom: 20px;
}

.score-section {
  display: flex;
  align-items: center;
  gap: 30px;
  margin-bottom: 20px;
}

.score-circle {
  width: 120px;
  height: 120px;
  border-radius: 50%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #fff;
}

.score-circle.excellent {
  background: linear-gradient(135deg, #67c23a, #85ce61);
}

.score-circle.good {
  background: linear-gradient(135deg, var(--color-primary), #66b1ff);
}

.score-circle.need-improve {
  background: linear-gradient(135deg, #f56c6c, #f78989);
}

.score-value {
  font-size: 36px;
  font-weight: bold;
}

.score-max {
  font-size: 14px;
}

.score-info h2 {
  margin: 0 0 10px 0;
}

.score-info p {
  margin: 5px 0;
  color: var(--text-secondary);
}

.submit-time, .time-spent {
  font-size: 13px;
  color: var(--text-tertiary);
}

.stats-section {
  display: flex;
  gap: 40px;
  padding-top: 20px;
  border-top: 1px solid var(--border-light);
}

.stat-item {
  text-align: center;
}

.stat-item.correct .stat-value {
  color: #67c23a;
}

.stat-item.wrong .stat-value {
  color: #f56c6c;
}

.stat-item.false-mastery .stat-value {
  color: #e6491f;
}

.stat-item.lucky .stat-value {
  color: #e6a23c;
}

.stat-value {
  display: block;
  font-size: 28px;
  font-weight: bold;
  color: var(--color-primary);
}

.stat-label {
  font-size: 14px;
  color: var(--text-secondary);
}

/* 错题汇总 */
.wrong-summary {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-header .title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 500;
}

.wrong-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.wrong-item {
  padding: 16px;
  background: #fef0f0;
  border-radius: 8px;
  border-left: 3px solid #f56c6c;
}

.wrong-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
}

.wrong-header .question-number {
  font-weight: 600;
}

.wrong-header .score-loss {
  color: #f56c6c;
  font-weight: 500;
}

.wrong-content {
  font-size: 14px;
  color: var(--text-secondary);
  margin-bottom: 10px;
  line-height: 1.5;
}

.wrong-answers {
  display: flex;
  gap: 24px;
  font-size: 13px;
}

.answer-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.answer-row .label {
  color: var(--text-secondary);
}

.answer-row .value.wrong-text {
  color: #f56c6c;
}

.answer-row .value.correct-text {
  color: #67c23a;
}

/* 题目详情 */
.questions-detail {
  margin-bottom: 20px;
}

.question-result {
  padding: 20px;
  margin-bottom: 15px;
  background: #f9f9f9;
  border-radius: 8px;
  border-left: 4px solid var(--border-light);
}

.question-result.correct {
  border-left-color: #67c23a;
}

.question-result.wrong {
  border-left-color: #f56c6c;
}

.question-result.partial {
  border-left-color: #e6a23c;
}

.question-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
}

.question-number {
  font-weight: bold;
}

.score-tag {
  margin-left: auto;
  color: var(--text-secondary);
}

.score-tag.score-wrong {
  color: #f56c6c;
}

.result-icon {
  font-size: 20px;
}

.result-icon.correct {
  color: #67c23a;
}

.result-icon.wrong {
  color: #f56c6c;
}

.result-icon.partial {
  color: #e6a23c;
}

.question-content p {
  margin: 0 0 12px 0;
  line-height: 1.6;
}

/* 选项回顾 */
.options-review {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 12px;
}

.option-review {
  padding: 10px 14px;
  background: var(--bg-primary);
  border-radius: 6px;
  border: 1px solid var(--border-light);
}

.option-review.selected {
  border-color: var(--color-primary);
  background: #ecf5ff;
}

.option-review.correct {
  border-color: #67c23a;
  background: #f0f9eb;
}

.option-review.wrong {
  border-color: #f56c6c;
}

.option-label {
  font-weight: 500;
  margin-right: 8px;
}

/* 判断题回顾 */
.judgment-review {
  display: flex;
  gap: 20px;
  margin-bottom: 12px;
}

.judgment-result, .judgment-correct {
  padding: 8px 16px;
  background: var(--bg-primary);
  border-radius: 6px;
}

.judgment-result.wrong {
  color: #f56c6c;
}

.judgment-correct {
  color: #67c23a;
}

.answer-section {
  font-size: 14px;
}

.answer-section .label {
  color: var(--text-secondary);
  margin-right: 10px;
}

.student-answer .wrong {
  color: #f56c6c;
}

.correct-answer {
  margin-top: 5px;
  color: #67c23a;
}

.feedback {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-top: 10px;
  padding: 10px;
  background: var(--bg-primary);
  border-radius: 6px;
  color: var(--text-secondary);
}

.action-section {
  display: flex;
  justify-content: center;
  gap: 16px;
  padding: 20px 0;
}

/* 详情弹窗 */
.detail-content {
  padding: 10px 0;
}

.detail-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.detail-score {
  font-size: 18px;
  font-weight: 600;
  color: #f56c6c;
}

.detail-question {
  padding: 16px;
  background: var(--bg-secondary);
  border-radius: 8px;
  margin-bottom: 16px;
  line-height: 1.6;
}

.detail-answers {
  margin-bottom: 16px;
}

.detail-row {
  padding: 10px 0;
  border-bottom: 1px solid var(--border-light);
}

.detail-row .label {
  color: var(--text-secondary);
  margin-right: 12px;
}

.detail-row .value.wrong {
  color: #f56c6c;
}

.detail-row .value.correct {
  color: #67c23a;
}

.detail-feedback {
  padding: 12px;
  background: #f0f9eb;
  border-radius: 6px;
}

.detail-feedback .label {
  color: #67c23a;
  font-weight: 500;
}

.detail-feedback p {
  margin: 8px 0 0;
  color: var(--text-secondary);
}

/* AI诊断弹窗 */
.diag-question-box {
  padding: 14px 16px;
  background: var(--bg-secondary);
  border-radius: 8px;
  margin-bottom: 16px;
}

.diag-q-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.diag-q-text {
  margin: 0;
  line-height: 1.6;
  color: var(--text-primary);
}

.diag-loading {
  text-align: center;
  padding: 40px 0;
  color: var(--text-secondary);
}

.diag-loading p {
  margin-top: 12px;
  font-size: 14px;
}

.diag-report {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.diag-section {
  padding: 12px 16px;
  background: var(--bg-secondary);
  border-radius: 8px;
  border-left: 3px solid #dcdfe6;
}

.diag-section.highlight {
  background: #fdf6ec;
  border-left-color: #e6a23c;
}

.diag-section h4 {
  margin: 0 0 8px;
  font-size: 14px;
  color: var(--text-primary);
}

.diag-section p {
  margin: 0;
  font-size: 14px;
  line-height: 1.8;
  color: var(--text-secondary);
  white-space: pre-wrap;
}

.diag-error {
  padding: 20px 0;
}

/* 移动端适配 */
@media (max-width: 768px) {
  .assignment-result {
    padding: 0;
  }

  .score-section {
    flex-direction: column;
    gap: 16px;
    text-align: center;
  }

  .score-circle {
    width: 100px;
    height: 100px;
  }

  .score-value {
    font-size: 30px;
  }

  .score-info h2 {
    font-size: 18px;
  }

  .stats-section {
    gap: 0;
    flex-wrap: wrap;
    justify-content: space-around;
    row-gap: 12px;
  }

  .stat-item {
    min-width: 30%;
  }

  .stat-value {
    font-size: 22px;
  }

  .stat-label {
    font-size: 12px;
  }

  /* 筛选按钮组换行 */
  .questions-detail .card-header {
    flex-direction: column;
    align-items: flex-start;
    gap: 10px;
  }

  .questions-detail :deep(.el-radio-group) {
    flex-wrap: wrap;
  }

  .question-result {
    padding: 14px;
  }

  .question-header {
    flex-wrap: wrap;
    gap: 6px;
  }

  .wrong-answers {
    flex-direction: column;
    gap: 6px;
  }

  .judgment-review {
    flex-direction: column;
    gap: 8px;
  }

  .action-section {
    flex-wrap: wrap;
    gap: 10px;
  }

  .action-section .el-button {
    flex: 1;
    min-width: 40%;
    margin-left: 0 !important;
  }
}
</style>
