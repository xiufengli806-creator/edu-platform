<template>
  <div class="shadowing" :class="{ 'no-split': isNative }" v-loading="loading">
    <template v-if="detail">
      <!-- 顶部：返回 + 标题 + 选集 -->
      <div class="top-bar">
        <button class="app-back app-back--icon" aria-label="返回" @click="goBack()"><el-icon><ArrowLeft /></el-icon></button>
        <div class="tb-title">第{{ detail.episode_no }}集 {{ detail.title }}</div>
        <el-button size="small" text @click="openPicker">选集</el-button>
        <button v-if="isLandscape" class="tb-exit" @click="goBack">退出全屏</button>
      </div>

      <!-- 视频 -->
      <div class="video-wrap">
        <video
          ref="videoRef"
          class="player"
          :src="videoSrc"
          playsinline
          preload="metadata"
          @timeupdate="onTimeUpdate"
          @loadedmetadata="onLoaded"
          @durationchange="onLoaded"
          @progress="onProgress"
          @seeking="onProgress"
          @error="onVideoError"
        />
        <div v-if="videoFailed" class="video-fallback">视频加载失败：{{ videoErrDetail }}<br />源: {{ videoSrc }}</div>

        <!-- 进度条：当前时间 / 总时长，可点按拖拽跳转 -->
        <div
          class="v-progress"
          :class="{ dragging, disabled: !hasDuration }"
          @pointerdown="onDragStart"
          @pointermove="onDragMove"
          @pointerup="onDragEnd"
          @pointercancel="onDragEnd"
        >
          <div class="vp-times">
            <span class="vp-cur">{{ fmt(currentTime * 1000) }}</span>
            <span class="vp-divider"></span>
            <span class="vp-total">{{ hasDuration ? fmt(duration * 1000) : '--:--' }}</span>
          </div>
          <div ref="trackRef" class="vp-track">
            <div class="vp-buffer" :style="{ width: bufferedPct }"></div>
            <div class="vp-fill" :style="{ width: playedPct }"></div>
            <div class="vp-knob" :style="{ left: playedPct }"></div>
          </div>
        </div>
      </div>

      <!-- 句子列表 -->
      <div ref="listRef" class="sentence-list">
        <div
          v-for="(s, i) in sentences"
          :key="s.idx"
          :ref="el => setCardRef(el as HTMLElement, i)"
          class="sentence-card"
          :class="{ active: i === currentIdx, done: isDone(i) }"
          @click="jumpTo(i)"
        >
          <div class="sc-head">
            <span class="sc-no">{{ String(i + 1).padStart(2, '0') }}</span>
            <span class="sc-time">{{ fmt(s.start_ms) }}</span>
            <span v-if="bestScore(i)" class="sc-score" :class="scoreCls(i)">{{ bestScore(i) }}分</span>
          </div>
          <div class="sc-en">
            <span
              v-for="(w, wi) in wordsOf(i)"
              :key="wi"
              :class="wordCls(i, wi)"
            >{{ w }}</span>
          </div>
          <div v-if="showZh" class="sc-zh">{{ s.zh }}</div>
        </div>
      </div>

      <!-- 底部工具栏 -->
      <div class="toolbar">
        <button class="tb-btn" @click="openPicker"><el-icon><Grid /></el-icon><span>选集</span></button>
        <button class="tb-btn primary" @click="togglePlay">
          <el-icon><component :is="playing ? VideoPause : VideoPlay" /></el-icon><span>{{ playing ? '暂停' : '播放' }}</span>
        </button>
        <button class="tb-btn read" :class="{ recording }" @click="onReadalong">
          <el-icon><Microphone /></el-icon><span>{{ recording ? '结束录音' : 'AI跟读' }}</span>
        </button>
        <button class="tb-btn" @click="cycleMode"><el-icon><Refresh /></el-icon><span>{{ modeLabel }}</span></button>
        <el-dropdown trigger="click" @command="onMore">
          <button class="tb-btn"><el-icon><More /></el-icon><span>更多</span></button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="zh">{{ showZh ? '隐藏中文' : '显示中文' }}</el-dropdown-item>
              <el-dropdown-item command="rate">语速 {{ rate }}x</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>

      <div v-if="recording" class="rec-hint">正在录音，请朗读第 {{ currentIdx + 1 }} 句…再点「结束录音」提交评测</div>
    </template>

    <!-- 选集弹层 -->
    <el-dialog v-model="pickerVisible" title="选择剧集" width="90%" style="max-width:520px">
      <div class="picker-grid">
        <!-- 多季系列：按季插入分隔标题（单季不渲染，保持原样） -->
        <template v-for="(ep, i) in episodes" :key="ep.id">
          <div
            v-if="hasMultiSeason && (i === 0 || episodes[i - 1].season !== ep.season)"
            class="picker-season"
          >第{{ ep.season }}季</div>
          <div
            class="picker-item" :class="{ cur: ep.id === episodeId }"
            @click="goEpisode(ep.id)"
          >
            <div class="pi-no">第{{ ep.episode_no }}集</div>
            <div class="pi-title">{{ ep.title }}</div>
            <div class="pi-st" :class="ep.status">{{ statusText(ep.status) }}</div>
          </div>
        </template>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount, onUnmounted, watch, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowLeft, Grid, Microphone, Refresh, More, VideoPlay, VideoPause } from '@element-plus/icons-vue'
import {
  getEpisode, getCourseEpisodes, saveEpisodeProgress, submitReadalong, absUrl,
  type VideoEpisodeDetail, type VideoEpisodeItem, type WordResult, type EpisodeStatus,
} from '@/api/video'
import { WavRecorder, checkRecorderSupport } from '@/utils/wavRecorder'
import { registerPageBack, unregisterPageBack } from '@/composables/usePageBack'
import { isNativeApp } from '@/composables/useDevice'
import { useLandscape } from '@/composables/useLandscape'

const route = useRoute()
const router = useRouter()
const episodeId = computed(() => route.params.id as string)

const loading = ref(false)
const detail = ref<VideoEpisodeDetail | null>(null)
const sentences = computed(() => detail.value?.sentences || [])

const videoRef = ref<HTMLVideoElement | null>(null)
const listRef = ref<HTMLElement | null>(null)
const cardRefs: HTMLElement[] = []
function setCardRef(el: HTMLElement | null, i: number) { if (el) cardRefs[i] = el }

const useFallbackSrc = ref(false)
const videoSrc = computed(() => {
  const d = detail.value
  if (!d) return ''
  // 优先静态直出（原生播放器/老内核 WebView 更稳）；静态失败时回退流式端点
  const path = (useFallbackSrc.value && d.video_url_fallback)
    ? d.video_url_fallback
    : (d.video_url || d.video_url_fallback || '')
  return absUrl(path)
})
const videoFailed = ref(false)
const videoErrDetail = ref('')

const currentIdx = ref(0)
const playing = ref(false)

// 播放进度条状态
const currentTime = ref(0)
const duration = ref(0)
const bufferedEnd = ref(0)
const trackRef = ref<HTMLElement | null>(null)
const dragging = ref(false)
const hasDuration = computed(() => duration.value > 0 && Number.isFinite(duration.value))
const playedPct = computed(() => hasDuration.value ? `${Math.min(100, currentTime.value / duration.value * 100)}%` : '0%')
const bufferedPct = computed(() => hasDuration.value ? `${Math.min(100, bufferedEnd.value / duration.value * 100)}%` : '0%')
const showZh = ref(true)
const rate = ref(1)

// 横屏感知：布局切换由 CSS 媒体查询完成，JS 只负责「退出全屏」入口与原生容器排除
const { isLandscape } = useLandscape()
// 原生 App（Capacitor）保持原有竖屏式布局，伪全屏只面向网页端
const isNative = ref(isNativeApp())

type Mode = 'pause' | 'continuous' | 'loop'
const mode = ref<Mode>('continuous')
const modeLabel = computed(() => ({ pause: '句末停', continuous: '连续', loop: '循环中' }[mode.value]))

// 本地进度：已听句集合 + 每句跟读结果
const listened = ref<Set<number>>(new Set())
const readResults = ref<Record<number, WordResult[]>>({})
const bestScores = ref<Record<number, number>>({})

// 句末停靠控制
let stopAtMs: number | null = null
let segmentResolve: (() => void) | null = null

// 录音
const recorder = new WavRecorder()
const recording = ref(false)

// 选集
const pickerVisible = ref(false)
const episodes = ref<VideoEpisodeItem[]>([])
/** 当前课程是否多季（决定选集弹层是否插季分隔标题） */
const hasMultiSeason = computed(() => new Set(episodes.value.map(e => e.season || 1)).size > 1)

function fmt(ms: number) {
  const s = Math.floor((ms || 0) / 1000)
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
}
function wordsOf(i: number) { return (sentences.value[i]?.en || '').split(/\s+/).filter(Boolean) }
function bestScore(i: number) { return bestScores.value[i] || 0 }
function scoreCls(i: number) { const s = bestScore(i); return s >= 80 ? 'hi' : s >= 60 ? 'mid' : 'lo' }
function isDone(i: number) { return bestScore(i) >= 60 }
function wordCls(i: number, wi: number) {
  const wr = readResults.value[i]
  if (!wr) return ''
  const target = wordsOf(i)[wi]
  const norm = (x: string) => x.toLowerCase().replace(/[^a-z']/g, '')
  const hit = wr.find(w => norm(w.word) === norm(target))
  if (!hit) return ''
  return hit.status === 'correct' ? 'w-ok' : hit.status === 'missing' ? 'w-miss' : 'w-bad'
}
function statusText(s: EpisodeStatus) { return s === 'done' ? '已学完' : s === 'learning' ? '学习中' : '未学习' }

async function load() {
  loading.value = true
  videoFailed.value = false
  useFallbackSrc.value = false
  duration.value = 0
  currentTime.value = 0
  bufferedEnd.value = 0
  stopAtMs = null
  try {
    const d = await getEpisode(episodeId.value)
    detail.value = d
    // 合并服务端进度
    listened.value = new Set()
    bestScores.value = {}
    for (const [k, st] of Object.entries(d.sentence_states || {})) {
      const i = Number(k)
      if (st.listened) listened.value.add(i)
      if (st.best_score) bestScores.value[i] = st.best_score
    }
    currentIdx.value = Math.min(d.last_sentence_idx || 0, Math.max(0, d.sentences.length - 1))
    await nextTick()
    seekToSentence(currentIdx.value, false)
    scrollToCurrent()
    // 续读询问
    if (d.last_sentence_idx > 0 && d.status !== 'done') {
      try {
        await ElMessageBox.confirm(`上次学到第 ${d.last_sentence_idx + 1} 句，继续吗？`, '继续学习',
          { confirmButtonText: '继续', cancelButtonText: '从头开始', type: 'info' })
      } catch {
        currentIdx.value = 0
        seekToSentence(0, false)
      }
    }
  } finally {
    loading.value = false
  }
}

function onLoaded() {
  const v = videoRef.value
  if (!v) return
  duration.value = Number.isFinite(v.duration) ? v.duration : 0
  v.playbackRate = rate.value
}

function onProgress() {
  const v = videoRef.value
  if (!v || !v.buffered.length) return
  bufferedEnd.value = v.buffered.end(v.buffered.length - 1)
}

// ---- 进度条拖拽跳转 ----
function ratioOf(e: PointerEvent) {
  const el = trackRef.value
  if (!el) return 0
  const rect = el.getBoundingClientRect()
  if (!rect.width) return 0
  return Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width))
}

function seekToRatio(r: number) {
  const v = videoRef.value
  if (!v || !hasDuration.value) return
  const t = r * duration.value
  stopAtMs = null
  v.currentTime = t
  currentTime.value = t
  syncIdxToTime(t)
}

/** 把当前时间映射回所在句子，保持字幕高亮与视频位置一致 */
function syncIdxToTime(sec: number) {
  const list = sentences.value
  if (!list.length) return
  const t = sec * 1000
  let idx = 0
  for (let i = 0; i < list.length; i++) {
    if (list[i].start_ms <= t) idx = i
    else break
  }
  if (idx !== currentIdx.value) {
    currentIdx.value = idx
    scrollToCurrent()
  }
}

let resumeAfterDrag = false
/** WebView 下 pointerId 可能不可捕获，不能让它中断跳转 */
function capture(el: HTMLElement, id: number, release = false) {
  try {
    if (release) el.releasePointerCapture?.(id)
    else el.setPointerCapture?.(id)
  } catch { /* ignore */ }
}

function onDragStart(e: PointerEvent) {
  if (!hasDuration.value) return
  dragging.value = true
  const v = videoRef.value
  resumeAfterDrag = !!v && !v.paused
  v?.pause()
  capture(e.currentTarget as HTMLElement, e.pointerId)
  seekToRatio(ratioOf(e))
}

function onDragMove(e: PointerEvent) {
  if (!dragging.value) return
  seekToRatio(ratioOf(e))
}

function onDragEnd(e: PointerEvent) {
  if (!dragging.value) return
  dragging.value = false
  capture(e.currentTarget as HTMLElement, e.pointerId, true)
  if (resumeAfterDrag) videoRef.value?.play().catch(() => {})
  resumeAfterDrag = false
  scheduleSave()
}
// MediaError 码：1=中止 2=网络获取失败 3=解码错误 4=源不支持/无法加载(APK 常见混合内容或原生播放器拦截)
const MEDIA_ERR_TEXT: Record<number, string> = {
  1: 'ABORTED(1,加载被中止)',
  2: 'NETWORK(2,网络获取失败)',
  3: 'DECODE(3,解码错误)',
  4: 'SRC_NOT_SUPPORTED(4,源不支持或无法加载)',
}
function onVideoError() {
  const v = videoRef.value
  const code = v?.error?.code ?? -1
  const label = MEDIA_ERR_TEXT[code] || `UNKNOWN(${code})`
  videoErrDetail.value = `${label} @ ${useFallbackSrc.value ? '流式回退' : '静态直出'}`
  console.error('[video error]', label, 'src=', v?.currentSrc || v?.src)
  // 静态直出失败 → 回退到流式端点重试一次；仍失败才提示
  if (!useFallbackSrc.value && detail.value?.video_url_fallback) {
    useFallbackSrc.value = true
    nextTick(() => { videoRef.value?.load() })
    return
  }
  videoFailed.value = true
}

function seekToSentence(i: number, autoplay: boolean) {
  const v = videoRef.value
  const s = sentences.value[i]
  if (!v || !s) return
  v.currentTime = s.start_ms / 1000 + 0.03
  stopAtMs = null
  if (autoplay) v.play().catch(() => {})
}

function jumpTo(i: number) {
  currentIdx.value = i
  seekToSentence(i, true)
  scrollToCurrent()
  scheduleSave()
}

function togglePlay() {
  const v = videoRef.value
  if (!v) return
  if (v.paused) {
    // 若停在当前句末，则推进到下一句
    const s = sentences.value[currentIdx.value]
    if (s && v.currentTime * 1000 >= s.end_ms - 80) {
      if (currentIdx.value < sentences.value.length - 1) {
        currentIdx.value++
        seekToSentence(currentIdx.value, true)
        scrollToCurrent()
      } else {
        seekToSentence(currentIdx.value, true)
      }
    } else {
      v.play().catch(() => {})
    }
  } else {
    v.pause()
  }
}

function onTimeUpdate() {
  const v = videoRef.value
  if (!v) return
  playing.value = !v.paused
  const t = v.currentTime * 1000
  if (!dragging.value) currentTime.value = v.currentTime
  if (!duration.value && Number.isFinite(v.duration)) duration.value = v.duration
  const s = sentences.value[currentIdx.value]
  if (!s) return

  // 示范片段播放：到达目标即停并 resolve
  if (stopAtMs !== null && t >= stopAtMs) {
    v.pause()
    stopAtMs = null
    const r = segmentResolve; segmentResolve = null; r?.()
    return
  }

  if (t >= s.end_ms - 30) listened.value.add(currentIdx.value)

  if (!v.paused && t >= s.end_ms) {
    if (mode.value === 'loop') {
      v.currentTime = s.start_ms / 1000 + 0.03
    } else if (mode.value === 'continuous') {
      if (currentIdx.value < sentences.value.length - 1) {
        currentIdx.value++
        scrollToCurrent()
      } else {
        v.pause()
      }
      scheduleSave()
    } else {
      // pause 模式：停在句末等待
      v.pause()
      scheduleSave()
    }
  }
}

function cycleMode() {
  mode.value = ({ pause: 'continuous', continuous: 'loop', loop: 'pause' } as Record<Mode, Mode>)[mode.value]
  ElMessage({ message: `播放模式：${modeLabel.value}`, duration: 1200 })
}

function scrollToCurrent() {
  nextTick(() => {
    const el = cardRefs[currentIdx.value]
    el?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  })
}

// ============ 进度保存 ============
let saveTimer: ReturnType<typeof setTimeout> | null = null
function scheduleSave() {
  if (saveTimer) clearTimeout(saveTimer)
  saveTimer = setTimeout(doSave, 2000)
}
async function doSave() {
  if (!detail.value) return
  try {
    await saveEpisodeProgress(detail.value.id, {
      last_sentence_idx: currentIdx.value,
      listened_indices: [...listened.value],
    })
  } catch { /* silent */ }
}

// ============ AI 跟读 ============
async function onReadalong() {
  if (recording.value) { await stopAndSubmit(); return }
  if (checkRecorderSupport()) {
    ElMessage.warning('当前环境不支持录音（需 HTTPS 或 App 内使用）')
    return
  }
  // 先示范播放本句
  await playSegment(currentIdx.value)
  try {
    await recorder.start()
    recording.value = true
  } catch (e: any) {
    ElMessage.warning(e?.message || '麦克风不可用')
  }
}

function playSegment(i: number): Promise<void> {
  const v = videoRef.value
  const s = sentences.value[i]
  if (!v || !s) return Promise.resolve()
  return new Promise((resolve) => {
    v.pause()
    stopAtMs = s.end_ms
    segmentResolve = resolve
    v.currentTime = s.start_ms / 1000 + 0.03
    v.play().catch(() => { stopAtMs = null; segmentResolve = null; resolve() })
  })
}

async function stopAndSubmit() {
  const v = videoRef.value
  v?.pause()
  recording.value = false
  let wav: Blob
  try {
    wav = await recorder.stop()
  } catch {
    ElMessage.error('录音失败，请重试'); return
  }
  const idx = currentIdx.value
  try {
    const r = await submitReadalong(detail.value!.id, idx, wav)
    readResults.value[idx] = r.word_results
    bestScores.value[idx] = r.best_score
    listened.value.add(idx)
    ElMessage({ message: `${r.feedback}（${r.score} 分）`, type: r.score >= 60 ? 'success' : 'warning' })
    scheduleSave()
  } catch {
    ElMessage.error('评测失败，请稍后重试')
  }
}

// ============ 选集 ============
async function openPicker() {
  if (!detail.value) return
  pickerVisible.value = true
  const res = await getCourseEpisodes(detail.value.course_id, 'all')
  episodes.value = res.episodes
}
function goEpisode(id: string) {
  pickerVisible.value = false
  // 同级切集用 replace：避免返回时要在剧集之间一集一集退
  if (id !== episodeId.value) router.replace(`/student/videos/episode/${id}`)
}

function onMore(cmd: string) {
  if (cmd === 'zh') showZh.value = !showZh.value
  else if (cmd === 'rate') {
    rate.value = rate.value === 1 ? 0.75 : 1
    if (videoRef.value) videoRef.value.playbackRate = rate.value
  }
}

/** 逐级后退：剧集跟读 → 所属课程详情（course_id 由详情接口返回），无课程时回列表 */
function handleBack(): boolean {
  const cid = detail.value?.course_id
  router.push(cid ? `/student/videos/course/${cid}` : '/student/videos')
  return true
}

function goBack() {
  handleBack()
}

// 选集切换（同组件复用，需随 id 变化重拉）；旧条件误写成 /video/episode，实际路径是 /videos/episode，导致切集后不刷新
watch(episodeId, () => { if (episodeId.value) load() })

onMounted(() => {
  registerPageBack(handleBack)
  load()
})
onBeforeUnmount(() => { doSave(); recorder.cancel() })
onUnmounted(() => unregisterPageBack(handleBack))
</script>

<style scoped>
.shadowing { max-width: 760px; margin: 0 auto; height: calc(100vh - var(--header-height) - 40px); display: flex; flex-direction: column; overflow: hidden; }
.top-bar { flex: 0 0 auto; display: flex; align-items: center; gap: 6px; padding: 6px 12px; background: var(--bg-primary, #fff); z-index: 10; }
.tb-title { flex: 1; font-size: 15px; font-weight: 600; color: var(--text-primary, #303133); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tb-exit { border: 1px solid var(--border-light, #dcdfe6); background: none; color: var(--text-secondary, #606266); font-size: 12px; border-radius: 6px; padding: 3px 8px; cursor: pointer; }
.video-wrap { flex: 0 0 auto; position: relative; background: #000; }
.player { width: 100%; max-height: 40vh; display: block; }
.video-fallback { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; color: #fff; font-size: 14px; }
/* 视频进度条 */
.v-progress { position: absolute; left: 0; right: 0; bottom: 0; padding: 20px 14px 11px; background: linear-gradient(to top, rgba(0,0,0,.72) 0%, rgba(0,0,0,.35) 55%, rgba(0,0,0,0) 100%); touch-action: none; cursor: pointer; }
.v-progress.disabled { cursor: default; }
.vp-times { display: flex; align-items: center; gap: 6px; margin-bottom: 7px; font-size: 12px; font-variant-numeric: tabular-nums; letter-spacing: .3px; }
.vp-cur { color: #fff; font-weight: 700; }
.vp-total { color: rgba(255,255,255,.75); }
.vp-divider { width: 10px; height: 1px; background: rgba(255,255,255,.4); }
.vp-track { position: relative; height: 4px; border-radius: 3px; background: rgba(255,255,255,.24); transition: height .15s ease; }
.v-progress.dragging .vp-track { height: 7px; }
.vp-buffer { position: absolute; left: 0; top: 0; bottom: 0; border-radius: 3px; background: rgba(255,255,255,.32); transition: width .3s ease; }
.vp-fill { position: absolute; left: 0; top: 0; bottom: 0; border-radius: 3px; background: linear-gradient(90deg, #4cae4c 0%, #8ce99a 100%); }
.vp-knob { position: absolute; top: 50%; width: 12px; height: 12px; margin-left: -6px; border-radius: 50%; background: #fff; box-shadow: 0 0 0 3px rgba(103,194,58,.55), 0 2px 6px rgba(0,0,0,.4); transform: translateY(-50%) scale(.7); opacity: .9; transition: transform .15s ease, opacity .15s ease; }
.v-progress:hover .vp-knob, .v-progress.dragging .vp-knob { transform: translateY(-50%) scale(1); opacity: 1; }
.sentence-list { flex: 1 1 auto; overflow-y: auto; -webkit-overflow-scrolling: touch; padding: 12px 12px 84px; display: flex; flex-direction: column; gap: 10px; }
.sentence-card { background: var(--bg-primary, #fff); border: 1.5px solid transparent; border-radius: 12px; padding: 12px 14px; box-shadow: 0 1px 4px rgba(0,0,0,.05); cursor: pointer; }
.sentence-card.active { border-color: #67c23a; background: #f4fbf0; }
.sentence-card.done { opacity: .95; }
.sc-head { display: flex; align-items: center; gap: 10px; margin-bottom: 4px; }
.sc-no { color: #909399; font-size: 13px; }
.sc-time { font-size: 12px; color: #67c23a; border: 1px solid #b3e19d; border-radius: 10px; padding: 0 8px; }
.sc-score { margin-left: auto; font-size: 12px; font-weight: 600; }
.sc-score.hi { color: #67c23a; } .sc-score.mid { color: #e6a23c; } .sc-score.lo { color: #f56c6c; }
.sc-en { font-size: 18px; font-weight: 700; color: var(--text-primary, #303133); line-height: 1.4; word-break: break-word; }
.sc-en span { margin-right: 6px; }
.w-ok { color: #67c23a; } .w-bad { color: #f56c6c; text-decoration: underline dotted; } .w-miss { color: #c0c4cc; }
.sc-zh { font-size: 14px; color: #909399; margin-top: 4px; }
.toolbar { position: fixed; left: 0; right: 0; bottom: 0; margin: 0 auto; max-width: 760px; display: flex; justify-content: space-around; align-items: center; padding: 8px 4px calc(8px + env(safe-area-inset-bottom)); background: var(--bg-primary, #fff); border-top: 1px solid var(--border-light, #eee); z-index: 20; }
.tb-btn { display: flex; flex-direction: column; align-items: center; gap: 2px; border: none; background: none; font-size: 11px; color: var(--text-secondary, #606266); cursor: pointer; }
.tb-btn .el-icon { font-size: 22px; }
.tb-btn.primary .el-icon { color: #67c23a; }
.tb-btn.read .el-icon { color: #e6a23c; }
.tb-btn.recording { color: #f56c6c; }
.tb-btn.recording .el-icon { color: #f56c6c; animation: pulse 1s infinite; }
@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.4} }
.rec-hint { position: fixed; bottom: 76px; left: 0; right: 0; margin: 0 auto; max-width: 520px; text-align: center; background: rgba(245,108,108,.92); color: #fff; font-size: 13px; padding: 8px; border-radius: 8px; width: max-content; z-index: 25; }
.picker-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }
.picker-season { grid-column: 1 / -1; font-size: 12px; font-weight: 600; color: var(--text-secondary, #606266); padding: 2px 0 0; border-bottom: 1px solid var(--border-light, #eee); margin-top: 2px; }
.picker-item { border: 1px solid var(--border-light, #eee); border-radius: 10px; padding: 10px; cursor: pointer; }
.picker-item.cur { border-color: #67c23a; background: #f4fbf0; }
.pi-no { font-size: 12px; color: #909399; }
.pi-title { font-size: 14px; margin: 2px 0; color: var(--text-primary, #303133); }
.pi-st { font-size: 11px; }
.pi-st.done { color: #67c23a; } .pi-st.learning { color: #e6a23c; } .pi-st.new { color: #c0c4cc; }

/* ---- 横屏伪全屏：视频左 60%，句子列表右 40% 独立滚动，工具栏半透明 ----
   顶栏/侧边栏已由 MainLayout・MobileLayout 在横屏时隐藏，此处接管内容区布局；
   .no-split 用于原生 App 容器保持原样（仅网页端做伪全屏） */
@media (orientation: landscape) {
  .shadowing:not(.no-split) {
    position: relative;
    /* 三行：顶栏横向铺满 / 视频 + 句子列表分栏 / 工具栏只占左列（与视频同宽，不遮挡列表） */
    display: grid;
    grid-template-columns: minmax(0, 6fr) minmax(0, 4fr);
    grid-template-rows: auto minmax(0, 1fr) auto;
    grid-template-areas:
      "top   top"
      "video list"
      "bar   list";
    max-width: none;
    height: 100vh;
    height: 100dvh;
  }
  .shadowing:not(.no-split) .top-bar { grid-area: top; }
  .shadowing:not(.no-split) .video-wrap {
    grid-area: video;
    display: flex;
    flex-direction: column;
    min-width: 0;
    min-height: 0;
  }
  /* 解除 40vh 上限，并强制充满左列格子（否则 video 会按 16:9 固有高度溢出盖住右列） */
  .shadowing:not(.no-split) .player {
    flex: 1 1 auto;
    width: 100%;
    height: 100%;
    min-height: 0;
    max-height: none;
    object-fit: contain;
  }
  /* 句子列表：右侧 40% 独立滚动（工具栏不跨本列，无需预留底部空间） */
  .shadowing:not(.no-split) .sentence-list {
    grid-area: list;
    min-height: 0;
    padding: 10px 14px;
    border-left: 1px solid var(--border-light, #eee);
    background: var(--bg-secondary, #f5f7fa);
  }
  /* 工具栏从 fixed 改为左列内的普通流（半透明 + 模糊），与视频区底部无重叠 */
  .shadowing:not(.no-split) .toolbar {
    grid-area: bar;
    position: relative;
    left: auto;
    right: auto;
    bottom: auto;
    width: auto;
    max-width: none;
    margin: 0;
    padding: 6px 4px calc(6px + env(safe-area-inset-bottom));
    background: rgba(255, 255, 255, .82);
    backdrop-filter: blur(6px);
    -webkit-backdrop-filter: blur(6px);
    border-top: none;
  }
}
</style>
