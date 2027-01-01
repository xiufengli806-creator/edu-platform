<template>
  <div class="roleplay-play" v-loading="loading">
    <!-- 顶部进度 -->
    <div class="play-header">
      <el-button text aria-label="退出扮演" @click="confirmExit"><el-icon><Close /></el-icon></el-button>
      <div class="progress-info">{{ doneMyLines }} / {{ totalMyLines }} 句</div>
      <span class="play-title">{{ title }}</span>
    </div>
    <el-progress :percentage="progressPercent" :show-text="false" :stroke-width="8" color="#f5a623" class="progress-bar" />

    <!-- 开演前的启动覆盖层（移动端音频需用户手势触发） -->
    <div v-if="phase === 'ready'" class="start-overlay">
      <DigitalTeacher :mood="'happy'" :bubble="`你演 ${myRoleName}，我来演其他角色，准备好了吗？`" />
      <el-button type="primary" size="large" round class="start-btn" @click="startActing">
        🎬 开演！
      </el-button>
    </div>

    <template v-else>
      <!-- 对话记录流 -->
      <div ref="transcriptRef" class="transcript">
        <div
          v-for="item in transcript"
          :key="item.line_index"
          class="line-bubble"
          :class="item.role === myRoleId ? 'mine' : 'theirs'"
        >
          <div class="bubble-role">{{ roleNameOf(item.role) }}</div>
          <div class="bubble-body">
            <div class="bubble-en">
              <template v-if="item.word_results && item.word_results.length > 0">
                <span
                  v-for="(seg, i) in highlightSegments(item.en, item.word_results)"
                  :key="i"
                  :class="{ 'word-wrong': seg.wrong }"
                >{{ seg.text }}</span>
              </template>
              <template v-else>{{ item.en }}</template>
            </div>
            <div class="bubble-zh">{{ item.zh }}</div>
            <div v-if="item.score !== undefined" class="bubble-score">
              {{ scoreEmoji(item.score) }} {{ Math.round(item.score * 100) }} 分
            </div>
          </div>
        </div>
      </div>

      <!-- 数字人 -->
      <div class="teacher-dock">
        <DigitalTeacher
          ref="teacherRef"
          :mood="teacherMood"
          :bubble="teacherBubble"
          :speech-enabled="ttsEnabled"
          @update:mood="teacherMood = $event"
        />
      </div>

      <!-- 当前操作区 -->
      <div class="action-area">
        <!-- 系统角色说话中 -->
        <div v-if="phase === 'system_speaking'" class="system-speaking">
          <el-icon class="is-loading" :size="20"><Loading /></el-icon>
          {{ roleNameOf(currentLine?.role ?? '') }} 正在说…
        </div>

        <!-- 轮到孩子 -->
        <template v-else-if="phase === 'my_turn'">
          <div class="my-line-card">
            <div class="my-line-label">轮到你啦！（{{ myRoleName }}）</div>
            <div v-if="difficulty === 'read'" class="my-line-en">{{ currentLine?.en }}</div>
            <div v-if="difficulty !== 'blind'" class="my-line-zh">{{ currentLine?.zh }}</div>
            <div v-if="difficulty === 'blind'" class="my-line-blind">凭记忆说出你的台词</div>
          </div>
          <div class="turn-actions">
            <el-button v-if="micEnabled" type="danger" size="large" round class="rec-btn" @click="startRecording">
              <el-icon><Microphone /></el-icon> 按下开始读
            </el-button>
            <template v-else>
              <el-button type="primary" size="large" round @click="playStandard(currentIndex)">
                听一听这句
              </el-button>
              <el-button size="large" round @click="skipEvaluation">我读完了，下一句</el-button>
            </template>
            <el-button v-if="attempts > 0" text @click="skipEvaluation">这句先跳过</el-button>
          </div>
        </template>

        <!-- 录音中 -->
        <div v-else-if="phase === 'recording'" class="recording-box">
          <div class="mic-wave">
            <span v-for="i in 5" :key="i" class="wave-bar" :style="{ animationDelay: `${i * 0.12}s` }" />
          </div>
          <div class="recording-tip">大声读出你的台词…</div>
          <el-button type="primary" size="large" round @click="stopRecording">读完了</el-button>
        </div>

        <!-- 评测中 -->
        <div v-else-if="phase === 'evaluating'" class="system-speaking">
          <el-icon class="is-loading" :size="20"><Loading /></el-icon>
          小老师在听你的发音…
        </div>

        <!-- 单句反馈 -->
        <template v-else-if="phase === 'feedback'">
          <div class="feedback-box" :class="lastResult && lastResult.score >= 0.5 ? 'good' : 'retry'">
            <div class="feedback-text">{{ lastResult?.feedback }}</div>
            <div v-if="wrongWordsOf(lastResult).length > 0" class="feedback-words">
              注意这些词：
              <el-tag v-for="w in wrongWordsOf(lastResult)" :key="w" type="danger" effect="plain" size="small">{{ w }}</el-tag>
            </div>
          </div>
          <div class="turn-actions">
            <template v-if="canRetry">
              <el-button type="warning" size="large" round @click="retryLine">再来一次</el-button>
              <el-button size="large" round @click="advanceAfterFeedback">继续往下演</el-button>
            </template>
            <el-button v-else type="primary" size="large" round @click="advanceAfterFeedback">
              {{ hasNextLine ? '继续' : '演完啦，看成绩！' }}
            </el-button>
          </div>
        </template>

        <!-- 收尾 -->
        <div v-else-if="phase === 'finishing'" class="system-speaking">
          <el-icon class="is-loading" :size="20"><Loading /></el-icon>
          正在统计成绩…
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter, onBeforeRouteLeave } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Close, Loading, Microphone } from '@element-plus/icons-vue'
import DigitalTeacher from '@/components/digital-teacher/DigitalTeacher.vue'
import type { TeacherMood } from '@/components/digital-teacher/DigitalTeacher.vue'
import { getSpeechStatus } from '@/api/speech'
import { WavRecorder, checkRecorderSupport } from '@/utils/wavRecorder'
import {
  startRoleplay,
  submitRoleplayLine,
  fetchLineTTS,
  finishRoleplay,
} from '@/api/roleplay'
import type { RoleplayLine, RoleplayRole, RoleplayDifficulty, LineResult, WordResult } from '@/api/roleplay'

type Phase = 'ready' | 'system_speaking' | 'my_turn' | 'recording' | 'evaluating' | 'feedback' | 'finishing'

interface TranscriptItem {
  line_index: number
  role: string
  en: string
  zh: string
  score?: number
  word_results?: WordResult[]
}

const route = useRoute()
const router = useRouter()

const loading = ref(true)
const phase = ref<Phase>('ready')

const sessionId = ref('')
const title = ref('')
const roles = ref<RoleplayRole[]>([])
const lines = ref<RoleplayLine[]>([])
const myRoleId = ref('')
const difficulty = ref<RoleplayDifficulty>('read')

const currentIndex = ref(0)
const attempts = ref(0)
const lastResult = ref<LineResult | null>(null)
const transcript = ref<TranscriptItem[]>([])
const transcriptRef = ref<HTMLElement | null>(null)

const teacherRef = ref<InstanceType<typeof DigitalTeacher> | null>(null)
const teacherMood = ref<TeacherMood>('idle')
const teacherBubble = ref('')

const ttsEnabled = ref(false)
const asrEnabled = ref(false)
const micEnabled = ref(false)

const recorder = new WavRecorder()
let lineAudio: HTMLAudioElement | null = null
let exiting = false

const MAX_ATTEMPTS = 2

const currentLine = computed(() => lines.value[currentIndex.value] ?? null)
const hasNextLine = computed(() => currentIndex.value < lines.value.length - 1)
const myRoleName = computed(() => roleNameOf(myRoleId.value))
const totalMyLines = computed(() => lines.value.filter(l => l.role === myRoleId.value).length)
const doneMyLines = computed(() =>
  transcript.value.filter(t => t.role === myRoleId.value && t.score !== undefined).length
)
const progressPercent = computed(() =>
  lines.value.length === 0 ? 0 : Math.round((transcript.value.length / lines.value.length) * 100)
)
const canRetry = computed(
  () => !!lastResult.value && lastResult.value.retry && attempts.value < MAX_ATTEMPTS
)

function roleNameOf(roleId: string): string {
  return roles.value.find(r => r.id === roleId)?.name ?? roleId
}

function scoreEmoji(score: number): string {
  if (score >= 0.8) return '优秀'
  if (score >= 0.5) return '不错'
  return '加油'
}

function wrongWordsOf(result: LineResult | null): string[] {
  if (!result) return []
  return result.word_results.filter(w => w.status !== 'correct').map(w => w.word)
}

/** 把整句英文按错词切分，供模板高亮标红 */
function highlightSegments(en: string, wordResults: WordResult[]) {
  const wrongSet = new Set(
    wordResults.filter(w => w.status !== 'correct').map(w => w.word.toLowerCase())
  )
  return en.split(/(\s+)/).map(part => ({
    text: part,
    wrong: wrongSet.has(part.toLowerCase().replace(/[^a-z']/g, '')),
  }))
}

async function scrollTranscript() {
  await nextTick()
  transcriptRef.value?.scrollTo({ top: transcriptRef.value.scrollHeight, behavior: 'smooth' })
}

// ============ 流程推进 ============

function startActing() {
  phase.value = 'system_speaking'
  void processLine()
}

/** 处理当前句：系统角色 → 自动播报后推进；孩子角色 → 等待录音 */
async function processLine() {
  const line = currentLine.value
  if (!line) {
    await doFinish()
    return
  }

  if (line.role !== myRoleId.value) {
    phase.value = 'system_speaking'
    transcript.value.push({
      line_index: currentIndex.value,
      role: line.role,
      en: line.en,
      zh: line.zh,
    })
    await scrollTranscript()
    teacherMood.value = 'speaking'
    await playStandard(currentIndex.value)
    teacherMood.value = 'idle'
    advanceIndex()
  } else {
    attempts.value = 0
    lastResult.value = null
    phase.value = 'my_turn'
  }
}

function advanceIndex() {
  if (hasNextLine.value) {
    currentIndex.value += 1
    void processLine()
  } else {
    void doFinish()
  }
}

/** 播放某句的标准发音（系统台词播报 / 示范）；TTS 不可用时静默降级为阅读延时 */
async function playStandard(lineIndex: number): Promise<void> {
  const line = lines.value[lineIndex]
  if (!line) return
  if (!ttsEnabled.value) {
    await new Promise(resolve => setTimeout(resolve, Math.min(800 + line.en.length * 60, 3000)))
    return
  }
  try {
    const url = await fetchLineTTS(sessionId.value, lineIndex)
    await new Promise<void>((resolve) => {
      lineAudio = new Audio(url)
      lineAudio.onended = () => { URL.revokeObjectURL(url); resolve() }
      lineAudio.onerror = () => { URL.revokeObjectURL(url); resolve() }
      lineAudio.play().catch(() => resolve())
    })
  } catch {
    // 合成失败不阻断流程
  }
}

// ============ 录音与评测 ============

async function startRecording() {
  try {
    await recorder.start()
    phase.value = 'recording'
  } catch (error) {
    micEnabled.value = false
    ElMessage.warning(error instanceof Error ? error.message : '麦克风不可用，已切换为跟读模式')
  }
}

async function stopRecording() {
  phase.value = 'evaluating'
  try {
    const wav = await recorder.stop()
    const result = await submitRoleplayLine(sessionId.value, currentIndex.value, wav)
    attempts.value += 1
    lastResult.value = result
    phase.value = 'feedback'

    if (result.score >= 0.8) {
      teacherMood.value = 'happy'
      teacherBubble.value = result.feedback
    } else if (result.score >= 0.5) {
      teacherMood.value = 'encourage'
      teacherBubble.value = result.feedback
    } else if (attempts.value < MAX_ATTEMPTS) {
      // 当场轻提示：温和示范一遍
      teacherMood.value = 'encourage'
      teacherBubble.value = '我们再来一次这句好吗？先听我读一遍～'
      await playStandard(currentIndex.value)
    } else {
      teacherMood.value = 'encourage'
      teacherBubble.value = '没关系，复盘的时候再练！'
    }
  } catch (error) {
    console.error('Line evaluation failed:', error)
    ElMessage.error('这句评测失败了，再试一次吧')
    phase.value = 'my_turn'
  }
}

function retryLine() {
  teacherBubble.value = ''
  phase.value = 'my_turn'
}

/** 反馈后推进：把带评测结果的台词落进对话流 */
function advanceAfterFeedback() {
  const line = currentLine.value
  if (line && lastResult.value) {
    transcript.value.push({
      line_index: currentIndex.value,
      role: line.role,
      en: line.en,
      zh: line.zh,
      score: lastResult.value.score,
      word_results: lastResult.value.word_results,
    })
    void scrollTranscript()
  }
  teacherBubble.value = ''
  advanceIndex()
}

/** 无麦克风/主动跳过：不评测，直接推进 */
function skipEvaluation() {
  const line = currentLine.value
  if (line) {
    transcript.value.push({
      line_index: currentIndex.value,
      role: line.role,
      en: line.en,
      zh: line.zh,
    })
    void scrollTranscript()
  }
  teacherBubble.value = ''
  advanceIndex()
}

// ============ 完成 ============

async function doFinish() {
  phase.value = 'finishing'
  try {
    await finishRoleplay(sessionId.value)
    exiting = true
    router.replace(`/student/english/roleplay/review/${sessionId.value}`)
  } catch (error) {
    console.error('Failed to finish roleplay:', error)
    ElMessage.error('成绩统计失败')
    router.replace('/student/english/roleplay')
  }
}

function confirmExit() {
  // 确认逻辑统一由路由守卫处理，硬件返回键/顶栏返回同样生效
  router.push('/student/english/roleplay')
}

// 拦截所有离开路径（页内关闭、顶栏返回、Android 返回键）
onBeforeRouteLeave(async (_to, _from, next) => {
  // 已完成/已确认退出时直接放行
  if (exiting) {
    next()
    return
  }
  try {
    await ElMessageBox.confirm('中途退出后本次表演不保存成绩，确定退出吗？', '退出表演', {
      confirmButtonText: '退出',
      cancelButtonText: '继续演',
      type: 'warning',
    })
    exiting = true
    next()
  } catch {
    next(false)
  }
})

// ============ 初始化 ============

onMounted(async () => {
  const textId = String(route.query.text_id ?? '')
  const roleId = String(route.query.role_id ?? '')
  const diff = String(route.query.difficulty ?? 'read') as RoleplayDifficulty
  if (!textId || !roleId) {
    router.replace('/student/english/roleplay')
    return
  }

  try {
    const [session, speech] = await Promise.all([
      startRoleplay({ text_id: textId, role_id: roleId, difficulty: diff }),
      getSpeechStatus().catch(() => ({ configured: false, tts: false, asr: false })),
    ])
    sessionId.value = session.session_id
    title.value = session.title
    roles.value = session.roles
    lines.value = session.lines
    myRoleId.value = session.role_id
    difficulty.value = session.difficulty

    ttsEnabled.value = speech.tts
    asrEnabled.value = speech.asr
    micEnabled.value = speech.asr && checkRecorderSupport() === null
    if (!micEnabled.value) {
      ElMessage.info('当前环境不能录音，已改为跟读模式（App 内可口读评分）')
    }
  } catch (error) {
    console.error('Failed to start roleplay:', error)
    ElMessage.error('开始表演失败，请稍后再试')
    router.replace('/student/english/roleplay')
    return
  } finally {
    loading.value = false
  }
})

onBeforeUnmount(() => {
  recorder.cancel()
  if (lineAudio) { lineAudio.pause(); lineAudio = null }
  if (!exiting) teacherRef.value?.stop()
})
</script>

<style scoped>
.roleplay-play {
  max-width: 720px;
  margin: 0 auto;
  padding: 12px 16px 24px;
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
  box-sizing: border-box;
}

.play-header {
  display: flex;
  align-items: center;
  gap: 10px;
}

.progress-info {
  font-weight: 600;
  color: #f5a623;
}

.play-title {
  margin-left: auto;
  font-size: 13px;
  color: var(--text-secondary);
}

.progress-bar {
  margin: 6px 0 12px;
}

/* 启动覆盖层 */
.start-overlay {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 24px;
}

.start-btn {
  font-size: 18px;
  padding: 22px 40px;
}

/* 对话记录流 */
.transcript {
  flex: 1;
  overflow-y: auto;
  min-height: 0;
  padding: 4px 2px;
  margin-bottom: 8px;
}

.line-bubble {
  max-width: 82%;
  margin-bottom: 10px;
}

.line-bubble.theirs {
  margin-right: auto;
}

.line-bubble.mine {
  margin-left: auto;
  text-align: right;
}

.bubble-role {
  font-size: 12px;
  color: var(--text-secondary);
  margin-bottom: 2px;
}

.bubble-body {
  display: inline-block;
  text-align: left;
  background: #f4f6fa;
  border-radius: 12px;
  padding: 8px 12px;
}

.line-bubble.mine .bubble-body {
  background: #fff3e0;
  border: 1px solid #ffd9a0;
}

.bubble-en {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
}

.word-wrong {
  color: #f56c6c;
  text-decoration: underline wavy #f56c6c;
}

.bubble-zh {
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 2px;
}

.bubble-score {
  font-size: 12px;
  color: #e6a23c;
  margin-top: 4px;
}

/* 数字人 */
.teacher-dock {
  display: flex;
  justify-content: center;
  margin-bottom: 8px;
}

/* 操作区 */
.action-area {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
  max-height: 45%;
  overflow-y: auto;
}

.system-speaking {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--text-secondary);
  padding: 20px 0;
}

.my-line-card {
  width: 100%;
  background: var(--bg-primary);
  border: 2px solid #f5a623;
  border-radius: 16px;
  padding: 16px;
  text-align: center;
  box-shadow: 0 4px 12px rgba(245, 166, 35, 0.15);
}

.my-line-label {
  font-size: 13px;
  color: #f5a623;
  font-weight: 600;
  margin-bottom: 8px;
}

.my-line-en {
  font-size: 20px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 4px;
}

.my-line-zh {
  font-size: 14px;
  color: var(--text-secondary);
}

.my-line-blind {
  font-size: 16px;
  color: var(--text-secondary);
  padding: 8px 0;
}

.turn-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  justify-content: center;
}

.rec-btn {
  font-size: 16px;
  padding: 20px 32px;
}

/* 录音中 */
.recording-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 8px 0;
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
  background: #f56c6c;
  animation: wave 0.9s ease-in-out infinite;
}

@keyframes wave {
  0%, 100% { height: 10px; }
  50% { height: 34px; }
}

.recording-tip {
  color: var(--text-secondary);
  font-size: 14px;
}

/* 反馈 */
.feedback-box {
  width: 100%;
  border-radius: 12px;
  padding: 12px 16px;
  text-align: center;
}

.feedback-box.good {
  background: #f0f9eb;
  border: 1px solid #b3e19d;
}

.feedback-box.retry {
  background: #fdf6ec;
  border: 1px solid #f3d19e;
}

.feedback-text {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 6px;
}

.feedback-words {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  flex-wrap: wrap;
  font-size: 13px;
  color: var(--text-secondary);
}

@media (max-width: 640px) {
  .roleplay-play {
    padding: 8px 10px 16px;
  }
}
</style>
