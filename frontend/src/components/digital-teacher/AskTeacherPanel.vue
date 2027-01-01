<template>
  <el-drawer
    v-model="visible"
    :direction="isMobile ? 'btt' : 'rtl'"
    :size="isMobile ? '75%' : '420px'"
    :with-header="false"
    class="ask-drawer"
    @closed="onClosed"
  >
    <div class="ask-panel">
      <!-- 顶栏 -->
      <div class="ask-header">
        <span class="ask-title">问问小老师</span>
        <span class="ask-word">关于「{{ card?.word }}」</span>
        <el-button text class="ask-close" @click="visible = false">
          <el-icon :size="20"><Close /></el-icon>
        </el-button>
      </div>

      <!-- 对话区 -->
      <div ref="dialogRef" class="ask-dialog">
        <div v-if="turns.length === 0" class="ask-empty">
          <el-icon :size="32"><ChatDotRound /></el-icon>
          <p>有什么想问的？说出来或点下面的问题～</p>
        </div>
        <div
          v-for="(turn, i) in turns"
          :key="i"
          class="turn"
          :class="turn.role"
        >
          <div class="bubble">{{ turn.content }}</div>
        </div>
        <div v-if="thinking" class="turn teacher">
          <div class="bubble thinking">
            <el-icon class="is-loading"><Loading /></el-icon> 小老师在想…
          </div>
        </div>
      </div>

      <!-- 追问建议 -->
      <div v-if="suggestions.length" class="suggest-row">
        <button
          v-for="(s, i) in suggestions"
          :key="i"
          class="suggest-chip"
          :disabled="thinking || reachedLimit"
          @click="submitQuestion(s)"
        >{{ s }}</button>
      </div>

      <!-- 预置问题（对话未开始时展示） -->
      <div v-else-if="turns.length === 0" class="suggest-row preset">
        <button
          v-for="(q, i) in presetQuestions"
          :key="i"
          class="suggest-chip"
          :disabled="thinking"
          @click="submitQuestion(q)"
        >{{ q }}</button>
      </div>

      <!-- 达到轮次上限提示 -->
      <div v-if="reachedLimit" class="limit-tip">
        问得真多！我们先把「{{ card?.word }}」记住吧～
      </div>

      <!-- 底部操作：语音提问 -->
      <div v-if="asrEnabled && !reachedLimit" class="ask-footer">
        <button
          class="voice-btn"
          :class="{ recording }"
          :disabled="thinking"
          @click="toggleRecord"
        >
          <el-icon :size="22"><Microphone /></el-icon>
          {{ recording ? '说完了，点这里' : '按住说 / 点这里问' }}
        </button>
      </div>
      <div v-else-if="!asrEnabled && !reachedLimit" class="ask-footer-tip">
        点上面的问题问小老师吧
      </div>
    </div>
  </el-drawer>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Close, ChatDotRound, Loading, Microphone } from '@element-plus/icons-vue'
import { useDevice } from '@/composables/useDevice'
import { WavRecorder } from '@/utils/wavRecorder'
import { fetchASR } from '@/api/speech'
import { askTeacher } from '@/api/wordcards'
import type { AskTurn, WordCard } from '@/api/wordcards'

const props = defineProps<{
  modelValue: boolean
  card: WordCard | null
  asrEnabled: boolean
  /** 父组件的数字人播报能力 */
  speak?: (text: string) => Promise<void>
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
}>()

const MAX_TURNS = 5

const { isMobile } = useDevice()

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit('update:modelValue', v),
})

const turns = ref<AskTurn[]>([])
const suggestions = ref<string[]>([])
const thinking = ref(false)
const recording = ref(false)
const dialogRef = ref<HTMLElement | null>(null)

const recorder = new WavRecorder()

// 孩子已提问的轮数（child 角色计数）
const childTurns = computed(() => turns.value.filter(t => t.role === 'child').length)
const reachedLimit = computed(() => childTurns.value >= MAX_TURNS)

// 预置问题（点选兜底，无麦克风也能玩）
const presetQuestions = computed(() => {
  const w = props.card?.word || '这个词'
  return [
    '这个词还能怎么用？',
    '有什么词和它意思差不多？',
    `用「${w}」编个小故事`,
    '怎么记住这个词？',
  ]
})

async function scrollToBottom() {
  await nextTick()
  if (dialogRef.value) {
    dialogRef.value.scrollTop = dialogRef.value.scrollHeight
  }
}

async function submitQuestion(question: string) {
  if (thinking.value || reachedLimit.value || !props.card) return
  const q = question.trim()
  if (!q) return

  turns.value.push({ role: 'child', content: q })
  suggestions.value = []
  thinking.value = true
  await scrollToBottom()

  try {
    const res = await askTeacher({
      word: props.card.word,
      meaning: props.card.meaning,
      example: props.card.example,
      knowledge_point_id: props.card.knowledge_point_id,
      question: q,
      history: turns.value.slice(0, -1).slice(-4),  // 不含刚 push 的本次提问
    })
    turns.value.push({ role: 'teacher', content: res.answer })
    suggestions.value = reachedLimit.value ? [] : (res.suggestions || [])
    await scrollToBottom()
    // 数字老师语音播报
    await props.speak?.(res.answer)
  } catch (error: any) {
    const msg = error?.response?.data?.detail?.message || '小老师有点累了，待会儿再问吧'
    turns.value.push({ role: 'teacher', content: msg })
    await scrollToBottom()
  } finally {
    thinking.value = false
  }
}

async function toggleRecord() {
  if (recording.value) {
    await stopRecord()
  } else {
    await startRecord()
  }
}

async function startRecord() {
  try {
    await recorder.start()
    recording.value = true
  } catch (error) {
    ElMessage.info('麦克风不可用，点上面的问题问吧')
  }
}

async function stopRecord() {
  recording.value = false
  thinking.value = true
  try {
    const wav = await recorder.stop()
    const asr = await fetchASR(wav, 'zh-cn')  // 孩子中文提问，用中文 ASR 模型
    thinking.value = false
    if (!asr.success || !asr.text) {
      ElMessage.info('没听清，再说一遍或点下面的问题')
      return
    }
    await submitQuestion(asr.text)
  } catch (error) {
    thinking.value = false
    ElMessage.info('没听清，换个方式问问吧')
  }
}

// 关闭后清空对话（本期不持久化）
function onClosed() {
  recorder.cancel()
  recording.value = false
  thinking.value = false
  turns.value = []
  suggestions.value = []
}

// 切换卡片时若面板开着也清空（避免上一张的对话串到新词）
watch(() => props.card?.word, () => {
  if (turns.value.length) onClosed()
})
</script>

<style scoped>
.ask-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: #fff8f0;
}

/* 顶栏 */
.ask-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 14px 16px;
  border-bottom: 1px solid #f0e6d8;
  flex-shrink: 0;
}

.ask-title {
  font-size: 16px;
  font-weight: 600;
  color: #b5651d;
}

.ask-word {
  font-size: 13px;
  color: #999;
  flex: 1;
}

.ask-close {
  color: #999;
  flex-shrink: 0;
}

/* 对话区 */
.ask-dialog {
  flex: 1;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.ask-empty {
  margin: auto;
  text-align: center;
  color: #c8a97e;
}

.ask-empty p {
  margin-top: 8px;
  font-size: 14px;
}

.turn {
  display: flex;
}

.turn.child {
  justify-content: flex-end;
}

.turn.teacher {
  justify-content: flex-start;
}

.bubble {
  max-width: 80%;
  padding: 10px 14px;
  border-radius: 14px;
  font-size: 15px;
  line-height: 1.6;
  word-break: break-word;
}

.turn.child .bubble {
  background: var(--color-primary);
  color: white;
  border-bottom-right-radius: 4px;
}

.turn.teacher .bubble {
  background: white;
  color: #5b3a1e;
  border: 1px solid #f0e6d8;
  border-bottom-left-radius: 4px;
}

.bubble.thinking {
  color: #b5651d;
  display: flex;
  align-items: center;
  gap: 6px;
}

/* 建议/预置问题 */
.suggest-row {
  display: flex;
  gap: 8px;
  padding: 8px 16px;
  overflow-x: auto;
  flex-shrink: 0;
  -webkit-overflow-scrolling: touch;
}

.suggest-row.preset {
  flex-wrap: wrap;
}

.suggest-chip {
  flex-shrink: 0;
  padding: 8px 14px;
  min-height: 40px;
  border: 1px solid #f5a623;
  border-radius: 20px;
  background: white;
  color: #b5651d;
  font-size: 13px;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  white-space: nowrap;
}

.suggest-chip:active {
  background: #fff0dc;
}

.suggest-chip:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.limit-tip {
  padding: 10px 16px;
  text-align: center;
  font-size: 13px;
  color: #e6a23c;
  flex-shrink: 0;
}

/* 底部 */
.ask-footer {
  padding: 12px 16px;
  padding-bottom: calc(12px + env(safe-area-inset-bottom));
  border-top: 1px solid #f0e6d8;
  flex-shrink: 0;
}

.voice-btn {
  width: 100%;
  min-height: 48px;
  border: none;
  border-radius: 24px;
  background: linear-gradient(135deg, #f5a623 0%, #f78c1f 100%);
  color: white;
  font-size: 15px;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}

.voice-btn.recording {
  background: linear-gradient(135deg, #f56c6c 0%, #e64545 100%);
  animation: pulse 1.2s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% { transform: scale(1); }
  50% { transform: scale(1.02); }
}

.voice-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.ask-footer-tip {
  padding: 14px 16px;
  padding-bottom: calc(14px + env(safe-area-inset-bottom));
  text-align: center;
  font-size: 13px;
  color: #b0a08c;
  border-top: 1px solid #f0e6d8;
  flex-shrink: 0;
}
</style>
