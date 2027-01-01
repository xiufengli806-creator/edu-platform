<template>
  <div class="wordcard-study" v-loading="loading">
    <template v-if="phase !== 'summary' && currentCard">
      <!-- 顶部进度 -->
      <div class="study-header">
        <el-button text aria-label="退出学习" @click="confirmExit"><el-icon><Close /></el-icon></el-button>
        <div class="round-progress">
          <span v-if="roundNo > 1" class="round-tag">第{{ roundNo }}轮</span>
          {{ currentIndex + 1 }} / {{ queue.length }}
        </div>
        <span class="pack-name">{{ packName }}</span>
      </div>

      <!-- 数字人 -->
      <DigitalTeacher
        ref="teacherRef"
        :mood="teacherMood"
        :bubble="teacherBubble"
        :speech-enabled="speechEnabled"
        @update:mood="teacherMood = $event"
      />

      <!-- 单词卡 -->
      <div class="word-card" :class="{ review: currentCard.is_review }">
        <div v-if="currentCard.is_review" class="review-badge">复习</div>
        <div class="word-main">{{ currentCard.word }}</div>
        <div v-if="currentCard.phonetic" class="word-phonetic">{{ currentCard.phonetic }}</div>
        <el-button text class="replay-btn" @click="playWord">
          <el-icon :size="20"><Microphone /></el-icon> 再听一遍
        </el-button>

        <!-- 揭示区（讲解/答案） -->
        <transition name="fade">
          <div v-if="revealed" class="reveal-box">
            <div class="reveal-meaning">{{ currentCard.meaning }}</div>
            <div v-if="currentCard.example" class="reveal-example">{{ currentCard.example }}</div>
          </div>
        </transition>
      </div>

      <!-- 操作区：按阶段切换 -->
      <div class="action-area">
        <!-- 出卡等待：两个大按钮 -->
        <template v-if="phase === 'present'">
          <el-button type="success" size="large" round class="know-btn" @click="onKnow">
            我知道意思！
          </el-button>
          <el-button size="large" round class="dontknow-btn" @click="onDontKnow">
            不知道
          </el-button>
          <el-button text class="ask-entry" @click="openAsk">
            <el-icon><ChatDotRound /></el-icon> 问问小老师
          </el-button>
        </template>

        <!-- 录音中 -->
        <template v-else-if="phase === 'listening'">
          <div class="listening-box">
            <div class="mic-wave">
              <span v-for="i in 5" :key="i" class="wave-bar" :style="{ animationDelay: `${i * 0.12}s` }" />
            </div>
            <div class="listening-tip">请说出「{{ currentCard.word }}」的中文意思</div>
            <el-button type="primary" round @click="stopListening">说完了</el-button>
            <el-button text @click="fallbackToChoice">改用点选</el-button>
          </div>
        </template>

        <!-- 判定中 -->
        <template v-else-if="phase === 'judging'">
          <div class="judging-tip">
            <el-icon class="is-loading" :size="24"><Loading /></el-icon>
            小老师在听…
          </div>
        </template>

        <!-- 点选降级 -->
        <template v-else-if="phase === 'choice'">
          <div class="choice-tip">选出「{{ currentCard.word }}」的中文意思：</div>
          <div class="choice-grid">
            <el-button
              v-for="opt in choiceOptions"
              :key="opt"
              size="large"
              class="choice-btn"
              @click="onChoicePick(opt)"
            >{{ opt }}</el-button>
          </div>
        </template>

        <!-- 结果反馈 -> 下一张 -->
        <template v-else-if="phase === 'feedback'">
          <el-button type="primary" size="large" round @click="nextCard">
            {{ currentIndex < queue.length - 1 ? '下一张' : '看看本轮成绩' }}
          </el-button>
          <el-button text class="ask-entry" @click="openAsk">
            <el-icon><ChatDotRound /></el-icon> 问问小老师
          </el-button>
        </template>
      </div>
    </template>

    <!-- 轮末小结 -->
    <div v-else-if="phase === 'summary'" class="summary-view">
      <div class="summary-card">
        <div class="summary-title">{{ requeueCards.length > 0 ? '这一轮完成！' : '全部过关！' }}</div>
        <div class="summary-groups">
          <div v-for="group in summaryGroups" :key="group.level" class="summary-group">
            <div class="group-label" :class="group.level">{{ group.label }} ({{ group.words.length }})</div>
            <div class="group-words">
              <el-tag v-for="w in group.words" :key="w" size="large" :type="group.tagType" effect="plain">{{ w }}</el-tag>
            </div>
          </div>
        </div>
        <div class="summary-actions">
          <el-button v-if="requeueCards.length > 0 && roundNo < MAX_ROUNDS" type="warning" size="large" round @click="startRequeueRound">
            还有 {{ requeueCards.length }} 张卡要巩固，再来一轮
          </el-button>
          <el-button type="primary" size="large" round plain @click="router.push('/student/english/wordcards')">
            返回学习包
          </el-button>
        </div>
      </div>
    </div>

    <el-empty v-else-if="!loading && queue.length === 0" description="暂时没有要学的卡片">
      <el-button type="primary" @click="router.push('/student/english/wordcards')">去选学习包</el-button>
    </el-empty>

    <!-- 数字人自由问答面板（Phase 3C） -->
    <AskTeacherPanel
      v-model="askVisible"
      :card="currentCard"
      :asr-enabled="asrEnabled"
      :speak="speakViaTeacher"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Close, Microphone, Loading, ChatDotRound } from '@element-plus/icons-vue'
import DigitalTeacher from '@/components/digital-teacher/DigitalTeacher.vue'
import type { TeacherMood } from '@/components/digital-teacher/DigitalTeacher.vue'
import AskTeacherPanel from '@/components/digital-teacher/AskTeacherPanel.vue'
import { getCardQueue, judgeMeaning, submitCard } from '@/api/wordcards'
import type { WordCard, CardLevel } from '@/api/wordcards'
import { getSpeechStatus } from '@/api/speech'
import { fetchASR } from '@/api/speech'
import { WavRecorder, checkRecorderSupport } from '@/utils/wavRecorder'

type Phase = 'loading' | 'present' | 'listening' | 'judging' | 'choice' | 'feedback' | 'summary'

const route = useRoute()
const router = useRouter()

const MAX_ROUNDS = 3
const HESITATE_MS = 8000
const MAX_RECORD_MS = 6000

const loading = ref(false)
const phase = ref<Phase>('loading')
const speechEnabled = ref(false)  // TTS 可用：数字人真开口
const asrEnabled = ref(false)  // ASR 可用：口答路径；不可用时降级点选
const queue = ref<WordCard[]>([])
const packName = ref('')
const currentIndex = ref(0)
const roundNo = ref(1)
const revealed = ref(false)
const hintsUsed = ref(0)
const choiceOptions = ref<string[]>([])

// 本轮结果记录 word -> level（回流轮会覆盖为最新等级）
const results = ref<Record<string, CardLevel>>({})
const requeueCards = ref<WordCard[]>([])

const teacherRef = ref<InstanceType<typeof DigitalTeacher> | null>(null)
const teacherMood = ref<TeacherMood>('idle')
const teacherBubble = ref('')

const currentCard = computed(() => queue.value[currentIndex.value] || null)

// 自由问答面板（Phase 3C）
const askVisible = ref(false)

let hesitateTimer: ReturnType<typeof setTimeout> | null = null
let recordTimer: ReturnType<typeof setTimeout> | null = null
const recorder = new WavRecorder()

// ============ 自由问答（Phase 3C） ============

function openAsk() {
  // 提问期间暂停“犹豫”计时，避免被误判为卡壳触发提示
  clearTimers()
  teacherRef.value?.stop()
  askVisible.value = true
}

// 问完关闭面板：若还停在出卡等待阶段，重新起犹豫计时（否则提示链路失效）
watch(askVisible, (open) => {
  if (!open && phase.value === 'present') armHesitateTimer()
})

/** 供问答面板复用数字人播报能力（中文童声） */
async function speakViaTeacher(text: string) {
  await teacherRef.value?.speak(text, 'zh_child')
}

// ============ 卡片流转 ============

async function loadQueue() {
  loading.value = true
  try {
    const mode = (route.query.mode as 'learn' | 'review') || 'learn'
    const data = await getCardQueue({
      knowledge_point_id: (route.query.kp as string) || undefined,
      mode,
    })
    queue.value = data.cards
    packName.value = data.pack_name || (mode === 'review' ? '今日复习' : '词卡学习')
    if (queue.value.length > 0) {
      presentCard()
    } else {
      phase.value = 'summary'
    }
  } catch (error: any) {
    console.error('Failed to load card queue:', error)
    ElMessage.error(error?.response?.data?.detail || '加载词卡失败')
  } finally {
    loading.value = false
  }
}

async function presentCard() {
  revealed.value = false
  hintsUsed.value = 0
  phase.value = 'present'
  await playWord()
  armHesitateTimer()
}

async function playWord() {
  if (!currentCard.value) return
  await teacherRef.value?.speak(currentCard.value.word, 'en_word')
}

function armHesitateTimer() {
  clearTimers()
  hesitateTimer = setTimeout(giveHint, HESITATE_MS)
}

function clearTimers() {
  if (hesitateTimer) { clearTimeout(hesitateTimer); hesitateTimer = null }
  if (recordTimer) { clearTimeout(recordTimer); recordTimer = null }
}

// ============ 阶梯式提示 ============

async function giveHint() {
  if (phase.value !== 'present' || !currentCard.value) return
  hintsUsed.value += 1
  const card = currentCard.value

  if (hintsUsed.value === 1) {
    // 第一层：场景提示（用例句英文部分，不给中文）
    const exampleEn = (card.example || '').split(/[。！？]|(?=[\u4e00-\u9fa5])/)[0].trim()
    const tip = exampleEn
      ? `提示：听听这个句子——${exampleEn}`
      : `提示：想想我们在什么时候会用到它哦`
    teacherBubble.value = tip
    teacherMood.value = 'thinking'
    await teacherRef.value?.speak(tip.replace(/^提示：/, ''), 'zh_child')
    armHesitateTimer()
  } else if (hintsUsed.value === 2) {
    // 第二层：再次朗读 + 词形提示
    const tip = `再听一遍，它有 ${card.word.replace(/[^a-zA-Z]/g, '').length} 个字母，以 ${card.word.trim()[0]} 开头`
    teacherBubble.value = tip
    await playWord()
    armHesitateTimer()
  } else {
    // 第三层：揭示答案
    await revealAnswer('hint_timeout')
  }
}

// ============ 作答路径 ============

async function onKnow() {
  clearTimers()
  if (asrEnabled.value) {
    await startListening()
  } else {
    enterChoiceMode()
  }
}

async function startListening() {
  try {
    await recorder.start()
    phase.value = 'listening'
    teacherBubble.value = '我在听，大声说吧！'
    recordTimer = setTimeout(stopListening, MAX_RECORD_MS)
  } catch (error) {
    console.warn('Microphone unavailable, fallback to choice:', error)
    ElMessage.info('麦克风不可用，改用点选作答')
    enterChoiceMode()
  }
}

async function stopListening() {
  if (phase.value !== 'listening') return
  clearTimers()
  phase.value = 'judging'
  teacherMood.value = 'thinking'
  teacherBubble.value = ''
  try {
    const wav = await recorder.stop()
    const asr = await fetchASR(wav, 'zh-cn')  // 学生口答中文意思，用中文 ASR 模型
    if (!asr.success || !asr.text) {
      ElMessage.info('没听清，换点选方式吧')
      enterChoiceMode()
      return
    }
    const card = currentCard.value!
    const judge = await judgeMeaning({
      word: card.word,
      meaning: card.meaning,
      example: card.example,
      child_answer: asr.text,
    })
    if (judge.verdict === 'correct' || judge.verdict === 'close') {
      await onAnswerRight(judge.feedback, asr.text)
    } else {
      await onAnswerWrong(judge.feedback)
    }
  } catch (error) {
    console.error('ASR/judge failed:', error)
    enterChoiceMode()
  }
}

function fallbackToChoice() {
  clearTimers()
  recorder.cancel()
  enterChoiceMode()
}

function enterChoiceMode() {
  const card = currentCard.value
  if (!card) return
  // 干扰项：同队列其他卡的中文意思
  const others = queue.value
    .filter(c => c.word !== card.word && c.meaning !== card.meaning)
    .map(c => c.meaning)
  const distractors = Array.from(new Set(others)).sort(() => Math.random() - 0.5).slice(0, 3)
  choiceOptions.value = [card.meaning, ...distractors].sort(() => Math.random() - 0.5)
  phase.value = 'choice'
  teacherBubble.value = '选一个你觉得对的意思'
}

async function onChoicePick(option: string) {
  if (!currentCard.value) return
  if (option === currentCard.value.meaning) {
    await onAnswerRight('答对啦！')
  } else {
    await onAnswerWrong('不是这个哦')
  }
}

// ============ 结果处理 ============

function levelByHints(): CardLevel {
  if (hintsUsed.value === 0) return 'instant'
  if (hintsUsed.value === 1) return 'hint1'
  return 'hint2plus'
}

async function onAnswerRight(feedback: string, _childSaid?: string) {
  const card = currentCard.value!
  revealed.value = true
  const level = levelByHints()
  await saveResult(card, level)
  phase.value = 'feedback'
  teacherMood.value = level === 'instant' ? 'happy' : 'encourage'
  teacherBubble.value = feedback || '真棒！'
  await teacherRef.value?.speak(teacherBubble.value, 'zh_child')
  teacherMood.value = 'happy'
}

async function onAnswerWrong(feedback: string) {
  const card = currentCard.value!
  const level: CardLevel = hintsUsed.value >= 1 ? 'hint2plus' : 'unknown'
  await revealAndExplain(card, level, feedback)
}

async function onDontKnow() {
  clearTimers()
  const card = currentCard.value!
  await revealAndExplain(card, 'unknown', '')
}

async function revealAnswer(_reason: string) {
  const card = currentCard.value!
  await revealAndExplain(card, 'hint2plus', '')
}

async function revealAndExplain(card: WordCard, level: CardLevel, prefix: string) {
  revealed.value = true
  await saveResult(card, level)
  phase.value = 'feedback'
  teacherMood.value = 'encourage'
  const explain = `${prefix ? prefix + '。' : ''}${card.word} 是「${card.meaning}」的意思。${card.example ? '比如：' + card.example : ''}`
  teacherBubble.value = explain
  await teacherRef.value?.speak(explain, 'zh_child')
}

async function saveResult(card: WordCard, level: CardLevel) {
  results.value[card.word] = level
  try {
    const res = await submitCard({
      knowledge_point_id: card.knowledge_point_id,
      item_index: card.item_index,
      word: card.word,
      level,
      hints_used: hintsUsed.value,
    })
    if (res.requeue && !requeueCards.value.some(c => c.word === card.word)) {
      requeueCards.value.push(card)
    } else if (!res.requeue) {
      requeueCards.value = requeueCards.value.filter(c => c.word !== card.word)
    }
  } catch (error) {
    console.error('Failed to submit card:', error)
  }
}

function nextCard() {
  teacherBubble.value = ''
  teacherMood.value = 'idle'
  if (currentIndex.value < queue.value.length - 1) {
    currentIndex.value++
    presentCard()
  } else {
    phase.value = 'summary'
  }
}

// ============ 当轮回流 ============

function startRequeueRound() {
  queue.value = [...requeueCards.value]
  requeueCards.value = []
  currentIndex.value = 0
  roundNo.value++
  presentCard()
}

// ============ 小结 ============

const summaryGroups = computed(() => {
  const groups: Array<{ level: CardLevel; label: string; tagType: 'success' | 'warning' | 'info' | 'danger'; words: string[] }> = [
    { level: 'instant', label: '秒答', tagType: 'success', words: [] },
    { level: 'hint1', label: '提示后会', tagType: 'info', words: [] },
    { level: 'hint2plus', label: '多次提示', tagType: 'warning', words: [] },
    { level: 'unknown', label: '还不会', tagType: 'danger', words: [] },
  ]
  for (const [word, level] of Object.entries(results.value)) {
    groups.find(g => g.level === level)?.words.push(word)
  }
  return groups.filter(g => g.words.length > 0)
})

async function confirmExit() {
  try {
    await ElMessageBox.confirm('学到一半退出，已学的卡会保留记录。确定退出吗？', '退出学习', { type: 'warning' })
    router.push('/student/english/wordcards')
  } catch {
    // 取消
  }
}

onMounted(async () => {
  try {
    const status = await getSpeechStatus()
    speechEnabled.value = status.tts
    // 服务端可用 且 本地能录音，才走口答路径（HTTP 网页拿不到麦克风）
    const blocked = checkRecorderSupport()
    asrEnabled.value = status.asr && !blocked
    if (status.asr && blocked === 'insecure_context') {
      ElMessage.info('当前网页为 HTTP 访问，无法使用麦克风，已改为点选作答（App 内可口答）')
    }
  } catch {
    speechEnabled.value = false
    asrEnabled.value = false
  }
  await loadQueue()
})

onBeforeUnmount(() => {
  clearTimers()
  recorder.cancel()
  teacherRef.value?.stop()
})
</script>

<style scoped>
.wordcard-study {
  max-width: 560px;
  margin: 0 auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
  min-height: 75vh;
}

.study-header {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.round-progress {
  font-size: 14px;
  color: var(--text-secondary);
  display: flex;
  align-items: center;
  gap: 6px;
}

.round-tag {
  background: #fdf6ec;
  color: #e6a23c;
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 10px;
}

.pack-name {
  font-size: 13px;
  color: var(--text-tertiary);
  max-width: 140px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* 单词卡 */
.word-card {
  position: relative;
  width: 100%;
  background: var(--bg-primary);
  border-radius: 20px;
  padding: 32px 24px 20px;
  text-align: center;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.08);
  border: 3px solid #ffe3ad;
}

.word-card.review {
  border-color: #a0cfff;
}

.review-badge {
  position: absolute;
  top: 0;
  left: 0;
  background: var(--color-primary);
  color: white;
  font-size: 12px;
  padding: 3px 12px;
  border-radius: 18px 0 12px 0;
}

.word-main {
  font-size: 44px;
  font-weight: bold;
  color: var(--text-primary);
  letter-spacing: 1px;
}

.word-phonetic {
  font-size: 16px;
  color: var(--text-tertiary);
  margin-top: 4px;
}

.replay-btn {
  margin-top: 8px;
  color: #f5a623;
}

.reveal-box {
  margin-top: 14px;
  padding: 12px;
  background: #f0f9eb;
  border-radius: 12px;
}

.reveal-meaning {
  font-size: 22px;
  font-weight: 600;
  color: #67c23a;
}

.reveal-example {
  font-size: 14px;
  color: var(--text-secondary);
  margin-top: 6px;
  line-height: 1.6;
}

/* 操作区 */
.action-area {
  width: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  min-height: 120px;
  justify-content: center;
}

.know-btn {
  width: 80%;
  height: 56px;
  font-size: 19px;
  font-weight: 600;
}

.dontknow-btn {
  width: 50%;
}

.ask-entry {
  color: #b5651d;
  font-size: 14px;
}

/* 录音 */
.listening-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

.mic-wave {
  display: flex;
  gap: 5px;
  align-items: flex-end;
  height: 36px;
}

.wave-bar {
  width: 6px;
  height: 12px;
  border-radius: 3px;
  background: var(--color-primary);
  animation: wave 0.9s ease-in-out infinite;
}

@keyframes wave {
  0%, 100% { height: 10px; }
  50% { height: 32px; }
}

.listening-tip, .judging-tip, .choice-tip {
  font-size: 14px;
  color: var(--text-secondary);
  display: flex;
  align-items: center;
  gap: 8px;
}

/* 点选 */
.choice-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 10px;
  width: 100%;
}

.choice-btn {
  height: 52px;
  font-size: 16px;
  margin: 0 !important;
}

/* 小结 */
.summary-view {
  width: 100%;
}

.summary-card {
  background: var(--bg-primary);
  border-radius: 16px;
  padding: 24px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.08);
}

.summary-title {
  text-align: center;
  font-size: 22px;
  font-weight: bold;
  color: var(--text-primary);
  margin-bottom: 18px;
}

.summary-group {
  margin-bottom: 14px;
}

.group-label {
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 8px;
}

.group-label.instant { color: #67c23a; }
.group-label.hint1 { color: var(--color-primary); }
.group-label.hint2plus { color: #e6a23c; }
.group-label.unknown { color: #f56c6c; }

.group-words {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.summary-actions {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 20px;
}

.fade-enter-active { transition: all 0.3s ease; }
.fade-enter-from { opacity: 0; transform: translateY(8px); }

@media (max-width: 768px) {
  .wordcard-study { padding: 12px; }
  .word-main { font-size: 36px; }
  .know-btn { width: 100%; min-height: 52px; }
  .dontknow-btn { width: 70%; min-height: 44px; }
}
</style>
