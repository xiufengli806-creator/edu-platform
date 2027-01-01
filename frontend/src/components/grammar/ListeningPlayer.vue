<template>
  <div class="listening-player">
    <!-- 正常：▶ 播放按钮 + 剩余次数 -->
    <div v-if="!degraded" class="lp-main">
      <button
        class="lp-play"
        :class="{ playing: isPlaying, exhausted: remaining <= 0 }"
        :disabled="isPlaying || remaining <= 0"
        @click="play"
      >
        <span class="lp-icon">{{ isPlaying ? '❚❚' : '▶' }}</span>
      </button>
      <div class="lp-info">
        <div class="lp-hint">{{ hintText }}</div>
        <div class="lp-plays" v-if="maxPlays > 0">
          还可播放 <b>{{ remaining }}</b> 次
        </div>
      </div>
    </div>

    <!-- 降级：TTS 不可用，直接显示听力原文（题目降级为阅读，不作废） -->
    <div v-else class="lp-bubble">
      <div class="lp-bubble-title">🔇 语音合成不可用，显示听力原文（已降级为阅读）</div>
      <TranscriptBubbles :audio-text="audioText" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { fetchTTS, getSpeechStatus } from '@/api/speech'
import TranscriptBubbles from '@/components/common/TranscriptBubbles.vue'

const props = withDefaults(defineProps<{
  audioText: string
  maxPlays?: number
  dialogue?: boolean
}>(), {
  maxPlays: 2,
  dialogue: false,
})

// 同一音频文本（组题共享）跨组件实例复用已合成的分块 URL
const urlCache = new Map<string, string[]>()

const isPlaying = ref(false)
const degraded = ref(false)
const playsUsed = ref(0)
let audioEl: HTMLAudioElement | null = null
let stopped = false

// NLS 实测可用英文音色（CosyVoice 后端因密钥不可用，统一走 NLS）
const NLS_FEMALE = 'Abby'   // 女声（非对话题默认）
const NLS_MALE = 'Eric'     // 男声（对话分角色）
const MALE_NAMES = new Set(['mike', 'tom', 'john', 'bob', 'david', 'sam', 'peter', 'ben', 'jack', 'bill', 'tony', 'eric', 'joe', 'tim', 'paul', 'andy', 'fred'])
const FEMALE_NAMES = new Set(['amy', 'lily', 'lucy', 'anna', 'mary', 'linda', 'kate', 'emma', 'sarah', 'helen', 'rosa', 'jane', 'grace', 'cindy', 'sue'])

// 按说话人名判性别选音色（常见教材人名）；未知则按出现顺序交替
function voiceForSpeaker(speaker: string, idx: number): string {
  const n = (speaker || '').toLowerCase()
  if (MALE_NAMES.has(n)) return NLS_MALE
  if (FEMALE_NAMES.has(n)) return NLS_FEMALE
  return idx % 2 === 0 ? NLS_FEMALE : NLS_MALE
}

const remaining = computed(() =>
  props.maxPlays > 0 ? Math.max(0, props.maxPlays - playsUsed.value) : 99
)

const hintText = computed(() => {
  if (remaining.value <= 0) return '播放次数已用完'
  return props.dialogue ? '点击播放对话' : '点击播放录音'
})

interface Seg { speaker: string; text: string }

// 将 audio_text 拆成可逐块 TTS 的片段：
// - 对话：按行拆，识别 "Speaker: text"（单音色分角色顺序播放，规避 300 字截断）
// - 短文：按句拆并合并到 ≤180 字/块，规避 TTS 单次 300 字截断
const segments = computed<Seg[]>(() => {
  const raw = props.audioText || ''
  if (!raw) return []
  const isDialogue = props.dialogue || /^\s*[\w']+\s*:/m.test(raw)
  if (isDialogue) {
    return raw
      .split('\n')
      .map(l => l.trim())
      .filter(Boolean)
      .map(line => {
        const m = line.match(/^([\w']+)\s*:\s*(.*)$/)
        return m ? { speaker: m[1], text: m[2].trim() } : { speaker: '', text: line }
      })
      .filter(s => s.text)
  }
  // 短文：按句切分后贪心合并
  const sentences = raw.match(/[^.!?]+[.!?]+/g) || [raw]
  const chunks: Seg[] = []
  let cur = ''
  for (const s of sentences) {
    const st = s.trim()
    if (!st) continue
    if (cur && (cur + ' ' + st).length > 180) {
      chunks.push({ speaker: '', text: cur.trim() })
      cur = st
    } else {
      cur = (cur + ' ' + st).trim()
    }
  }
  if (cur) chunks.push({ speaker: '', text: cur.trim() })
  return chunks
})

async function ensureUrls(): Promise<string[]> {
  const key = props.audioText
  const cached = urlCache.get(key)
  if (cached) return cached
  // 对话：按说话人分配 NLS 男/女双音色（模拟真实对话）；非对话用默认女声
  const speakerIdx = new Map<string, number>()
  for (const seg of segments.value) {
    if (seg.speaker && !speakerIdx.has(seg.speaker)) speakerIdx.set(seg.speaker, speakerIdx.size)
  }
  const urls: string[] = []
  for (const seg of segments.value) {
    const voice = seg.speaker
      ? voiceForSpeaker(seg.speaker, speakerIdx.get(seg.speaker) || 0)
      : ''
    urls.push(await fetchTTS(seg.text, 'en_word', voice))
  }
  urlCache.set(key, urls)
  return urls
}

function playUrl(url: string): Promise<void> {
  return new Promise((resolve, reject) => {
    const a = new Audio(url)
    audioEl = a
    a.onended = () => resolve()
    a.onerror = () => reject(new Error('audio error'))
    a.play().catch(reject)
  })
}

const sleep = (ms: number) => new Promise(r => setTimeout(r, ms))

async function play() {
  if (degraded.value || isPlaying.value || remaining.value <= 0) return
  isPlaying.value = true
  stopped = false
  try {
    const urls = await ensureUrls()
    for (const url of urls) {
      if (stopped) break
      await playUrl(url)
      await sleep(180)
    }
    if (!stopped) playsUsed.value++
  } catch {
    // 合成或播放失败 → 降级为文字气泡，题目仍可作答
    degraded.value = true
  } finally {
    isPlaying.value = false
  }
}

function stop() {
  stopped = true
  if (audioEl) {
    audioEl.pause()
    audioEl = null
  }
  isPlaying.value = false
}

onMounted(async () => {
  try {
    const st = await getSpeechStatus()
    if (!st.configured || !st.tts) degraded.value = true
  } catch {
    degraded.value = true
  }
})

onBeforeUnmount(stop)
</script>

<style scoped>
.listening-player {
  width: 100%;
}

.lp-main {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 14px 16px;
  background: color-mix(in srgb, var(--color-primary) 6%, var(--bg-primary));
  border: 1px solid color-mix(in srgb, var(--color-primary) 20%, var(--border-light));
  border-radius: var(--radius-lg);
}

.lp-play {
  width: 52px;
  height: 52px;
  border-radius: 50%;
  border: none;
  background: var(--color-primary);
  color: #fff;
  font-size: 20px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: transform 0.12s, opacity 0.15s;
}

.lp-play:active:not(:disabled) {
  transform: scale(0.94);
}

.lp-play.playing {
  background: var(--color-warning, #f5a623);
}

.lp-play.exhausted,
.lp-play:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.lp-icon {
  line-height: 1;
}

.lp-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.lp-hint {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.lp-plays {
  font-size: 12px;
  color: var(--text-tertiary);
}

.lp-plays b {
  color: var(--color-primary);
}

.lp-bubble {
  padding: 12px 14px;
  background: var(--bg-secondary);
  border: 1px dashed var(--border-light);
  border-radius: var(--radius-lg);
}

.lp-bubble-title {
  font-size: 12px;
  color: var(--text-tertiary);
  margin-bottom: 8px;
}
</style>
