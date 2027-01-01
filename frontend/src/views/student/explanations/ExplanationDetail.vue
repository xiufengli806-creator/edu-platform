<template>
  <div class="explanation-detail" ref="containerRef">
    <!-- 顶部导航 -->
    <div class="top-nav">
      <el-button v-if="atlasReturnTo" text @click="goBack">返回知识地图</el-button>
      <div class="nav-title">{{ explanation?.title || knowledgePoint?.name }}</div>
      <div class="nav-right">
        <!-- 窄屏没有右侧目录，给一个抽屉入口兼容同一套跳转 -->
        <el-button text class="toc-toggle" @click="tocVisible = true">
          <el-icon><Menu /></el-icon>
          目录
        </el-button>
        <el-tag v-if="learningRecord" :type="getStatusType(learningRecord.status)">
          {{ getStatusLabel(learningRecord.status) }}
        </el-tag>
      </div>
    </div>

    <!-- 进度条 -->
    <div class="progress-bar" v-if="explanation">
      <el-progress
        :percentage="learningRecord?.progress || 0"
        :stroke-width="6"
        :show-text="false"
      />
      <span class="progress-text">{{ learningRecord?.progress || 0 }}%</span>
    </div>

    <div class="content-wrapper" v-loading="loading">
      <!-- 主内容区 -->
      <div class="main-content" @scroll="handleScroll" ref="scrollRef">
        <!-- 知识点信息 -->
        <div class="kp-info" v-if="knowledgePoint">
          <el-tag>{{ getDimensionLabel(knowledgePoint.dimension) }}</el-tag>
          <el-tag type="info">{{ knowledgePoint.curriculum }} {{ knowledgePoint.level }}</el-tag>
          <span class="kp-code">{{ knowledgePoint.code }}</span>
        </div>

        <!-- 标题 -->
        <h1 class="explanation-title">{{ explanation?.title || knowledgePoint?.name }}</h1>

        <!-- 概要 -->
        <div class="explanation-summary" v-if="explanation?.summary">
          <el-alert type="info" :closable="false" show-icon>
            <span v-html="summaryHtml" />
          </el-alert>
        </div>

        <!-- 预计时长 -->
        <div class="meta-info">
          <el-icon><Clock /></el-icon>
          <span>预计学习时长: {{ explanation?.estimated_time || 5 }} 分钟</span>
          <span class="divider">|</span>
          <el-icon><View /></el-icon>
          <span>浏览 {{ explanation?.view_count || 0 }} 次</span>
        </div>

        <!-- 主要内容 -->
        <div class="section main-content-section" v-if="explanation?.content">
          <h2 class="section-title">
            <span class="section-icon">📖</span>
            内容讲解
          </h2>
          <!-- 讲解内容是整篇的（一半 HTML、一半 markdown），先分节再接回共用阅读器 -->
          <SectionReader :sections="exSections" variant="explanation" />
        </div>

        <!-- 要点总结 -->
        <div class="section key-points-section" v-if="explanation?.key_points?.length">
          <h2 class="section-title">
            <span class="section-icon">🎯</span>
            要点总结
          </h2>
          <div class="key-points-list">
            <div
              v-for="(kp, index) in explanation.key_points"
              :key="index"
              class="key-point-card"
            >
              <div class="key-point-number">{{ index + 1 }}</div>
              <div class="key-point-content">
                <!-- 库里 174/302 条要点的 title 和 content 是一样的，重复摆就只剩啰嗦 -->
                <h3 class="key-point-title" v-if="kp.title && kp.title !== kp.content">{{ kp.title }}</h3>
                <p class="key-point-text">{{ kp.content || kp.title }}</p>
              </div>
            </div>
          </div>
        </div>

        <!-- 例句/示例 -->
        <div class="section examples-section" v-if="explanation?.examples?.length">
          <h2 class="section-title">
            <span class="section-icon">💬</span>
            例句示例
          </h2>
          <div class="examples-list">
            <div
              v-for="(ex, index) in explanation.examples"
              :key="index"
              class="example-card"
            >
              <div class="example-text">{{ ex.text }}</div>
              <div class="example-note" v-if="ex.note">
                <el-icon><InfoFilled /></el-icon>
                {{ ex.note }}
              </div>
            </div>
          </div>
        </div>

        <!-- 拓展内容 -->
        <div class="section extensions-section" v-if="explanation?.extensions?.length">
          <h2 class="section-title">
            <span class="section-icon">🌟</span>
            知识拓展
          </h2>
          <div class="extensions-list">
            <div
              v-for="(ext, index) in explanation.extensions"
              :key="index"
              class="extension-card"
            >
              <h3 class="extension-title">{{ ext.title }}</h3>
              <div class="extension-content">{{ ext.content }}</div>
            </div>
          </div>
        </div>

        <!-- 常见错误 -->
        <div class="section mistakes-section" v-if="explanation?.common_mistakes?.length">
          <h2 class="section-title">
            <span class="section-icon">⚠️</span>
            常见错误
          </h2>
          <div class="mistakes-list">
            <div
              v-for="(mistake, index) in explanation.common_mistakes"
              :key="index"
              class="mistake-card"
            >
              <div class="mistake-wrong">❌ {{ mistake.mistake }}</div>
              <div class="mistake-right">✅ {{ mistake.correction }}</div>
              <div class="mistake-explain" v-if="mistake.explanation">💡 {{ mistake.explanation }}</div>
            </div>
          </div>
        </div>

        <!-- 相关练习：作答闭环（复用随手练判分与四态掌握写回） -->
        <div class="section related-section" v-if="practiceQuestions.length">
          <h2 class="section-title">
            <span class="section-icon">📝</span>
            相关练习
            <span class="section-count">（共 {{ practiceQuestions.length }} 题）</span>
          </h2>

          <!-- 提交后总评 -->
          <div v-if="submitResult" class="practice-summary">
            <el-tag :type="summaryTagType">得分 {{ submitResult.correct_count }}/{{ submitResult.total }}</el-tag>
            <el-tag :type="masteryTagType">掌握状态：{{ submitResult.mastery_label }}</el-tag>
          </div>

          <div class="related-questions">
            <div
              v-for="(q, index) in practiceQuestions"
              :key="q.id"
              class="question-card"
              :class="cardState(q)"
            >
              <div class="question-index">{{ index + 1 }}</div>
              <div class="question-content">
                <div class="question-text">{{ q.content?.text }}</div>

                <!-- 选择题 -->
                <div v-if="q.question_type === 'choice'" class="question-options">
                  <div
                    v-for="(opt, oi) in q.content?.options || []"
                    :key="oi"
                    class="option-item"
                    :class="optionClass(q, optionLetter(oi))"
                    @click="!submitResult && pickChoice(q, optionLetter(oi))"
                  >
                    <span class="option-letter">{{ optionLetter(oi) }}</span>
                    <span class="option-text">{{ opt }}</span>
                  </div>
                </div>

                <!-- 判断题 -->
                <div v-else-if="q.question_type === 'judgment'" class="judgment-row">
                  <el-button
                    v-for="t in ['对', '错']"
                    :key="t"
                    size="small"
                    :type="answers[q.id] === t ? 'primary' : 'default'"
                    :plain="answers[q.id] !== t"
                    :disabled="!!submitResult"
                    @click="pickJudge(q, t)"
                  >{{ t }}</el-button>
                </div>

                <!-- 填空题 -->
                <div v-else class="fill-row">
                  <el-input
                    v-model="answers[q.id]"
                    :disabled="!!submitResult"
                    placeholder="把你的答案写在这里"
                    size="small"
                  />
                </div>

                <!-- 把握度（提交前必选，影响“假会/蒙对”识别） -->
                <div class="confidence-row" v-if="!submitResult">
                  <span class="confidence-label">把握度：</span>
                  <el-radio-group v-model="confidences[q.id]" size="small">
                    <el-radio-button value="sure">确定</el-radio-button>
                    <el-radio-button value="hesitant">犹豫</el-radio-button>
                    <el-radio-button value="unsure">没底</el-radio-button>
                    <el-radio-button value="unknown">不会</el-radio-button>
                  </el-radio-group>
                  <span v-if="needsConfidence(q)" class="confidence-warn">请选择</span>
                </div>

                <!-- 提交后揭示对错与答案 -->
                <div v-if="submitResult && resultFor(q.id)" class="result-line">
                  <span :class="resultFor(q.id)!.is_correct ? 'res-right' : 'res-wrong'">
                    {{ resultFor(q.id)!.is_correct ? '✓ 答对了' : '✗ 答错了' }}
                  </span>
                  <span class="res-answer">正确答案：{{ resultFor(q.id)!.correct_answer }}</span>
                </div>
                <div class="res-analysis" v-if="submitResult && resultFor(q.id)?.analysis">
                  💡 {{ resultFor(q.id)!.analysis }}
                </div>

                <div class="question-meta" v-if="!submitResult">
                  <el-tag size="small" :type="getDifficultyType(q.difficulty || 1)">
                    难度{{ q.difficulty || 1 }}
                  </el-tag>
                  <el-tag size="small" type="info">{{ questionTypeLabel(q.question_type) }}</el-tag>
                </div>
              </div>
            </div>

            <div class="practice-actions">
              <el-button
                v-if="!submitResult"
                type="primary"
                :loading="submitting"
                :disabled="answeredCount === 0 || pendingConfidence.size > 0"
                @click="onSubmitPractice"
              >
                提交作答（已答 {{ answeredCount }}/{{ practiceQuestions.length }}）
              </el-button>
              <el-button v-else @click="retryPractice">再做一遍</el-button>
              <span v-if="!submitResult && pendingConfidence.size > 0" class="confidence-hint">
                还有 {{ pendingConfidence.size }} 题未选把握度，选好后即可提交
              </span>
            </div>
          </div>
        </div>

        <!-- 底部占位 -->
        <div class="bottom-spacer" ref="bottomRef"></div>
      </div>

      <!-- 右侧目录 -->
      <div class="side-nav" v-if="explanation">
        <div class="side-nav-title">目录</div>
        <div class="side-nav-list">
          <a
            v-for="nav in navSections"
            :key="nav.key"
            href="javascript:;"
            :class="['side-nav-item', { active: activeSection === nav.key }]"
            @click="scrollToSection(nav)"
          >
            {{ nav.label }}
          </a>
        </div>
      </div>
    </div>

    <!-- 窄屏目录抽屉：与右侧目录同一套条目 -->
    <el-drawer v-model="tocVisible" title="目录" direction="rtl" size="70%">
      <div class="drawer-nav">
        <a
          v-for="nav in navSections"
          :key="nav.key"
          href="javascript:;"
          :class="['side-nav-item', { active: activeSection === nav.key }]"
          @click="jumpTo(nav)"
        >
          {{ nav.label }}
        </a>
      </div>
    </el-drawer>

    <!-- 学习完成提示 -->
    <el-dialog
      v-model="showCompleteDialog"
      title="学习完成"
      width="400px"
      center
      :close-on-click-modal="false"
    >
      <div class="complete-content">
        <el-icon :size="60" color="#67c23a"><CircleCheckFilled /></el-icon>
        <h3>恭喜完成学习！</h3>
        <p>你已完成「{{ explanation?.title }}」的学习</p>
        <p class="time-info">学习时长: {{ formatTime(totalTimeSpent) }}</p>
      </div>
      <template #footer>
        <el-button @click="showCompleteDialog = false">继续浏览</el-button>
        <el-button type="primary" @click="goToPractice">去练习</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Clock, View, InfoFilled, CircleCheckFilled, Menu } from '@element-plus/icons-vue'
import SectionReader from '@/components/common/SectionReader.vue'
import { explainSections, inlineMd } from '@/components/common/sectionParser'
import {
  explanationsApi,
  type Explanation,
  type LearningRecord,
  type PracticeQuestion,
  type PracticeSubmitResult,
} from '@/api/explanations'
import { knowledgePointsApi, type KnowledgePoint } from '@/api/questions'
import { registerPageBack, unregisterPageBack } from '@/composables/usePageBack'

const route = useRoute()
const router = useRouter()

// 状态
const loading = ref(true)
const explanation = ref<Explanation | null>(null)
const knowledgePoint = ref<KnowledgePoint | null>(null)
const learningRecord = ref<LearningRecord | null>(null)
const practiceQuestions = ref<PracticeQuestion[]>([])
const answers = ref<Record<string, string>>({})
const confidences = ref<Record<string, 'sure' | 'unsure' | 'unknown' | undefined>>({})
const submitResult = ref<PracticeSubmitResult | null>(null)
const submitting = ref(false)
const activeSection = ref('content')
const showCompleteDialog = ref(false)
const tocVisible = ref(false)

// 引用
const containerRef = ref<HTMLElement>()
const scrollRef = ref<HTMLElement>()
const bottomRef = ref<HTMLElement>()

// 概要正文里带 **加粗**，走行内 markdown（先转义再放标签）；
// summary 是按字数截断的，可能正好切在加粗中间留下半个对，所以配对后把残留星号一并去掉
const summaryHtml = computed(() =>
  inlineMd(explanation.value?.summary || '').replace(/\*\*/g, ''),
)

// 学习追踪
const totalTimeSpent = ref(0)
const startTime = ref(Date.now())
let progressTimer: ReturnType<typeof setInterval> | null = null
let lastSaveTime = 0
let savingInFlight = false
// 完成弹窗只在本页挂载期间弹一次
let completionAnnounced = false
// 两次进度上报的最小间隔（毫秒）
const MIN_SAVE_INTERVAL_MS = 10000

// 维度标签映射
const dimensionLabels: Record<string, string> = {
  grammar: '语法',
  vocabulary: '词汇',
  topic: '话题',
  phonics: '自然拼读',
  pattern: '句型',
  skill: '技能',
  literature: '文学',
  cross_curricular: '跨学科',
}

function getDimensionLabel(dimension?: string): string {
  if (!dimension) return '-'
  return dimensionLabels[dimension] || dimension
}

function getStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    not_started: '未开始',
    learning: '学习中',
    completed: '已完成',
  }
  return labels[status] || status
}

function getStatusType(status: string): 'success' | 'warning' | 'info' {
  const types: Record<string, 'success' | 'warning' | 'info'> = {
    not_started: 'info',
    learning: 'warning',
    completed: 'success',
  }
  return types[status] || 'info'
}

function getDifficultyType(difficulty: number): 'success' | 'warning' | 'danger' {
  if (difficulty <= 2) return 'success'
  if (difficulty <= 4) return 'warning'
  return 'danger'
}

// 题型中文标签（不能只判 choice，否则判断题/简答题全显示为填空题）
function questionTypeLabel(t?: string): string {
  const map: Record<string, string> = {
    choice: '选择题',
    fill_blank: '填空题',
    judgment: '判断题',
    short_answer: '简答题',
  }
  return map[t || ''] || '练习题'
}

// 选项字母 A/B/C/D
function optionLetter(i: number): string {
  return String.fromCharCode(65 + i)
}

function formatTime(seconds: number): string {
  const min = Math.floor(seconds / 60)
  const sec = seconds % 60
  return `${min}分${sec}秒`
}

/**
 * 目录条目：class 得跟 DOM 上的段名对得上，
 * 侧栏与窄屏抽屉共用这一张表，免得两边各写一遍写漏。
 */
interface NavItem {
  key: string
  cls: string
  label: string
  pick?: (e: Explanation) => boolean
}

const NAV_ITEMS: NavItem[] = [
  { key: 'content', cls: 'main-content-section', label: '内容讲解', pick: (e) => !!e.content },
  { key: 'key_points', cls: 'key-points-section', label: '要点总结', pick: (e) => !!e.key_points?.length },
  { key: 'examples', cls: 'examples-section', label: '例句示例', pick: (e) => !!e.examples?.length },
  { key: 'extensions', cls: 'extensions-section', label: '知识拓展', pick: (e) => !!e.extensions?.length },
  { key: 'mistakes', cls: 'mistakes-section', label: '常见错误', pick: (e) => !!e.common_mistakes?.length },
  { key: 'related', cls: 'related-section', label: '相关练习' },
]

const exSections = computed(() => explainSections(explanation.value?.content || ''))

const navSections = computed<NavItem[]>(() => {
  const e = explanation.value
  if (!e) return []
  return NAV_ITEMS.filter((nav) => {
    if (nav.key === 'related') return practiceQuestions.value.length > 0
    return nav.pick ? nav.pick(e) : true
  })
})

// 相关练习：作答闭环的状态与方法
const answeredCount = computed(
  () => practiceQuestions.value.filter((q) => (answers.value[q.id] || '').trim()).length,
)

/**
 * 已作答但未选把握度的题目。把握度是区分「假会 / 蒙对」的关键信号，
 * 不给默认值：不选就不让提交，避免把未表达的心态当成“很确定”写进掌握画像。
 */
const pendingConfidence = computed(
  () =>
    new Set(
      practiceQuestions.value
        .filter((q) => (answers.value[q.id] || '').trim() && !confidences.value[q.id])
        .map((q) => q.id),
    ),
)

function needsConfidence(q: PracticeQuestion): boolean {
  return pendingConfidence.value.has(q.id)
}

const summaryTagType = computed(() =>
  submitResult.value && submitResult.value.correct_count === submitResult.value.total
    ? 'success'
    : 'warning',
)

const masteryTagType = computed(() => {
  const s = submitResult.value?.mastery_status
  if (s === 'mastered') return 'success'
  if (s === 'false_mastery') return 'danger'
  return 'warning'
})

function resultFor(id: string) {
  return submitResult.value?.results.find((r) => r.question_id === id)
}

function pickChoice(q: PracticeQuestion, letter: string) {
  answers.value[q.id] = letter
}

function pickJudge(q: PracticeQuestion, t: string) {
  answers.value[q.id] = t
}

function cardState(q: PracticeQuestion): string {
  const r = resultFor(q.id)
  if (!r) return ''
  return r.is_correct ? 'card-right' : 'card-wrong'
}

function optionClass(q: PracticeQuestion, letter: string): string {
  if (!submitResult.value) return answers.value[q.id] === letter ? 'opt-selected' : ''
  const r = resultFor(q.id)
  const correct = (r?.correct_answer || '').slice(0, 1).toUpperCase()
  if (letter === correct) return 'opt-correct'
  if (answers.value[q.id] === letter) return 'opt-wrong'
  return ''
}

function initConfidence() {
  // 不预填把握度：靠学生主动选择，避免默认 sure 污染掌握画像
  confidences.value = {}
}

async function onSubmitPractice() {
  if (!explanation.value) return
  if (pendingConfidence.value.size > 0) {
    ElMessage.warning('请为已作答的题目选择把握度')
    return
  }
  const payload = practiceQuestions.value
    .filter((q) => (answers.value[q.id] || '').trim())
    .map((q) => ({
      question_id: q.id,
      answer: answers.value[q.id].trim(),
      confidence: confidences.value[q.id] ?? null,
    }))
  if (!payload.length) {
    ElMessage.warning('至少答一道题')
    return
  }
  submitting.value = true
  try {
    submitResult.value = await explanationsApi.submitPractice(explanation.value.id, payload)
    ElMessage.success(`提交成功，答对 ${submitResult.value.correct_count}/${submitResult.value.total}`)
    syncLearningRecord(submitResult.value)
  } catch (e) {
    console.error('提交练习失败:', e)
    ElMessage.error('提交失败')
  } finally {
    submitting.value = false
  }
}

/** 后端按「提交即算学过」回写了学习进度，同步到页头状态标签与进度条 */
function syncLearningRecord(res: PracticeSubmitResult) {
  if (!learningRecord.value || !res.learning_status) return
  learningRecord.value = {
    ...learningRecord.value,
    status: res.learning_status,
    progress: Math.max(learningRecord.value.progress, res.learning_progress ?? 0),
  }
}

function retryPractice() {
  submitResult.value = null
  answers.value = {}
  initConfidence()
}

// 加载数据
async function loadData() {
  loading.value = true
  try {
    const id = route.params.id as string

    // 判断是讲解ID还是知识点ID
    if (route.path.includes('/kp/')) {
      // 通过知识点ID获取
      explanation.value = await explanationsApi.getByKnowledgePointId(id)
    } else {
      // 通过讲解ID获取
      explanation.value = await explanationsApi.getById(id)
    }

    if (explanation.value) {
      // 加载知识点信息
      if (explanation.value.knowledge_point) {
        knowledgePoint.value = explanation.value.knowledge_point as KnowledgePoint
      } else {
        knowledgePoint.value = await knowledgePointsApi.getById(explanation.value.knowledge_point_id)
      }

      // 加载学习记录
      try {
        learningRecord.value = await explanationsApi.getLearningRecord(explanation.value.id)
        totalTimeSpent.value = learningRecord.value.time_spent
      } catch (e) {
        // 没有学习记录，创建新的
        learningRecord.value = null
      }

      // 加载相关练习（脱敏题，可作答）
      try {
        const pr = await explanationsApi.getPractice(explanation.value.id)
        practiceQuestions.value = pr.questions || []
        initConfidence()
      } catch (e) {
        console.error('加载练习失败:', e)
        practiceQuestions.value = []
      }
    }
  } catch (error) {
    console.error('加载讲解失败:', error)
    ElMessage.error('加载讲解失败')
  } finally {
    loading.value = false
  }
}

// 滚动处理
function handleScroll(e: Event) {
  const target = e.target as HTMLElement
  const scrollTop = target.scrollTop
  const scrollHeight = target.scrollHeight - target.clientHeight
  const progress = Math.min(100, Math.round((scrollTop / scrollHeight) * 100))

  // 更新进度
  if (learningRecord.value && progress > learningRecord.value.progress) {
    learningRecord.value.progress = progress
  }
  updateActiveSection()
}

/** 滚到哪一段，目录就亮哪一段（以前只亮点击过的那一项） */
function updateActiveSection() {
  const scroller = scrollRef.value
  if (!scroller) return
  let current = navSections.value[0]?.key || 'content'
  for (const nav of navSections.value) {
    const el = scroller.querySelector(`.${nav.cls}`) as HTMLElement | null
    if (el && el.getBoundingClientRect().top <= 170) current = nav.key
  }
  activeSection.value = current
}

// 滚动到指定部分
function scrollToSection(nav: NavItem) {
  activeSection.value = nav.key
  const element = scrollRef.value?.querySelector(`.${nav.cls}`)
  if (element) element.scrollIntoView({ behavior: 'smooth' })
}

function jumpTo(nav: NavItem) {
  tocVisible.value = false
  scrollToSection(nav)
}

/**
 * 保存学习进度。
 * 页签反复切隐时 visibilitychange 会密集触发，所以统一做两件事：
 * 最小写入间隔（force 只留给离开页面这类必须落盘的时机）+ 在飞请求去重，避免写风暴。
 */
async function saveProgress(force = false) {
  if (!explanation.value || savingInFlight) return

  const now = Date.now()
  if (!force && now - lastSaveTime < MIN_SAVE_INTERVAL_MS) return
  // 接口里的 time_spent 是「本次增量」，后端按增量累加：不能再把历史总数塞进去，否则时长会翻倍
  const timeDelta = Math.floor((now - startTime.value) / 1000)

  savingInFlight = true
  const prevStatus = learningRecord.value?.status
  try {
    const progress = learningRecord.value?.progress || 0

    learningRecord.value = await explanationsApi.updateLearningRecord(explanation.value.id, {
      progress,
      time_spent: timeDelta,
    })
    totalTimeSpent.value = learningRecord.value.time_spent
    startTime.value = now

    // 完成提示只在「首次跨过完成线」时弹一次：否则每次进度保存都会重开弹窗并挡住作答按钮
    if (
      prevStatus !== 'completed' &&
      learningRecord.value.status === 'completed' &&
      !completionAnnounced
    ) {
      completionAnnounced = true
      showCompleteDialog.value = true
    }

    lastSaveTime = Date.now()
  } catch (error) {
    console.error('保存进度失败:', error)
  } finally {
    savingInFlight = false
  }
}

// 开始进度追踪
function startProgressTracking() {
  startTime.value = Date.now()

  progressTimer = setInterval(() => {
    const now = Date.now()
    // 每30秒保存一次
    if (now - lastSaveTime >= 30000) {
      saveProgress()
    }
  }, 30000)

  // 页面可见性变化时保存
  document.addEventListener('visibilitychange', handleVisibilityChange)
}

// 页面可见性变化处理
function handleVisibilityChange() {
  if (document.hidden) {
    saveProgress()
  } else {
    startTime.value = Date.now()
  }
}

const atlasReturnTo = computed(() => {
  const returnTo = route.query.returnTo
  if (typeof returnTo === 'string' && returnTo.startsWith('/student/knowledge-atlas') &&
      router.resolve(returnTo).path === '/student/knowledge-atlas') {
    return returnTo
  }
  return null
})

function goBack() {
  router.push(atlasReturnTo.value || '/student/explanations')
}

// 安卓物理返回键与顶栏箭头保持同一层级逻辑
function handleBack(): boolean {
  goBack()
  return true
}

// 去练习：讲解页底部即相关练习，滚动定位即可（不再误跳错题本）
function goToPractice() {
  showCompleteDialog.value = false
  const el = scrollRef.value?.querySelector('.related-section')
  if (el) el.scrollIntoView({ behavior: 'smooth' })
}

// 清理
onUnmounted(() => {
  unregisterPageBack(handleBack)
  if (progressTimer) {
    clearInterval(progressTimer)
  }
  document.removeEventListener('visibilitychange', handleVisibilityChange)
  saveProgress(true)
})

// 初始化
onMounted(() => {
  registerPageBack(handleBack)
  loadData().then(() => {
    startProgressTracking()
    if (route.hash === '#practice') nextTick(goToPractice)
  })
})
</script>

<style scoped>
.explanation-detail {
  min-height: 100vh;
  background: #f5f7fa;
}

.top-nav {
  position: sticky;
  top: 0;
  z-index: 100;
  display: flex;
  align-items: center;
  padding: 12px 20px;
  background: #fff;
  border-bottom: 1px solid #ebeef5;
}

.nav-title {
  flex: 1;
  text-align: center;
  font-size: 16px;
  font-weight: 600;
}

.nav-right {
  width: 80px;
  text-align: right;
}

/* 目录按钮只在窄屏出现，宽屏有右侧固定目录 */
.toc-toggle {
  display: none;
}

.drawer-nav {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.drawer-nav .side-nav-item {
  padding: 12px 14px;
  font-size: 14px;
}

.progress-bar {
  position: sticky;
  top: 49px;
  z-index: 99;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 20px;
  background: #fff;
  border-bottom: 1px solid #ebeef5;
}

.progress-bar :deep(.el-progress) {
  flex: 1;
}

.progress-text {
  font-size: 12px;
  color: #909399;
  min-width: 40px;
}

.content-wrapper {
  display: flex;
  max-width: 1200px;
  margin: 0 auto;
  padding: 20px;
  gap: 20px;
}

.main-content {
  flex: 1;
  background: #fff;
  border-radius: 8px;
  padding: 24px;
  max-height: calc(100vh - 120px);
  overflow-y: auto;
}

.kp-info {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-bottom: 16px;
}

.kp-code {
  font-size: 12px;
  color: #909399;
  font-family: monospace;
}

.explanation-title {
  font-size: 24px;
  font-weight: 600;
  margin-bottom: 16px;
  color: #303133;
}

.explanation-summary {
  margin-bottom: 20px;
}

.meta-info {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #909399;
  font-size: 14px;
  margin-bottom: 24px;
}

.meta-info .divider {
  color: #dcdfe6;
}

.section {
  margin-bottom: 32px;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 18px;
  font-weight: 600;
  margin-bottom: 16px;
  padding-bottom: 8px;
  border-bottom: 2px solid var(--color-primary);
}

.section-icon {
  font-size: 20px;
}

/* 讲解正文：浅底把白卡片托出来，比直接铺在白底上分得出层级 */
.main-content-section :deep(.sr) {
  padding: 12px;
  border-radius: 14px;
  background: var(--bg-secondary);
}

.key-points-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.key-point-card {
  display: flex;
  gap: 16px;
  padding: 16px;
  background: #f5f7fa;
  border-radius: 8px;
}

.key-point-number {
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--color-primary);
  color: #fff;
  border-radius: 50%;
  font-weight: 600;
  flex-shrink: 0;
}

.key-point-content {
  flex: 1;
}

.key-point-title {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 8px;
}

.key-point-text {
  font-size: 14px;
  color: #606266;
  line-height: 1.6;
}

.examples-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.example-card {
  padding: 16px;
  background: #ecf5ff;
  border-radius: 8px;
  border-left: 4px solid var(--color-primary);
}

.example-text {
  font-size: 15px;
  line-height: 1.6;
  margin-bottom: 8px;
}

.example-note {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  color: #909399;
}

/* 拓展内容 */
.extensions-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.extension-card {
  padding: 16px;
  background: linear-gradient(135deg, #f0f9eb, #e1f3d8);
  border-radius: 8px;
  border-left: 4px solid #67c23a;
}

.extension-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
}

.extension-content {
  font-size: 14px;
  color: #606266;
  line-height: 1.7;
}

/* 常见错误 */
.mistakes-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.mistake-card {
  padding: 16px;
  background: #fdf6ec;
  border-radius: 8px;
  border-left: 4px solid #e6a23c;
}

.mistake-wrong {
  font-size: 14px;
  color: #f56c6c;
  margin-bottom: 6px;
}

.mistake-right {
  font-size: 14px;
  color: #67c23a;
  margin-bottom: 4px;
}

.mistake-explain {
  font-size: 13px;
  color: #909399;
  margin-top: 4px;
}

.related-questions {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.question-card {
  display: flex;
  gap: 12px;
  padding: 12px;
  background: #f5f7fa;
  border-radius: 8px;
  border-left: 4px solid transparent;
  transition: background 0.2s, border-color 0.2s;
}

.question-card.card-right {
  border-left-color: #67c23a;
  background: #f0f9eb;
}

.question-card.card-wrong {
  border-left-color: #f56c6c;
  background: #fef0f0;
}

.section-count {
  font-size: 13px;
  font-weight: 400;
  color: #909399;
}

.practice-summary {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}

.judgment-row,
.fill-row {
  margin-bottom: 8px;
}

.confidence-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.confidence-warn {
  margin-left: 8px;
  font-size: 12px;
  color: #e6a23c;
}

.confidence-hint {
  margin-left: 12px;
  font-size: 12px;
  color: #e6a23c;
}

.confidence-label {
  font-size: 12px;
  color: #909399;
}

.result-line {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin: 6px 0;
  font-size: 13px;
}

.res-right {
  color: #67c23a;
  font-weight: 600;
}

.res-wrong {
  color: #f56c6c;
  font-weight: 600;
}

.res-answer {
  color: #303133;
}

.res-analysis {
  font-size: 12px;
  color: #909399;
  line-height: 1.6;
  margin-bottom: 6px;
}

.practice-actions {
  margin-top: 12px;
  text-align: center;
}

.question-index {
  width: 24px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--color-primary);
  color: #fff;
  border-radius: 50%;
  font-size: 12px;
  flex-shrink: 0;
}

.question-content {
  flex: 1;
}

.question-text {
  font-size: 14px;
  margin-bottom: 8px;
}

.question-options {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 8px;
}

.option-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.5;
  padding: 6px 10px;
  border: 1px solid #dcdfe6;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.15s;
}

.option-letter {
  font-weight: 600;
  color: var(--color-primary);
}

.option-item.opt-selected {
  border-color: var(--color-primary);
  background: #ecf5ff;
}

.option-item.opt-correct {
  border-color: #67c23a;
  background: #f0f9eb;
}

.option-item.opt-wrong {
  border-color: #f56c6c;
  background: #fef0f0;
}

.question-meta {
  display: flex;
  gap: 8px;
}

.bottom-spacer {
  height: 100px;
}

.side-nav {
  width: 200px;
  flex-shrink: 0;
  position: sticky;
  top: 120px;
}

.side-nav-title {
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 12px;
  color: #303133;
}

.side-nav-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.side-nav-item {
  display: block;
  padding: 8px 12px;
  font-size: 13px;
  color: #606266;
  text-decoration: none;
  border-radius: 4px;
  transition: all 0.2s;
}

.side-nav-item:hover {
  background: #f5f7fa;
}

.side-nav-item.active {
  background: #ecf5ff;
  color: var(--color-primary);
}

.complete-content {
  text-align: center;
  padding: 20px 0;
}

.complete-content h3 {
  margin: 16px 0 8px;
}

.complete-content .time-info {
  color: #909399;
  font-size: 14px;
}

@media (max-width: 899px) {
  .content-wrapper {
    flex-direction: column;
    padding: 12px;
  }

  .side-nav {
    display: none;
  }

  .toc-toggle {
    display: inline-flex;
  }
}
</style>
