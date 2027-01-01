<template>
  <section class="translation-card" aria-label="中译英">
    <header>
      <div>
        <small>说中文 · 学英文</small>
        <h2>对话翻译</h2>
      </div>
      <span>中 → 英</span>
    </header>
    <label for="translation-source">{{ sourceHint }}</label>
    <textarea
      id="translation-source"
      v-model="source"
      maxlength="1000"
      rows="3"
      placeholder="例如：我想和你一起去公园。"
      :disabled="busy || recording"
    />
    <div class="actions">
      <button
        type="button"
        class="hold-record"
        :class="{ recording, disabled: holdDisabled }"
        :disabled="holdDisabled"
        :title="asrAvailable ? '按住说话，松开结束' : '语音识别未就绪，请先打字输入'"
        @pointerdown.prevent="onHoldStart"
        @pointerup="onHoldEnd"
        @pointercancel="onHoldCancel"
        @lostpointercapture="onHoldEnd"
        @contextmenu.prevent
      >
        <span class="hold-dot" aria-hidden="true" />
        {{ recording ? '松开结束' : '按住说中文' }}
      </button>
      <el-button
        type="primary"
        :loading="busy && !recording"
        :disabled="recording || !source.trim() || !translateAvailable"
        @click="translate"
      >翻译成英文</el-button>
    </div>
    <p v-if="!asrAvailable && statusReady" class="hint" role="status">
      语音录入暂未就绪，请先打字输入中文再翻译。
    </p>
    <p v-if="recording" class="hint recording-hint" role="status">正在录音，最多 30 秒…</p>
    <div class="conversation" aria-live="polite">
      <article v-for="(item, index) in history" :key="index" class="result">
        <p class="zh">{{ item.source }}</p>
        <p class="en" lang="en">{{ item.text }}</p>
        <el-button size="small" :disabled="busy || recording || audioBusy" @click="replay(item.text)">播放英文</el-button>
      </article>
      <div v-if="recording || busy" class="result pending">
        <p>{{ recording ? '正在听…' : '正在识别 / 翻译…' }}</p>
      </div>
    </div>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
  </section>
</template>
<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import request from '@/utils/request'
import { fetchASR, fetchTTS, getSpeechStatus } from '@/api/speech'
import { WavRecorder } from '@/utils/wavRecorder'

const source = ref('')
const result = ref('')
const error = ref('')
const busy = ref(false)
const recording = ref(false)
const audioBusy = ref(false)
const playing = ref(false)
const history = ref<{ source: string; text: string }[]>([])
const asrAvailable = ref(false)
const translateAvailable = ref(true)
const statusReady = ref(false)

const sourceHint = computed(() =>
  asrAvailable.value ? '输入中文，或按住按钮说一句话' : '输入中文，翻译成英文并听发音'
)

const holdDisabled = computed(() => (busy.value && !recording.value) || !asrAvailable.value)

function message(e: any) {
  const d = e.response?.data?.detail
  return typeof d === 'string' ? d : d?.message || e.message || '服务暂时不可用，请重试'
}

async function replay(text: string) {
  clearAudio()
  result.value = text
  await play()
}

const recorder = new WavRecorder()
let audio: HTMLAudioElement | null = null
let url = ''
let disposed = false
let timer: ReturnType<typeof setTimeout> | undefined
let holdActive = false
let starting = false
let finishing = false
let pointerId: number | null = null

function clearAudio() {
  audio?.pause()
  audio = null
  playing.value = false
  if (url) URL.revokeObjectURL(url)
  url = ''
}

async function play() {
  if (audioBusy.value || !result.value) return
  audioBusy.value = true
  try {
    if (!url) {
      const next = await fetchTTS(result.value, 'en_word')
      if (disposed) {
        URL.revokeObjectURL(next)
        return
      }
      url = next
    }
    audio?.pause()
    audio = new Audio(url)
    audio.onended = () => { playing.value = false }
    await audio.play()
    playing.value = true
    error.value = ''
  } catch {
    error.value = '英文已生成，播放未成功，请点击「播放英文」重试。'
  } finally {
    audioBusy.value = false
  }
}

async function translate() {
  busy.value = true
  error.value = ''
  clearAudio()
  result.value = ''
  try {
    const response = await request.post('/api/v1/speech/translate', { text: source.value.trim() })
    if (disposed) return
    result.value = response.data.text
    history.value.push({ source: source.value, text: result.value })
    await play()
  } catch (e: any) {
    error.value = message(e)
  } finally {
    busy.value = false
  }
}

async function startHoldRecord() {
  if (!asrAvailable.value) {
    error.value = '语音识别未就绪，请先打字输入中文'
    return
  }
  error.value = ''
  busy.value = true
  starting = true
  clearAudio()
  try {
    await recorder.start()
    if (disposed || !holdActive) {
      recorder.cancel()
      return
    }
    recording.value = true
    timer = setTimeout(() => { void finishHoldRecord() }, 30000)
  } catch (e: any) {
    holdActive = false
    recording.value = false
    error.value = message(e)
  } finally {
    starting = false
    if (!recording.value) busy.value = false
  }
}

async function finishHoldRecord() {
  if (starting) {
    holdActive = false
    return
  }
  if (!recording.value || finishing) return
  finishing = true
  clearTimeout(timer)
  recording.value = false
  holdActive = false
  busy.value = true
  try {
    const wav = await recorder.stop()
    const recognized = await fetchASR(wav, 'zh-cn')
    if (disposed) return
    if (!recognized.success || !recognized.text?.trim()) {
      throw new Error((recognized as any).message || '未听清中文，请重新录音')
    }
    source.value = recognized.text
    await translate()
  } catch (e: any) {
    recorder.cancel()
    error.value = message(e)
  } finally {
    finishing = false
    busy.value = false
  }
}

function cancelHoldRecord() {
  clearTimeout(timer)
  holdActive = false
  starting = false
  finishing = false
  if (recording.value || busy.value) {
    recorder.cancel()
  }
  recording.value = false
  busy.value = false
}

function onHoldStart(e: PointerEvent) {
  if (holdDisabled.value || holdActive || recording.value) return
  if (e.button !== undefined && e.button !== 0) return
  holdActive = true
  pointerId = e.pointerId
  ;(e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId)
  void startHoldRecord()
}

function onHoldEnd(e?: PointerEvent) {
  if (pointerId != null && e && e.pointerId !== pointerId) return
  pointerId = null
  if (!holdActive && !recording.value) return
  holdActive = false
  if (recording.value) void finishHoldRecord()
  else if (starting) {
    // 松开早于麦克风就绪：等 start 里检测到 holdActive=false 后取消
  }
}

function onHoldCancel(e?: PointerEvent) {
  if (pointerId != null && e && e.pointerId !== pointerId) return
  pointerId = null
  cancelHoldRecord()
}

onMounted(async () => {
  try {
    const status = await getSpeechStatus()
    asrAvailable.value = !!status.asr
    translateAvailable.value = status.translate !== false
  } catch {
    asrAvailable.value = false
  } finally {
    statusReady.value = true
  }
})

onBeforeUnmount(() => {
  disposed = true
  clearTimeout(timer)
  recorder.cancel()
  clearAudio()
})
</script>
<style scoped>
.translation-card {
  margin: 12px 0;
  padding: 14px 16px;
  border: 3px solid #7aa896;
  border-radius: 14px;
  background: #f4faf7;
  color: #234a3e;
  box-shadow: inset 0 0 0 1px rgba(35, 74, 62, 0.08);
}
header {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 10px;
  gap: 8px;
}
header small,
.hint {
  color: #648477;
}
h2 {
  margin: 2px 0 0;
  font-size: 18px;
  line-height: 1.25;
}
header > span {
  font-weight: 700;
  letter-spacing: 1px;
  font-size: 13px;
  white-space: nowrap;
}
label {
  display: block;
  font-size: 13px;
  margin-bottom: 4px;
}
textarea {
  box-sizing: border-box;
  width: 100%;
  resize: vertical;
  border: 1px solid #c8dcd4;
  border-radius: 8px;
  padding: 8px 10px;
  font: inherit;
  font-size: 14px;
  line-height: 1.4;
  background: white;
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
  align-items: center;
}
.actions .el-button {
  margin-left: 0;
}
.hold-record {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 32px;
  padding: 6px 14px;
  border: 2px solid #7aa896;
  border-radius: 8px;
  background: #fff;
  color: #234a3e;
  font: inherit;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  user-select: none;
  touch-action: none;
  -webkit-user-select: none;
  transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}
.hold-record:hover:not(.disabled):not(.recording) {
  background: #e8f4ef;
}
.hold-record.recording {
  background: #fae8e4;
  border-color: #c84d3b;
  color: #a83f31;
}
.hold-record.disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
.hold-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: currentColor;
  flex: 0 0 auto;
}
.hold-record.recording .hold-dot {
  animation: hold-pulse 1s ease-in-out infinite;
}
@keyframes hold-pulse {
  50% { box-shadow: 0 0 0 5px rgba(200, 77, 59, 0.18); }
}
.hint {
  margin: 6px 0 0;
  font-size: 12px;
  line-height: 1.4;
}
.recording-hint {
  color: #a83f31;
}
.conversation {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 10px;
}
.result {
  background: white;
  border-radius: 10px;
  padding: 10px 12px;
  border: 1px solid #d5e6df;
}
.result.pending {
  color: #648477;
}
.result .zh {
  margin: 0 0 4px;
  font-size: 14px;
  line-height: 1.45;
  color: #4a6b5f;
}
.result .en,
.result p[lang] {
  margin: 0 0 8px;
  font-size: 17px;
  line-height: 1.45;
  color: #1687ad;
  overflow-wrap: anywhere;
}
.result.pending p {
  margin: 0;
  font-size: 14px;
}
.result .el-button {
  margin-left: 0;
}
.error {
  color: #b13f34;
  font-size: 13px;
  margin: 8px 0 0;
  line-height: 1.4;
}
</style>
