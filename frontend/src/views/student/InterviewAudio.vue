<template>
  <section class="listening">
    <el-button plain @click="$emit('close')">← 返回人物详情</el-button>
    <h1 id="interview-audio-title" tabindex="-1">原访谈回听</h1>
    <p v-if="loading" role="status">正在读取访谈片段…</p>
    <p v-else-if="!excerpt" role="alert">访谈片段加载失败 <el-button link type="primary" @click="retry++">重试</el-button></p>
    <template v-else>
      <h2>{{ excerpt.title }}</h2>
      <p class="range">片段 {{ stamp(excerpt.start) }}–{{ stamp(excerpt.end, true) }}</p>
      <p v-if="audioLoading" role="status">正在加载录音…</p>
      <p v-else-if="audioFailed" role="alert">录音加载失败 <el-button link type="primary" @click="retry++">重试</el-button></p>
      <div v-else-if="url" class="player">
        <audio ref="audio" :src="url" preload="metadata" @loadedmetadata="initialize"
          @timeupdate="updateTime" @play="playing = true" @pause="playing = false"
          @error="audioFailed = true" />
        <el-button type="primary" :disabled="!ready" @click="toggle">{{ playing ? '暂停' : '播放' }}</el-button>
        <span class="clock">{{ stamp(time) }}</span>
        <input type="range" aria-label="片段播放进度" :aria-valuetext="stamp(time)"
          :min="excerpt.start" :max="excerpt.end" step="0.1" :value="time"
          :disabled="!ready" @input="seek(Number(($event.target as HTMLInputElement).value))" />
        <el-button plain :disabled="!ready" @click="playFrom(excerpt.start)">重听片段</el-button>
        <label class="speed">倍速
          <select v-model.number="rate" @change="setRate">
            <option :value="0.75">0.75×</option><option :value="1">1.0×</option>
            <option :value="1.25">1.25×</option><option :value="1.5">1.5×</option>
            <option :value="2">2.0×</option>
          </select>
        </label>
      </div>
      <p v-if="playFailed" role="alert">暂时无法播放，请再试一次。</p>
      <h2>访谈转写</h2>
      <p class="note">自动转写，未逐句校订。</p>
      <ol class="transcript">
        <li v-for="segment in excerpt.segments" :key="segment.start" :class="{ current: active(segment) }">
          <button type="button" :disabled="!ready" :aria-current="active(segment) ? 'true' : undefined"
            @click="playFrom(segment.start)">{{ stamp(Math.max(segment.start, excerpt.start)) }}</button>
          <span>{{ segment.text }}</span>
        </li>
      </ol>
      <a :href="excerpt.original_url" target="_blank" rel="noopener noreferrer">打开原作品 ↗</a>
    </template>
  </section>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { getInterviewAudio, getInterviewExcerpt, type InterviewEntry, type InterviewExcerpt } from '@/api/learningMethods'

const props = defineProps<{ profileId: string; entry: InterviewEntry; sourceIndex: number }>()
defineEmits<{ close: [] }>()
const retry = ref(0)
const excerpt = ref<InterviewExcerpt>()
const audio = ref<HTMLAudioElement>()
const url = ref('')
const time = ref(0)
const rate = ref(1)
const loading = ref(true)
const audioLoading = ref(false)
const audioFailed = ref(false)
const playFailed = ref(false)
const playing = ref(false)
const ready = ref(false)

watch(() => [props.profileId, props.entry.id, props.sourceIndex, retry.value] as const, async ([id, entry, index], _, onCleanup) => {
  const controller = new AbortController()
  let objectUrl = ''
  onCleanup(() => {
    controller.abort()
    audio.value?.pause()
    if (objectUrl) URL.revokeObjectURL(objectUrl)
  })
  loading.value = true
  audioLoading.value = false
  audioFailed.value = false
  playFailed.value = false
  ready.value = false
  playing.value = false
  url.value = ''
  excerpt.value = undefined
  try {
    const data = await getInterviewExcerpt(id, entry, index, controller.signal)
    if (controller.signal.aborted) return
    excerpt.value = data
    time.value = data.start
    loading.value = false
    audioLoading.value = true
    const blob = await getInterviewAudio(data.work_id, controller.signal)
    if (controller.signal.aborted) return
    objectUrl = URL.createObjectURL(blob)
    url.value = objectUrl
  } catch {
    if (!controller.signal.aborted && excerpt.value) audioFailed.value = true
  } finally {
    if (!controller.signal.aborted) {
      loading.value = false
      audioLoading.value = false
    }
  }
}, { immediate: true })

function stamp(seconds: number, roundUp = false) {
  const whole = roundUp ? Math.ceil(seconds) : Math.floor(seconds)
  return [Math.floor(whole / 60), whole % 60].map(value => String(value).padStart(2, '0')).join(':')
}

function active(segment: { start: number; end: number }) {
  return segment.start <= time.value && time.value < segment.end
}

function setRate() {
  if (audio.value) audio.value.playbackRate = rate.value
}

function seek(value: number) {
  if (!audio.value || !excerpt.value || !ready.value) return
  const target = Math.min(Math.max(value, excerpt.value.start), excerpt.value.end, audio.value.duration)
  audio.value.currentTime = target
  time.value = target
}

function initialize() {
  if (!audio.value || !Number.isFinite(audio.value.duration) || !excerpt.value) return
  ready.value = true
  setRate()
  seek(excerpt.value.start)
}

function updateTime() {
  if (!audio.value || !excerpt.value) return
  if (audio.value.currentTime >= excerpt.value.end) {
    audio.value.pause()
    seek(excerpt.value.end)
  } else {
    time.value = audio.value.currentTime
  }
}

async function playFrom(value: number) {
  if (!audio.value) return
  playFailed.value = false
  seek(value)
  try {
    await audio.value.play()
  } catch (error) {
    if (!(error instanceof DOMException && error.name === 'AbortError')) playFailed.value = true
  }
}

function toggle() {
  if (!audio.value || !excerpt.value) return
  if (!audio.value.paused) audio.value.pause()
  else void playFrom(audio.value.ended || time.value >= excerpt.value.end ? excerpt.value.start : time.value)
}
</script>

<style scoped>
.listening { padding: clamp(14px, 3vw, 24px); background: var(--el-bg-color); border: 1px solid var(--el-border-color-light); border-radius: 8px; }
h1 { margin: 16px 0; }
h2 { font-size: 18px; }
.range, .note { color: var(--el-text-color-secondary); font-size: 14px; }
.player { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; padding: 12px; background: var(--el-color-primary-light-9); border-radius: 8px; }
.player input { flex: 1 1 120px; accent-color: var(--el-color-primary); }
.clock, .transcript button { font-variant-numeric: tabular-nums; }
.speed select { padding: 4px; color: inherit; border: 1px solid var(--el-border-color); border-radius: 4px; background: var(--el-bg-color); }
.transcript { list-style: none; padding: 0; border: 1px solid var(--el-border-color-light); border-radius: 8px; overflow: hidden; }
.transcript li { display: grid; grid-template-columns: 4em 1fr; gap: 10px; padding: 10px 12px; align-items: start; line-height: 1.65; border-bottom: 1px solid var(--el-border-color-lighter); }
.transcript li:last-child { border-bottom: none; }
.transcript li.current { background: var(--el-color-primary-light-9); box-shadow: inset 3px 0 var(--el-color-primary); }
.transcript button { font: inherit; color: var(--el-color-primary); background: none; border: 0; text-align: left; text-decoration: underline; cursor: pointer; }
.transcript button:disabled { color: var(--el-text-color-secondary); cursor: default; }
a { color: var(--el-color-primary); }
</style>
