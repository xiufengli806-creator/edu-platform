<template>
  <main class="video-dictation" @keydown.enter="onReviewEnter">
    <header class="topbar">
      <button class="back" :disabled="busy" @click="goBack">‹ {{ lesson ? '选片' : '英语听写' }}</button>
      <h1>视频听写</h1>
      <span v-if="sentence && !summary">第 {{ currentIndex + 1 }} / {{ lesson?.sentences.length }} 句</span>
    </header>

    <p v-if="error" class="notice" role="alert">{{ error }}</p>
    <p v-if="loading" class="notice" role="status">正在加载…</p>

    <section v-if="!lesson" class="library" aria-label="选择视频">
      <button v-for="clip in clips" :key="clip.id" class="clip" :disabled="busy" @click="openLesson(clip.id)">
        <img v-if="clip.cover_url" :src="absUrl(clip.cover_url)" alt="" />
        <span class="clip-meta">
          <span>{{ clip.course_title }}</span>
          <strong>{{ clip.title }}</strong>
          <span>{{ clip.sentence_count }} 句</span>
        </span>
      </button>
      <p v-if="!loading && !error && !clips.length">暂无配有逐词解析的视频。</p>
      <button v-if="error && !clips.length && !loading" @click="loadLessons">重新加载</button>
    </section>

    <section v-else-if="summary" class="summary" aria-labelledby="summary-heading">
      <h2 id="summary-heading">{{ lesson.title }} · 听写回顾</h2>
      <p>答对 {{ totals.correct }} 句 · 答错 {{ totals.incorrect }} 句 · 已查看 {{ totals.revealed }} 句</p>
      <button v-if="totals.incorrect" class="primary" @click="retryIncorrect">重练错句</button>
      <ol>
        <li v-for="(item, i) in lesson.sentences" :key="item.idx">
          <button @click="selectSentence(i, false)">
            <span>{{ reviews[item.idx]?.text }}</span>
            <span>{{ statusLabels[reviews[item.idx].status] }} · 回看</span>
          </button>
        </li>
      </ol>
    </section>

    <section v-else-if="sentence" class="practice" :aria-label="lesson.title">
      <div class="stage" :style="{ aspectRatio: 16 / (9 * (1 - lesson.crop_bottom_percent / 100)) }">
        <video ref="video" :src="absUrl(lesson.video_url)" playsinline preload="auto"
          @loadedmetadata="onMetadata" @timeupdate="checkBoundary" @pause="stopTracking"
          @ended="stopTracking" @error="onVideoError" />
        <button v-if="!started" class="start primary" :disabled="!mediaReady" @click="playSentence">
          {{ mediaReady ? '开始播放' : '正在加载视频…' }}
        </button>
        <div v-if="celebrating" class="celebration" role="status">
          <span aria-hidden="true">✦</span> 整句全对！ <span aria-hidden="true">✦</span>
        </div>
        <div v-if="started" class="subtitles" aria-label="视频内听写字幕">
          <p v-if="review || showHint" class="translation">{{ review?.translation ?? sentence.hint }}</p>
          <form v-if="!review" class="word-line" @submit.prevent="check(false)">
            <input v-for="(_, index) in currentDraft" :key="`${sentence.idx}-${index}`"
              v-model="currentDraft[index]" :style="{ '--letters': Math.max(sentence.word_lengths[index], currentDraft[index].length, 2) }"
              :data-word-index="index" :aria-label="`第 ${index + 1} 个单词`"
              autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="100"
              :disabled="busy" @keydown.space.prevent="focusWord(index + 1)"
              @keydown.enter.prevent="enterWord(index, $event)" @paste="pasteWords(index, $event)" />
          </form>
          <div v-else class="word-line review-line" aria-label="逐词解析">
            <div v-for="(word, index) in review.words" :key="index" class="word-review"
              :class="{ misspelled: word.correct === false }"
              :style="{ '--pos': partOfSpeech[word.pos]?.color ?? '#d1d5db' }">
              <span class="pos">{{ partOfSpeech[word.pos]?.label ?? word.pos }}</span>
              <strong>{{ word.word }}</strong>
              <span class="phonetic">{{ word.phonetic }}</span>
              <span class="meaning">{{ word.meaning }}</span>
              <small v-if="word.correct === false" class="wrong">你写的是 {{ word.answer }}</small>
            </div>
          </div>
        </div>
      </div>

      <nav class="segments" aria-label="句子进度">
        <button v-for="(item, i) in lesson.sentences" :key="item.idx"
          :aria-label="`第 ${i + 1} 句`" :aria-current="i === currentIndex ? 'step' : undefined"
          :class="{ complete: reviews[item.idx], current: i === currentIndex }"
          :disabled="busy || i > furthest" @click="selectSentence(i, false)" />
      </nav>
      <div class="controls">
        <button :disabled="currentIndex === 0 || busy" @click="selectSentence(currentIndex - 1, false)">‹ 上一句</button>
        <button :disabled="!mediaReady || busy" @click="playSentence">↻ 重听</button>
        <button v-if="!review" :aria-pressed="showHint" @click="showHint = !showHint">中文提示</button>
        <select v-model.number="speed" aria-label="播放速度" @change="setSpeed">
          <option :value="0.75">0.75×</option>
          <option :value="1">1×</option>
          <option :value="1.25">1.25×</option>
        </select>
        <div class="actions">
          <template v-if="!review">
            <button :disabled="!started || busy" @click="check(true)">看答案</button>
            <button class="primary" :disabled="!started || !canSubmit || busy" @click="check(false)">提交</button>
          </template>
          <button v-else class="primary" aria-keyshortcuts="Enter" @click="advance">{{ isLast ? '查看结果' : '下一句 ›' }}</button>
        </div>
      </div>
    </section>
  </main>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/store/auth'
import { absUrl } from '@/api/video'
import {
  checkVideoDictationSentence, getVideoDictationLesson, listVideoDictationLessons,
  type VideoDictationDetail, type VideoDictationLesson, type VideoDictationReview,
} from '@/api/videoDictation'

const partOfSpeech: Record<string, { label: string; color: string }> = {
  pronoun: { label: '代词', color: '#70e0de' },
  verb: { label: '动词', color: '#a8ef92' },
  noun: { label: '名词', color: '#a8c8ff' },
  adverb: { label: '副词', color: '#ffc08f' },
  adjective: { label: '形容词', color: '#e4b7ff' },
  auxiliary: { label: '助动词', color: '#e9eaa2' },
  conjunction: { label: '连词', color: '#f5bdd6' },
  proper: { label: '专有名词', color: '#94e0fd' },
  phrase: { label: '缩写', color: '#d4b2ec' },
  article: { label: '冠词', color: '#c8cffb' },
  particle: { label: '不定式标记', color: '#ddd3ad' },
  preposition: { label: '介词', color: '#bedab7' },
  interjection: { label: '感叹词', color: '#f4c8a8' },
}
const statusLabels = { correct: '答对', incorrect: '答错', revealed: '已查看' }

const router = useRouter()
const auth = useAuthStore()
const clips = ref<VideoDictationLesson[]>([])
const lesson = ref<VideoDictationDetail>()
const video = ref<HTMLVideoElement>()
const currentIndex = ref(0)
const furthest = ref(0)
const started = ref(false)
const mediaReady = ref(false)
const showHint = ref(false)
const speed = ref(1)
const summary = ref(false)
const retrying = ref(false)
const celebrating = ref(false)
const loading = ref(false)
const busy = ref(false)
const error = ref('')
const drafts = reactive<Record<number, string[]>>({})
const reviews = reactive<Record<number, VideoDictationReview>>({})

const sentence = computed(() => lesson.value?.sentences[currentIndex.value])
const currentDraft = computed(() => sentence.value ? drafts[sentence.value.idx] : [])
const review = computed(() => sentence.value ? reviews[sentence.value.idx] : undefined)
const canSubmit = computed(() => currentDraft.value.length > 0 && currentDraft.value.every(word => word.trim()))
const nextSentence = computed(() => {
  if (!lesson.value) return -1
  if (retrying.value) return lesson.value.sentences.findIndex(item => !reviews[item.idx])
  const next = currentIndex.value + 1
  return next < lesson.value.sentences.length ? next : -1
})
const isLast = computed(() => nextSentence.value < 0)
const totals = computed(() => {
  const counts = { correct: 0, incorrect: 0, revealed: 0 }
  for (const result of Object.values(reviews)) counts[result.status] += 1
  return counts
})

function progressKey(detail: VideoDictationDetail) {
  const version = detail.sentences.map(item => `${item.idx}:${item.start_ms}:${item.end_ms}:${item.word_count}`).join(',')
  return `video-dictation:${auth.user?.id}:${detail.id}:${version}`
}

function restoreProgress(detail: VideoDictationDetail) {
  try {
    const raw = localStorage.getItem(progressKey(detail))
    if (!raw) return
    const saved = JSON.parse(raw)
    for (const item of detail.sentences) {
      const draft = saved.drafts?.[item.idx]
      if (Array.isArray(draft) && draft.length === item.word_count && draft.every(word => typeof word === 'string')) {
        drafts[item.idx] = draft
      }
      const result = saved.reviews?.[item.idx]
      if (result?.status in statusLabels && result.words?.length === item.word_count) reviews[item.idx] = result
    }
    const inRange = (index: unknown): index is number =>
      typeof index === 'number' && Number.isInteger(index) && index >= 0 && index < detail.sentences.length
    if (inRange(saved.furthest)) furthest.value = saved.furthest
    if (inRange(saved.currentIndex) && saved.currentIndex <= furthest.value) currentIndex.value = saved.currentIndex
    started.value = saved.started === true
    retrying.value = saved.retrying === true
    summary.value = saved.summary === true && detail.sentences.every(item => reviews[item.idx])
  } catch {
    // Practice stays usable when local storage is unavailable.
  }
}

watch([lesson, currentIndex, furthest, started, summary, retrying, drafts, reviews], () => {
  if (!lesson.value) return
  try {
    localStorage.setItem(progressKey(lesson.value), JSON.stringify({
      currentIndex: currentIndex.value, furthest: furthest.value, started: started.value,
      summary: summary.value, retrying: retrying.value, drafts, reviews,
    }))
  } catch {
    // Browser storage can be disabled or full.
  }
}, { deep: true })

let frame = 0
let stopAt = 0
let playRequest = 0

async function loadLessons() {
  loading.value = true
  error.value = ''
  try {
    clips.value = await listVideoDictationLessons()
  } catch {
    error.value = '视频列表加载失败，请重试。'
  } finally {
    loading.value = false
  }
}

async function openLesson(id: string) {
  loading.value = true
  busy.value = true
  error.value = ''
  try {
    const detail = await getVideoDictationLesson(id)
    if (!detail.sentences.length) {
      error.value = '这段视频暂无可练习的句子。'
      return
    }
    for (const key of Object.keys(reviews)) delete reviews[Number(key)]
    for (const key of Object.keys(drafts)) delete drafts[Number(key)]
    for (const item of detail.sentences) drafts[item.idx] = Array(item.word_count).fill('')
    currentIndex.value = 0
    furthest.value = 0
    started.value = false
    mediaReady.value = false
    showHint.value = false
    summary.value = false
    retrying.value = false
    restoreProgress(detail)
    lesson.value = detail
  } catch {
    error.value = '练习加载失败，请重新选片。'
  } finally {
    loading.value = false
    busy.value = false
  }
}

function onMetadata() {
  if (!video.value || !sentence.value) return
  mediaReady.value = true
  video.value.currentTime = sentence.value.start_ms / 1000
  setSpeed()
}

function onVideoError() {
  mediaReady.value = false
  error.value = '视频无法播放，请返回选片后重试。'
  stopPlayback()
}

function setSpeed() {
  if (video.value) video.value.playbackRate = speed.value
}

function stopTracking() {
  cancelAnimationFrame(frame)
  frame = 0
}

function stopPlayback() {
  playRequest += 1
  stopAt = 0
  stopTracking()
  video.value?.pause()
}

function checkBoundary() {
  const player = video.value
  if (!player || !stopAt || player.seeking || player.currentTime < stopAt) return
  stopPlayback()
}

function trackBoundary() {
  checkBoundary()
  if (stopAt && video.value && !video.value.paused) frame = requestAnimationFrame(trackBoundary)
}

async function playSentence() {
  const player = video.value
  const item = sentence.value
  if (!player || !item || !mediaReady.value || busy.value) return
  stopTracking()
  const requestId = ++playRequest
  started.value = true
  error.value = ''
  stopAt = item.end_ms / 1000
  player.currentTime = item.start_ms / 1000
  setSpeed()
  try {
    await player.play()
    if (playRequest === requestId) {
      trackBoundary()
      if (!review.value && window.matchMedia('(pointer: fine)').matches) {
        await nextTick()
        const nextBlank = currentDraft.value.findIndex(word => !word.trim())
        focusWord(Math.max(0, nextBlank))
      }
    }
  } catch {
    if (playRequest === requestId) {
      stopPlayback()
      error.value = '播放未能开始，请点「重听」。'
    }
  }
}

async function selectSentence(index: number, autoplay: boolean) {
  if (busy.value || index < 0 || index > furthest.value) return
  stopPlayback()
  celebrating.value = false
  const wasSummary = summary.value
  summary.value = false
  if (wasSummary) mediaReady.value = false
  currentIndex.value = index
  error.value = ''
  if (video.value && sentence.value && mediaReady.value) {
    video.value.currentTime = sentence.value.start_ms / 1000
  }
  if (autoplay) await playSentence()
}

function advance() {
  const detail = lesson.value
  if (!detail || !review.value) return
  if (isLast.value) {
    retrying.value = false
    stopPlayback()
    celebrating.value = false
    summary.value = true
  } else {
    const next = nextSentence.value
    furthest.value = Math.max(furthest.value, next)
    void selectSentence(next, !reviews[detail.sentences[next].idx])
  }
}

function retryIncorrect() {
  const detail = lesson.value
  if (!detail) return
  const mistakes = detail.sentences.filter(item => reviews[item.idx]?.status === 'incorrect')
  if (!mistakes.length) return
  for (const item of mistakes) {
    delete reviews[item.idx]
    drafts[item.idx] = Array(item.word_count).fill('')
  }
  retrying.value = true
  void selectSentence(detail.sentences.indexOf(mistakes[0]), false)
}

function onReviewEnter(event: KeyboardEvent) {
  if (!review.value || summary.value || busy.value || event.isComposing) return
  if (event.target instanceof HTMLSelectElement) return
  event.preventDefault()
  if (!event.repeat) advance()
}

function focusWord(index: number) {
  document.querySelector<HTMLInputElement>(`.video-dictation input[data-word-index="${index}"]`)?.focus()
}

function enterWord(index: number, event: KeyboardEvent) {
  if (event.isComposing) return
  if (canSubmit.value) void check(false)
  else focusWord(index + 1)
}

function pasteWords(index: number, event: ClipboardEvent) {
  const words = event.clipboardData?.getData('text').trim().split(/\s+/) ?? []
  if (words.length < 2) return
  event.preventDefault()
  const count = Math.min(words.length, currentDraft.value.length - index)
  for (let i = 0; i < count; i += 1) currentDraft.value[index + i] = words[i].slice(0, 100)
  focusWord(Math.min(index + count, currentDraft.value.length - 1))
}

async function check(reveal: boolean) {
  const item = sentence.value
  if (!lesson.value || !item || !started.value || review.value || busy.value || (!reveal && !canSubmit.value)) return
  busy.value = true
  error.value = ''
  stopPlayback()
  try {
    reviews[item.idx] = await checkVideoDictationSentence(lesson.value.id, item.idx, currentDraft.value, reveal)
    celebrating.value = reviews[item.idx].status === 'correct'
    await nextTick()
    document.querySelector<HTMLButtonElement>('.video-dictation .actions .primary')?.focus()
  } catch {
    error.value = '核对失败，已保留填写内容，请重试。'
  } finally {
    busy.value = false
  }
}

function goBack() {
  stopPlayback()
  celebrating.value = false
  if (!lesson.value) {
    void router.push({ name: 'DictationHome' })
    return
  }
  lesson.value = undefined
  retrying.value = false
  summary.value = false
  error.value = ''
}

onMounted(loadLessons)
onBeforeUnmount(stopPlayback)
</script>

<style scoped>
.video-dictation {
  min-height: 100dvh;
  color: #f5f8fa;
  background: #111920;
  padding: 0 max(16px, calc((100% - 1024px) / 2)) 24px;
  font-family: "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
}
.topbar { display: flex; align-items: center; gap: 16px; min-height: 64px; }
.topbar h1 { margin: 0; flex: 1; font-size: clamp(18px, 3vw, 24px); }
.topbar span { color: #c3d2d9; font-size: 14px; white-space: nowrap; }
button, select {
  border: 0;
  border-radius: 8px;
  padding: 8px 13px;
  min-height: 40px;
  color: inherit;
  background: #2b373e;
  font: inherit;
  cursor: pointer;
}
button:disabled { opacity: .48; cursor: default; }
button:focus-visible, select:focus-visible { outline: 2px solid #5ce4cf; outline-offset: 2px; }
button[aria-pressed="true"] { background: #26534e; }
.primary { background: #56e3ca; color: #112622; font-weight: 700; }
.notice { background: #332c22; padding: 10px 14px; border-radius: 8px; }
.library { display: flex; flex-wrap: wrap; align-items: flex-start; gap: 16px; }
.clip { width: min(100%, 350px); text-align: left; padding: 0; overflow: hidden; }
.clip img { display: block; width: 100%; aspect-ratio: 16 / 9; object-fit: cover; }
.clip-meta { display: grid; gap: 6px; padding: 14px; }
.clip-meta span { color: #bfd1da; font-size: 14px; }
.clip-meta strong { font-size: 20px; }
.stage {
  position: relative;
  display: grid;
  place-items: center;
  aspect-ratio: 16 / 9;
  overflow: hidden;
  border-radius: 14px;
  background: #090e12;
}
.practice { width: min(100%, 140dvh); margin-inline: auto; }
.stage video { position: absolute; top: 0; left: 0; width: 100%; aspect-ratio: 16 / 9; object-fit: contain; }
.start { z-index: 1; }
.subtitles {
  position: absolute;
  bottom: clamp(8px, 2vw, 20px);
  left: 50%;
  width: max-content;
  max-width: 94%;
  max-height: calc(100% - 16px);
  overscroll-behavior: contain;
  overflow: auto;
  transform: translateX(-50%);
  background: rgb(10 17 20 / 84%);
  border-radius: 10px;
  padding: 10px clamp(10px, 2vw, 24px) 13px;
  text-align: center;
}
.translation { margin: 0 0 8px; font-size: clamp(14px, 2.4vw, 22px); line-height: 1.35; }
.word-line { display: flex; justify-content: center; flex-wrap: wrap; gap: 7px 12px; }
.word-line input {
  box-sizing: border-box;
  width: min(100%, calc(var(--letters) * 1ch + 12px));
  min-height: 33px;
  border: 0;
  border-bottom: 2px solid #a9bac0;
  border-radius: 0;
  outline: 0;
  padding: 1px 2px;
  color: #fff;
  background: transparent;
  text-align: center;
  font: 600 clamp(16px, 2vw, 23px)/1.3 ui-monospace, monospace;
}
.word-line input:focus { border-bottom-color: #56e3ca; }
.review-line { align-items: start; max-width: 810px; }
.word-review { display: grid; justify-items: center; gap: 4px; max-width: 100%; min-width: 34px; }
.word-review strong { min-width: 100%; border-bottom: 2px solid var(--pos); font-size: clamp(16px, 2.4vw, 24px); }
.word-review strong { overflow-wrap: anywhere; }
.word-review .meaning { max-width: 14ch; }
.misspelled strong { color: #ff9eae; border-bottom-color: #ff9eae; }
.phonetic { font-size: clamp(11px, 1.5vw, 14px); color: #c8d8dd; }
.celebration {
  position: absolute;
  z-index: 1;
  top: 8%;
  left: 50%;
  translate: -50% 0;
  padding: 6px 13px;
  border-radius: 16px;
  color: #17382c;
  background: #b2f2bc;
  font-weight: 700;
  white-space: nowrap;
  pointer-events: none;
  animation: celebrate 2.3s ease-out both;
}
.celebration span { color: #227852; }
@keyframes celebrate {
  0% { opacity: 0; transform: translateY(6px) scale(.85); }
  12% { opacity: 1; transform: scale(1.08); }
  22%, 80% { opacity: 1; transform: scale(1); }
  100% { opacity: 0; transform: scale(1); }
}
@media (prefers-reduced-motion: reduce) {
  .celebration { animation-timing-function: steps(1, end); }
  @keyframes celebrate {
    0%, 80% { opacity: 1; }
    100% { opacity: 0; }
  }
}
.pos { font-size: 11px; font-weight: 700; color: var(--pos); }
.meaning, .wrong { font-size: clamp(11px, 1.4vw, 13px); line-height: 1.25; }
.wrong { color: #ffb9c4; overflow-wrap: anywhere; }
.segments { display: flex; gap: 5px; margin: 4px 0; }
.segments button {
  position: relative;
  flex: 1;
  min-height: 24px;
  padding: 0;
  background: transparent;
  opacity: 1;
}
.segments button::before {
  content: "";
  position: absolute;
  inset: 9px 0;
  border-radius: 6px;
  background: #3a464d;
}
.segments .complete::before { background: #359789; }
.segments .current::before { background: #56e3ca; }
.controls, .actions { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.actions { margin-left: auto; }
.summary li { padding: 4px 0; }
.summary li button { display: flex; flex-wrap: wrap; gap: 8px 20px; justify-content: space-between; width: 100%; text-align: left; }
@media (max-width: 560px) {
  .video-dictation { padding-inline: 10px; }
  .controls button, .controls select { font-size: 13px; padding-inline: 8px; }
  .word-line { gap: 6px 8px; }
  .subtitles { max-width: 98%; }
}
</style>
