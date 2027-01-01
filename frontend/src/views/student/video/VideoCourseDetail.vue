<template>
  <div class="course-detail" v-loading="loading">
    <div class="head">
      <h2 class="course-title">{{ courseTitle }}</h2>
    </div>

    <div class="tabs">
      <button
        v-for="t in tabs" :key="t.key"
        class="tab" :class="{ active: active === t.key }"
        @click="switchTab(t.key)"
      >{{ t.label }}</button>
    </div>

    <!-- 多季才显示季切换条；单季系列完全不变 -->
    <div class="season-bar" v-if="seasons.length > 1">
      <button class="chip" :class="{ active: activeSeason === 0 }" @click="switchSeason(0)">全部季</button>
      <button
        v-for="s in seasons" :key="s.season"
        class="chip" :class="{ active: activeSeason === s.season }"
        @click="switchSeason(s.season)"
      >第{{ s.season }}季<span class="chip-n">{{ s.episode_count }}</span></button>
    </div>

    <div class="ep-grid" v-if="episodes.length">
      <div v-for="ep in episodes" :key="ep.id" class="ep-card" role="button" tabindex="0" :aria-label="epLabel(ep)" @click="open(ep)" @keydown.enter.prevent="open(ep)" @keydown.space.prevent="open(ep)">
        <div class="thumb">
          <img v-if="ep.thumbnail_url" :src="absUrl(ep.thumbnail_url)" :alt="ep.title" loading="lazy" />
          <div v-else class="thumb-ph">第{{ ep.episode_no }}集</div>
          <span v-if="seasons.length > 1" class="s-tag">S{{ ep.season }}E{{ ep.episode_no }}</span>
          <span v-if="ep.status === 'done'" class="st done">已学完</span>
          <span v-else-if="ep.status === 'learning'" class="st learning">学习中</span>
        </div>
        <div class="ep-title">{{ ep.title }}</div>
        <div class="ep-meta">
          <span>{{ fmtDur(ep.duration_ms) }}</span>
          <span>{{ ep.sentence_count }} 句</span>
        </div>
        <div class="ep-prog">
          <el-progress
            :percentage="epPercent(ep)"
            :stroke-width="4"
            :show-text="false"
            :color="ep.status === 'done' ? '#67c23a' : '#e6a23c'"
          />
          <span class="ep-prog-text">{{ epProgressText(ep) }}</span>
        </div>
      </div>
    </div>
    <el-empty v-else-if="!loading" description="该分类下暂无剧集" />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getCourseEpisodes, absUrl, type VideoEpisodeItem } from '@/api/video'
import { registerPageBack, unregisterPageBack } from '@/composables/usePageBack'

const route = useRoute()
const router = useRouter()
const courseId = route.params.id as string

const loading = ref(false)
const courseTitle = ref('')
const episodes = ref<VideoEpisodeItem[]>([])
const seasons = ref<{ season: number; episode_count: number }[]>([])
const activeSeason = ref(0) // 0 = 全部季
const active = ref<'all' | 'done' | 'learning' | 'new'>('all')

const tabs = [
  { key: 'all', label: '全部' },
  { key: 'done', label: '已学完' },
  { key: 'learning', label: '学习中' },
  { key: 'new', label: '未学习' },
] as const

function fmtDur(ms: number) {
  const s = Math.round((ms || 0) / 1000)
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

/** 基于句级进度推导百分比：已学完计满，否则按上次停留句序/总句数 */
function epPercent(ep: VideoEpisodeItem): number {
  if (ep.status === 'done') return 100
  const total = ep.sentence_count || 0
  if (!total) return 0
  return Math.min(100, Math.round(((ep.last_sentence_idx || 0) / total) * 100))
}

function epProgressText(ep: VideoEpisodeItem): string {
  const total = ep.sentence_count || 0
  if (ep.status === 'done') return `已学完 ${total} 句`
  const done = ep.last_sentence_idx || 0
  if (!done) return '未开始'
  return `已学 ${done}/${total} 句`
}

function epLabel(ep: VideoEpisodeItem): string {
  const prefix = seasons.value.length > 1 ? `第${ep.season}季第${ep.episode_no}集` : `第${ep.episode_no}集`
  return `${prefix}：${ep.title}`
}

async function load() {
  loading.value = true
  try {
    const res = await getCourseEpisodes(courseId, active.value, activeSeason.value || undefined)
    courseTitle.value = res.course.title
    episodes.value = res.episodes
    seasons.value = res.seasons || []
  } finally {
    loading.value = false
  }
}

function switchTab(k: typeof active.value) {
  active.value = k
  load()
}

function switchSeason(s: number) {
  activeSeason.value = s
  load()
}

function open(ep: VideoEpisodeItem) {
  router.push(`/student/videos/episode/${ep.id}`)
}

/** 逐级后退：课程详情 → 视频跟读列表（不依赖历史记录） */
function handleBack(): boolean {
  router.push('/student/videos')
  return true
}

onMounted(() => {
  registerPageBack(handleBack)
  load()
})
onUnmounted(() => unregisterPageBack(handleBack))
</script>

<style scoped>
.course-detail { max-width: 900px; margin: 0 auto; padding: 8px 16px 60px; }
.head { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
.course-title { font-size: 18px; margin: 0; flex: 1; color: var(--text-primary, #303133); }
.tabs { display: flex; gap: 20px; border-bottom: 1px solid var(--border-light, #eee); margin-bottom: 14px; }
.tab { background: none; border: none; padding: 8px 2px; font-size: 15px; color: var(--text-secondary, #606266); cursor: pointer; position: relative; }
.tab.active { color: #67c23a; font-weight: 600; }
.tab.active::after { content: ''; position: absolute; left: 0; right: 0; bottom: -1px; height: 2px; background: #67c23a; border-radius: 2px; }
.season-bar { display: flex; gap: 8px; overflow-x: auto; padding: 2px 0 10px; margin: -4px 0 6px; -webkit-overflow-scrolling: touch; }
.season-bar::-webkit-scrollbar { display: none; }
.chip { flex: 0 0 auto; border: 1px solid var(--border-light, #e4e7ed); background: #fff; color: var(--text-secondary, #606266); font-size: 13px; padding: 5px 12px; border-radius: 14px; cursor: pointer; white-space: nowrap; }
.chip.active { background: #f0f9eb; border-color: #67c23a; color: #3f8f22; font-weight: 600; }
.chip-n { margin-left: 4px; font-size: 11px; opacity: .65; }
.ep-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 16px; }
@media (min-width: 720px) { .ep-grid { grid-template-columns: repeat(3, 1fr); } }
.ep-card { cursor: pointer; }
.thumb { position: relative; aspect-ratio: 16/10; border-radius: 12px; overflow: hidden; background: #eef1f4; }
.thumb img { width: 100%; height: 100%; object-fit: cover; display: block; }
.thumb-ph { width: 100%; height: 100%; display: flex; align-items: center; justify-content: center; font-size: 18px; font-weight: 700; color: #b6bcc4; }
.st { position: absolute; top: 8px; left: 8px; font-size: 11px; padding: 2px 8px; border-radius: 10px; color: #fff; }
.s-tag { position: absolute; bottom: 8px; right: 8px; font-size: 10px; padding: 1px 6px; border-radius: 8px; color: #fff; background: rgba(0, 0, 0, .5); letter-spacing: .3px; }
.st.done { background: #67c23a; }
.st.learning { background: #e6a23c; }
.ep-title { font-size: 14px; color: var(--text-primary, #303133); margin-top: 8px; line-height: 1.35; }
.ep-meta { display: flex; gap: 12px; font-size: 12px; color: var(--text-tertiary, #909399); margin-top: 4px; }
.ep-prog { margin-top: 8px; }
.ep-prog-text { display: block; font-size: 11px; color: var(--text-tertiary, #909399); margin-top: 4px; }
.hide-sm { }
@media (max-width: 480px) { .hide-sm { display: none; } }
</style>
