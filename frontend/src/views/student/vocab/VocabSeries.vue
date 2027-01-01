<template>
  <div class="vocab-series" v-loading="loading || mistakesLoading">
    <VocabMistakeBook v-if="reviewView" :view="reviewView" :state="mistakeState" :busy="mistakesSaving"
      @close="reviewView = null" @grade="changeMistake" />
    <template v-else>
    <!-- 顶部：回书架 + 书名（词书与册数都由目录决定） -->
    <div class="vs-head">
      <button class="app-back" @click="goShelf">
        <el-icon><ArrowLeft /></el-icon> 书架
      </button>
      <span class="vs-name">{{ meta.emoji }} {{ meta.name }}</span>
      <span v-if="meta.content_version" class="vs-ver">{{ meta.content_version }}</span>
    </div>
    <p v-if="meta.source_name" class="vs-src">词表来源：{{ meta.source_name }}</p>

    <!-- 整本进度（计划挂在「本」上，所以这里看的是整本） -->
    <div class="vs-book">
      <div class="vs-book-row">
        <div class="vs-bar"><div class="vs-fill" :style="{ width: bookPct + '%' }"></div></div>
        <span class="vs-book-text">{{ plan.completed_words || 0 }}/{{ plan.total_words || 0 }}</span>
      </div>
      <div class="vs-book-foot">
        <span class="vs-book-day" v-if="plan.has_plan">
          第 {{ plan.current_day }} / {{ plan.total_days }} 天 · 每天 {{ plan.daily_words }} 个
        </span>
        <span class="vs-book-day idle" v-else>还没定计划</span>
        <div class="vs-book-btns">
          <el-button v-if="usesKetDailyGroups(seriesKey)" size="small" round :disabled="!currentChapter" @click="cardExportOpen = true">生成单词卡</el-button>
          <el-button v-if="usesKetDailyGroups(seriesKey)" size="small" round :disabled="!chapters.length" @click="openMistakes('book')">错词本</el-button>
          <el-button v-if="usesKetDailyGroups(seriesKey)" size="small" round @click="openMistakes('stats')">单词学情</el-button>
          <el-button v-if="plan.has_plan" type="primary" size="small" round @click="goToday">今日任务</el-button>
          <el-button size="small" round @click="planVisible = true">{{ plan.has_plan ? '修改计划' : '设置计划' }}</el-button>
        </div>
      </div>
    </div>

    <!-- 分类筛选：场景书 36 册才需要 -->
    <div class="vs-cats" v-if="categories.length">
      <button
        v-for="c in categories" :key="c.value"
        class="vs-cat" :class="{ active: category === c.value }"
        @click="category = c.value"
      >{{ c.label }}</button>
    </div>

    <!-- 册标签：切册不切页（册数不定，导航可横向滚动） -->
    <div class="vs-chapters" ref="chapterBar">
      <button
        v-for="c in visibleChapters" :key="c.id"
        class="vs-chapter" :class="{ active: c.id === chapterId }"
        @click="selectChapter(c)"
      >
        <span class="vs-ch-name">{{ chapterEmoji(c) }}{{ c.name }}</span>
        <span class="vs-ch-prog">{{ c.mastered }}/{{ c.word_count }}</span>
      </button>
    </div>

    <!-- Unit 标签：PU 册内的第二层分组 -->
    <div class="vs-units" v-if="units.length > 1">
      <button
        v-for="u in units" :key="u"
        class="vs-unit" :class="{ active: u === activeUnit }"
        @click="selectUnit(u)"
      >{{ u }}</button>
    </div>

    <!-- 控制条：三态遮罩 + 掌握筛选（均用分段按钮，不用下拉） -->
    <div class="vs-controls">
      <div class="mask-seg">
        <button
          v-for="m in maskModes" :key="m.value"
          class="mask-btn" :class="{ active: maskMode === m.value }"
          @click="setMaskMode(m.value)"
        >{{ m.label }}</button>
      </div>
      <div class="mask-seg filter-seg">
        <button
          v-for="f in filterModes" :key="f.value"
          class="mask-btn" :class="{ active: filter === f.value }"
          @click="filter = f.value"
        >{{ f.label }}</button>
      </div>
    </div>

    <!-- 词表 -->
    <div class="vs-list">
      <div
        v-for="w in pagedWords" :key="wordKey(w)"
        class="vb-card" :class="{ mastered: w.status === 'mastered' }"
      >
        <div class="vb-left">
          <div class="vb-content" :class="{ covered: isMasked(w, 'mask-word') }">
          <button v-if="maskMode === 'mask-word'" type="button" class="vb-mask-toggle"
            :aria-label="isMasked(w, 'mask-word') ? '显示单词' : '遮住单词'"
            :aria-pressed="!!revealed[wordKey(w)]" @click.stop="toggleReveal(w)">
            {{ isMasked(w, 'mask-word') ? '点击显示单词' : '' }}
          </button>
          <div :inert="isMasked(w, 'mask-word')" :aria-hidden="isMasked(w, 'mask-word')">
          <div class="vb-word">{{ w.word }}</div>
          <div v-if="w.phonetic" class="vb-phonetic">{{ w.phonetic }}</div>
          <div v-if="phraseEns(w).length" class="vb-phrases" @click.stop>
            <div v-for="(en, i) in phraseEns(w)" :key="'ph-en-' + i" class="vb-phrase">{{ en }}</div>
          </div>
          <div v-else-if="w.type !== 'word'" class="vb-type">{{ typeLabel(w.type) }}</div>
          </div>
          </div>
          <button v-if="canPlay(w.word)" type="button" class="vb-play vb-word-play"
            :class="{ playing: playing === wordKey(w) + ':word' }"
            :disabled="playing === wordKey(w) + ':word'" title="播放单词" aria-label="播放单词"
            @click.stop="playWord(w)">🔊</button>
        </div>
        <div class="vb-right">
          <div class="vb-content" :class="{ covered: isMasked(w, 'mask-meaning') }">
          <button v-if="maskMode === 'mask-meaning'" type="button" class="vb-mask-toggle"
            :aria-label="isMasked(w, 'mask-meaning') ? '显示中文' : '遮住中文'"
            :aria-pressed="!!revealed[wordKey(w)]" @click.stop="toggleReveal(w)">
            {{ isMasked(w, 'mask-meaning') ? '点击显示中文' : '' }}
          </button>
          <div :inert="isMasked(w, 'mask-meaning')" :aria-hidden="isMasked(w, 'mask-meaning')">
          <div class="vb-meaning">{{ w.meaning }}</div>
          <div
            v-for="(s, i) in extraSenses(w)" :key="'sense-' + i"
            class="vb-sense"
          >
            <span v-if="s.pos" class="vb-pos">{{ s.pos }}</span>
            <span class="vb-sense-text">{{ s.meaning }}</span>
          </div>
          <div
            v-for="(zh, i) in phraseZhs(w)" :key="'ph-zh-' + i"
            class="vb-phrase-zh"
          >
            <span class="vb-ph-tag">短语</span>{{ zh }}
          </div>
          </div>
          </div>
          <div class="vb-actions">
          <button v-if="usesKetDailyGroups(seriesKey) && w.entry_id" type="button" class="vb-detail mistake-add"
            :disabled="mistakesSaving || mistakesLoading || !!mistakeState.pending?.[w.entry_id]"
            @click.stop="changeMistake(w.entry_id, 'add')">{{ mistakeState.pending?.[w.entry_id] ? '已收录' : '加入生词本' }}</button>
          <button type="button" class="vb-detail" @click.stop="openDetail(w)">详解 ›</button>
          <button
            class="vb-know" :class="{ on: w.status === 'mastered' }"
            :title="w.status === 'mastered' ? '已掌握' : '标记掌握'"
            :aria-label="w.status === 'mastered' ? '取消已掌握标记' : '标记为已掌握'"
            @click.stop="toggleKnow(w)"
          >✓</button>
          </div>
        </div>
      </div>
      <el-empty v-if="!loading && !wordsLoading && pagedWords.length === 0"
                :description="chapterTotal ? '该筛选下暂无词条' : '这一册还没有词条（内容待确认入库）'" />
    </div>

    <!-- 大词书分批加载：一次不铺上千条 -->
    <div v-if="hasMore" class="vs-more">
      <el-button size="small" round :loading="loadingMore" @click="loadMore">
        已加载 {{ words.length }}/{{ chapterTotal }} 个词条 · 继续加载
      </el-button>
    </div>

    <!-- 分页：一屏 6 词（横屏铺双列紧凑列表，一屏不竖滑）+ 左右翻页；与 KET 纸质日组一致 -->
    <div v-if="visibleWords.length > 0" class="vs-pager">
      <p v-if="pagerTip" class="vs-pager-tip">{{ pagerTip }}</p>
      <div class="vs-pager-nav">
        <button
          type="button" class="vs-page-btn"
          :disabled="page <= 1"
          aria-label="上一页"
          @click="prevPage"
        >‹</button>
        <span class="vs-page-ind" aria-live="polite">{{ page }} / {{ totalPages }}</span>
        <button
          type="button" class="vs-page-btn"
          :disabled="page >= totalPages"
          aria-label="下一页"
          @click="nextPage"
        >›</button>
      </div>
    </div>

    <!-- 底部：分页（横屏并进底栏，省出一行）+ 开始学习本册 -->
    <div class="vs-footer">
      <div v-if="visibleWords.length > 0" class="vs-footer-pager">
        <button
          type="button" class="vs-page-btn"
          :disabled="page <= 1"
          aria-label="上一页"
          @click="prevPage"
        >‹</button>
        <span class="vs-page-ind" aria-live="polite">{{ page }} / {{ totalPages }}</span>
        <button
          type="button" class="vs-page-btn"
          :disabled="page >= totalPages"
          aria-label="下一页"
          @click="nextPage"
        >›</button>
      </div>
      <el-button
        type="primary" size="large" round class="vs-start"
        :disabled="!currentChapter || currentChapter.word_count === 0"
        @click="startLearn"
      >
        {{ currentChapter && currentChapter.word_count === 0 ? '本册暂无词条' : `开始学习「${currentChapter?.name || ''}」` }}
      </el-button>
    </div>

    <!-- 每日计划（整本一条排期） -->
    <el-dialog v-model="planVisible" title="每日计划" width="90%" style="max-width: 360px">
      <p class="dlg-tip">整本书按册顺序连成一条词序，每天推进 {{ planDaily }} 个词条，学完自动进下一册。</p>
      <div class="daily-opts">
        <button
          v-for="n in (usesKetDailyGroups(seriesKey) ? [6] : DAILY_OPTIONS)" :key="n"
          class="daily-opt" :class="{ on: planDaily === n }"
          @click="planDaily = n"
        >{{ n }}</button>
      </div>
      <p class="dlg-est">共 {{ plan.total_words ?? 0 }} 个词条，约 {{ planDays }} 天学完整本</p>
      <template #footer>
        <el-button @click="planVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="savePlan">确定</el-button>
      </template>
    </el-dialog>
    <VocabCardExport v-if="cardExportOpen && currentChapter" :key="currentChapter.id"
      :series="seriesKey" :name="meta.name" :chapter="currentChapter"
      @close="cardExportOpen = false" />
    </template>
  </div>
</template>

<script setup lang="ts">
import VocabMistakeBook from './VocabMistakeBook.vue'
import VocabCardExport from './VocabCardExport.vue'
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import {
  getSeriesChapters, getSeriesWords, createSeriesPlan, seriesMarkMastered,
  seriesError, usesKetDailyGroups, getSeriesMistakes, updateSeriesMistake, type MistakeState,
  type SeriesChapter, type SeriesMeta, type SeriesWord, type SeriesPlan,
} from '@/api/vocabSeries'
import { fetchTTS, getSpeechStatus } from '@/api/speech'
import { useAppSettingsStore } from '@/store/appSettings'

type MaskMode = 'none' | 'mask-word' | 'mask-meaning'
type FilterKey = 'all' | 'unmastered' | 'mastered'

const DAILY_OPTIONS = [6, 5, 10, 15, 20, 30]
/** 词表一屏固定 6 词，与 KET 纸质日组一致；横屏用双列列表铺开，一屏不用竖滑 */
const PAGE_SIZE = 6
const KET_GROUP_SIZE = 6
// 大词书（初中/高中上千词）按批拉取，一次不把整册铺完
const CHUNK_SIZE = 200
const CATEGORY_LABELS: Record<string, string> = {
  all: '全部', basic: '基础', life: '生活', nature: '自然', culture: '人文', daily: '日常', fun: '趣味',
}

const route = useRoute()
const router = useRouter()
const appSettings = useAppSettingsStore()

const loading = ref(false)
// 词表区的拉取中状态：命中本地快照时先铺册与进度，词表到位前不闪「暂无词条」空态
const wordsLoading = ref(false)
const seriesKey = ref((route.query.series as string) || 'powerup')
const meta = ref<SeriesMeta>({ key: seriesKey.value, name: '', emoji: '📘' })
const chapters = ref<SeriesChapter[]>([])
const chapterId = ref((route.query.chapter as string) || '')
const category = ref('all')
const plan = ref<SeriesPlan>({ has_plan: false, series: seriesKey.value })

const words = ref<SeriesWord[]>([])
const chapterTotal = ref(0)
const loadedChunks = ref(0)
const loadingMore = ref(false)
// 词表请求序号：快速切册时只认最后一次响应；wordsChapterId 记录 words 里现在装的是哪一册
let wordsSeq = 0
let wordsChapterId = ''
const activeUnit = ref('')
const maskMode = ref<MaskMode>('none')
const filter = ref<FilterKey>('all')
const revealed = reactive<Record<string, boolean>>({})
const chapterBar = ref<HTMLElement>()

const cardExportOpen = ref(false)
const reviewView = ref<'book' | 'stats' | null>(null)
const mistakeState = ref<MistakeState>({})
const mistakesSaving = ref(false)
const mistakesLoading = ref(false)
async function refreshMistakes() {
  mistakesLoading.value = true
  try {
    mistakeState.value = await getSeriesMistakes(seriesKey.value)
    return true
  } catch (error) {
    ElMessage.error(seriesError(error, '错词记录加载失败，请重试'))
    return false
  } finally {
    mistakesLoading.value = false
  }
}
async function openMistakes(view: 'book' | 'stats') {
  if (await refreshMistakes()) reviewView.value = view
}
async function changeMistake(id: string, action: 'add' | 'correct' | 'incorrect') {
  if (mistakesSaving.value) return
  mistakesSaving.value = true
  try {
    mistakeState.value = await updateSeriesMistake(seriesKey.value, id, action)
    if (action === 'add') ElMessage.success('已加入生词本')
    else if (!mistakeState.value.pending?.[id]) ElMessage.success('两次写对，已移出待复习')
    else ElMessage.success('已记录听写结果')
  } catch (error) {
    ElMessage.error(seriesError(error, '操作失败，请重试'))
    await refreshMistakes()
  } finally {
    mistakesSaving.value = false
  }
}
onMounted(() => { if (usesKetDailyGroups(seriesKey.value)) void refreshMistakes() })

const planVisible = ref(false)
const planDaily = ref(usesKetDailyGroups(seriesKey.value) ? 6 : 10)
const saving = ref(false)

const maskModes: { value: MaskMode; label: string }[] = [
  { value: 'none', label: '无遮盖' },
  { value: 'mask-word', label: '遮单词' },
  { value: 'mask-meaning', label: '遮中文' },
]

const filterModes: { value: FilterKey; label: string }[] = [
  { value: 'all', label: '全部' },
  { value: 'unmastered', label: '未掌握' },
  { value: 'mastered', label: '已掌握' },
]

const currentChapter = computed(() => chapters.value.find(c => c.id === chapterId.value) || null)

// 只有场景书（册数多于一个分类）才需要分类筛选；normalized 词书不返分类，自然不出现这层
const categories = computed(() => {
  const set = new Set(chapters.value.map(c => c.category).filter((v): v is string => !!v))
  if (set.size < 2) return []
  const values: string[] = ['all', ...Array.from(set)]
  return values.map(v => ({ value: v, label: CATEGORY_LABELS[v] || v }))
})

const visibleChapters = computed(() =>
  category.value === 'all' ? chapters.value : chapters.value.filter(c => c.category === category.value)
)

const units = computed(() => {
  const set = new Set<string>()
  for (const w of words.value) if (w.unit) set.add(w.unit)
  return [...set].sort((a, b) => a.localeCompare(b, undefined, { numeric: true }))
})

const visibleWords = computed(() => {
  let list = words.value
  if (units.value.length > 1 && activeUnit.value) list = list.filter(w => w.unit === activeUnit.value)
  if (filter.value === 'mastered') list = list.filter(w => w.status === 'mastered')
  else if (filter.value === 'unmastered') list = list.filter(w => w.status !== 'mastered')
  return list
})

const bookPct = computed(() => {
  const total = plan.value.total_words || 0
  return total ? Math.min(100, Math.round(((plan.value.completed_words || 0) / total) * 100)) : 0
})

// 分页：一屏 6 词 + 左右翻页
const isKetBook = computed(() => seriesKey.value === 'ket')
const pageSize = PAGE_SIZE
const page = ref(1)
const totalPages = computed(() => Math.max(1, Math.ceil(visibleWords.value.length / pageSize)))
const pagedWords = computed(() => {
  const start = (page.value - 1) * pageSize
  return visibleWords.value.slice(start, start + pageSize)
})
const pagerTip = computed(() => {
  if ((!isKetBook.value && !usesKetDailyGroups(seriesKey.value)) || filter.value !== 'all' || visibleWords.value.length === 0) return ''
  const totalGroups = Math.max(1, Math.ceil(visibleWords.value.length / KET_GROUP_SIZE))
  if (usesKetDailyGroups(seriesKey.value)) return `本主题第 ${Math.min(page.value, totalGroups)} / ${totalGroups} 天 · 每天6词（末天按剩余词数）`
  return `第 ${Math.min(page.value, totalGroups)} / ${totalGroups} 组（每组 6 词，与纸质词卡同日词一致）`
})

function prevPage() {
  if (page.value > 1) page.value -= 1
}
function nextPage() {
  if (page.value < totalPages.value) page.value += 1
}

const planDays = computed(() => {
  const total = plan.value.total_words || 0
  return total ? Math.ceil(total / planDaily.value) : 0
})

// PU 的册名本身就是 PU0~PU4，不再叠册图标；其余词书（场景/新词书）带上册图标
function chapterEmoji(c: SeriesChapter) {
  return meta.value.source_type === 'powerup_legacy' ? '' : `${c.emoji || '📙'} `
}

function typeLabel(t: string) {
  return t === 'phrase' ? '短语' : t === 'sentence' ? '句子' : ''
}

/** 兼容旧 phrase「英文｜中文」与新 phrases[] */
function phraseParts(w: SeriesWord): { en: string; zh: string }[] {
  if (w.phrases?.length) {
    return w.phrases
      .map((p) => ({ en: (p.en || '').trim(), zh: (p.zh || '').trim() }))
      .filter((p) => p.en || p.zh)
  }
  const raw = (w.phrase || '').trim()
  if (!raw) return []
  const i = raw.indexOf('｜')
  if (i >= 0) {
    return [{ en: raw.slice(0, i).trim(), zh: raw.slice(i + 1).trim() }]
  }
  // 无分隔符：当作英文短语（左栏）
  return [{ en: raw, zh: '' }]
}

function phraseEns(w: SeriesWord): string[] {
  return phraseParts(w).map((p) => p.en).filter(Boolean)
}

function phraseZhs(w: SeriesWord): string[] {
  const main = (w.meaning || '').replace(/\s+/g, '')
  return phraseParts(w)
    .map((p) => p.zh)
    .filter((zh) => zh && zh.replace(/\s+/g, '') !== main)
}

/** 右栏补充义项：按分号拆成片段，与主释义重复的片段不再重复展示。
 *  比较时去掉括号注释（如「祖父（母）」与「祖父母」视为同一义项），全重复则整条隐去 */
function extraSenses(w: SeriesWord): { pos: string; meaning: string }[] {
  const norm = (s: string) => (s || '').replace(/\s+/g, '')
  const strip = (s: string) => s.replace(/[（(][^）)]*[）)]/g, '')
  const split = (s: string) => norm(s).split(/[；;，,、/|]+/).filter(Boolean)
  const mainParts = split(w.meaning)
  const isDup = (p: string) => {
    const ps = strip(p)
    if (!ps) return true
    return mainParts.some((m) => {
      const ms = strip(m)
      return !!ms && (ps === ms || ps.includes(ms) || ms.includes(ps))
    })
  }
  const out: { pos: string; meaning: string }[] = []
  for (const s of w.senses || []) {
    const kept = split(s.meaning).filter((p) => !isDup(p))
    if (kept.length) out.push({ pos: s.pos, meaning: kept.join('；') })
  }
  return out
}

// 同一词条可能在不同册重名，优先用稳定主键，legacy 再按册与下标拼接
function wordKey(w: SeriesWord) {
  return w.entry_id || `${w.chapter_id}#${w.item_index ?? w.word_index ?? 0}#${w.word}`
}

function setMaskMode(m: MaskMode) {
  maskMode.value = m
  for (const k of Object.keys(revealed)) delete revealed[k]
}

function toggleReveal(w: SeriesWord) {
  revealed[wordKey(w)] = !revealed[wordKey(w)]
  persistBrowseState()
}

function isMasked(w: SeriesWord, mode: MaskMode) {
  return maskMode.value === mode && !revealed[wordKey(w)]
}

// ---------- 单词发音 ----------
const ttsAvailable = ref(true)
const playing = ref('')
let audio: HTMLAudioElement | null = null

function canPlay(text: string) {
  return ttsAvailable.value && !!text && /[A-Za-z]/.test(text)
}

async function playWord(w: SeriesWord) {
  await playText(w.word, wordKey(w) + ':word')
}

async function playText(en: string, k: string) {
  if (!en || !canPlay(en) || playing.value === k) return
  if (audio) { try { audio.pause() } catch { /* ignore */ } }
  playing.value = k
  try {
    const url = await fetchTTS(en, 'en_word', appSettings.settings.enVoice)
    const a = new Audio(url)
    audio = a
    a.onended = () => { URL.revokeObjectURL(url); if (playing.value === k) playing.value = '' }
    a.onerror = () => { URL.revokeObjectURL(url); if (playing.value === k) playing.value = '' }
    await a.play().catch(() => {
      URL.revokeObjectURL(url)
      if (playing.value === k) playing.value = ''
    })
  } catch (e) {
    console.warn('TTS failed:', e)
    if (playing.value === k) playing.value = ''
  }
}

onBeforeUnmount(() => {
  if (audio) { try { audio.pause() } catch { /* ignore */ } }
  window.removeEventListener('beforeunload', persistOnExit)
  persistBrowseState()
})

// ---------- 数据 ----------
/** 册默认定位：URL 指定册 > 上次浏览记住的册 > 最近在学的册 > 第一册 */
function resolveChapterId(list: SeriesChapter[]): string {
  const known = (id?: string | null) => !!id && list.some(c => c.id === id)
  if (known(chapterId.value)) return chapterId.value
  const remembered = browseCache[browseKey.value]?.chapter
    || (() => { try { return JSON.parse(localStorage.getItem(browseKey.value) || '')?.chapter } catch { return '' } })()
  if (known(remembered)) return remembered
  if (known(plan.value.last_chapter_id)) return plan.value.last_chapter_id as string
  return list[0]?.id || ''
}

function applyPlan(next: SeriesPlan) {
  plan.value = { ...plan.value, ...next }
  if (next.has_plan && next.daily_words) planDaily.value = next.daily_words
}

// 册清单快照：刷新页面时先拿上次的铺屏，词表与最新数据并行拉，不必串行等两轮
const cacheKey = computed(() => `vocab-series-cache:${seriesKey.value}`)

function readChaptersCache(): { series: SeriesMeta; chapters: SeriesChapter[]; plan?: SeriesPlan } | null {
  try {
    const raw = JSON.parse(localStorage.getItem(cacheKey.value) || '')
    if (!raw || !Array.isArray(raw.chapters) || raw.chapters.length === 0) return null
    return raw
  } catch { return null }
}

function writeChaptersCache() {
  try {
    localStorage.setItem(cacheKey.value, JSON.stringify({
      series: meta.value, chapters: chapters.value, plan: plan.value,
    }))
  } catch { /* 存储满/隐私模式忽略 */ }
}

async function loadChapters() {
  const data = await getSeriesChapters(seriesKey.value)
  meta.value = data.series
  chapters.value = data.chapters
  // 计划跟着册一起回来了（后端同一次往返里给的），省掉单独一次 /plan 请求
  if (data.plan) applyPlan(data.plan)
  chapterId.value = resolveChapterId(data.chapters)
  writeChaptersCache()
}

/** 拉当前册的词表；整页 loading 由调用方（打开页面 / 切册）自己开关，这里只管词表这块
 *  quiet=true 用于快照预热：册定位可能被随后的最新数据纠正，这次失败不必弹错 */
async function loadWords(opts: { quiet?: boolean } = {}) {
  const target = chapterId.value
  if (!target) return
  const seq = ++wordsSeq
  wordsLoading.value = true
  try {
    await fetchChapterChunk(target, 1)
    if (seq !== wordsSeq) return
    for (const k of Object.keys(revealed)) delete revealed[k]
    restoreBrowseState()
    hydrated = true
    if (!activeUnit.value || !units.value.includes(activeUnit.value)) {
      activeUnit.value = units.value[0] || ''
    }
    clampPage()
    wordsChapterId = target
  } catch (e: any) {
    if (seq !== wordsSeq) return
    if (!opts.quiet) {
      console.error('Failed to load words:', e)
      ElMessage.error(seriesError(e, '加载词表失败'))
    }
    words.value = []
    chapterTotal.value = 0
    loadedChunks.value = 0
    hydrated = true
  } finally {
    if (seq === wordsSeq) wordsLoading.value = false
  }
}

// 后端不传 page_size 时返回全量；传了则附 total，据此判断是否还有未加载的词条
async function fetchChapterChunk(chapter: string, chunk: number) {
  const data = await getSeriesWords(seriesKey.value, chapter, 'all',
    { page: chunk, pageSize: CHUNK_SIZE })
  words.value = chunk === 1 ? data.words : words.value.concat(data.words)
  chapterTotal.value = data.total ?? data.words.length
  loadedChunks.value = chunk
}

const hasMore = computed(() => words.value.length > 0 && words.value.length < chapterTotal.value)

async function loadMore() {
  if (loadingMore.value) return
  loadingMore.value = true
  try {
    await fetchChapterChunk(chapterId.value, loadedChunks.value + 1)
  } catch (e: any) {
    console.error('Failed to load more words:', e)
    ElMessage.error(seriesError(e, '加载失败，请重试'))
  } finally {
    loadingMore.value = false
  }
}

function selectUnit(u: string) {
  if (u === activeUnit.value) return
  activeUnit.value = u
  page.value = 1  // 切单元回到该单元第一页
}

async function selectChapter(c: SeriesChapter) {
  if (c.id === chapterId.value) return
  chapterId.value = c.id
  router.replace({ path: '/student/english/vocab-book', query: { series: seriesKey.value, chapter: c.id } })
  loading.value = true
  try {
    await loadWords()
  } finally {
    loading.value = false
  }
  nextTick(() => {
    const btn = chapterBar.value?.querySelector('.vs-chapter.active')
    btn?.scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' })
  })
}

async function toggleKnow(w: SeriesWord) {
  const toMastered = w.status !== 'mastered'
  try {
    const res = await seriesMarkMastered({
      series: seriesKey.value,
      chapterId: w.chapter_id,
      word: w.word,
      mastered: toMastered,
      entryId: w.entry_id,
      knowledgePointId: w.knowledge_point_id,
      itemIndex: w.item_index,
      wordIndex: w.word_index,
    })
    w.status = res.status
    const ch = chapters.value.find(c => c.id === w.chapter_id)
    if (ch) ch.mastered = words.value.filter(x => x.status === 'mastered').length
    writeChaptersCache()
    ElMessage.success(toMastered ? '已标记掌握' : '已取消掌握')
  } catch (e: any) {
    ElMessage.error(seriesError(e, '操作失败'))
  }
}

function studyQuery(extra: Record<string, string> = {}) {
  return {
    path: '/student/english/word-study',
    query: { series: seriesKey.value, chapter: chapterId.value, unit: activeUnit.value, ...extra },
  }
}

function openDetail(w: SeriesWord) {
  router.push(studyQuery({ word: w.word }))
}

function startLearn() {
  const first = visibleWords.value.find(w => w.status !== 'mastered') || visibleWords.value[0]
  if (!first) {
    ElMessage.info('当前没有可学习的词条')
    return
  }
  openDetail(first)
}

function goToday() {
  router.push({ path: '/student/english/word-study', query: { series: seriesKey.value, today: '1' } })
}

function goShelf() {
  router.push('/student/english/word-learn')
}

// ---------- 浏览位置记忆（册/分类/Unit/页码/遮罩档位，按词书隔离） ----------
const browseKey = computed(() => `vocab-series-browse:${seriesKey.value}`)

// SPA 内导航用模块级缓存：同页往返优先读内存，跨会话（刷新/重开）读 localStorage
const browseCache: Record<string, any> = {}

let hydrated = false

function persistBrowseState() {
  if (!hydrated) return
  const state = {
    category: category.value,
    chapter: chapterId.value,
    unit: activeUnit.value,
    page: page.value,
    mask: maskMode.value,
    revealed: { ...revealed },
  }
  browseCache[browseKey.value] = state
  try {
    localStorage.setItem(browseKey.value, JSON.stringify(state))
  } catch { /* 存储满/隐私模式忽略 */ }
}

// 仅在进入页面时恢复；切册仍是全新开始（页码回 1）
function restoreBrowseState() {
  let saved: any = browseCache[browseKey.value] || null
  if (!saved) {
    try {
      saved = JSON.parse(localStorage.getItem(browseKey.value) || '')
    } catch { return }
  }
  if (!saved || typeof saved !== 'object') return
  if (saved.mask && saved.mask !== maskMode.value && maskModes.some(m => m.value === saved.mask)) {
    maskMode.value = saved.mask
  }
  if (saved.revealed && typeof saved.revealed === 'object') {
    for (const [key, value] of Object.entries(saved.revealed)) {
      if (value === true) revealed[key] = true
    }
  }
  if (saved.category && (saved.category === 'all' || chapters.value.some(c => c.category === saved.category))) {
    category.value = saved.category
  }
  if (saved.unit && units.value.some(u => u === saved.unit)) activeUnit.value = saved.unit
  if (Number.isFinite(saved.page) && saved.page >= 1) page.value = saved.page
}

function clampPage() {
  if (page.value > totalPages.value) page.value = totalPages.value
}

watch([category, chapterId, activeUnit, page, maskMode], persistBrowseState)

async function savePlan() {
  saving.value = true
  try {
    // 设置接口本身就回了最新计划，不必再取一次
    applyPlan(await createSeriesPlan(seriesKey.value, planDaily.value))
    writeChaptersCache()
    planVisible.value = false
    ElMessage.success(`已设置每天 ${planDaily.value} 个词条`)
  } catch (e: any) {
    ElMessage.error(seriesError(e, '设置失败'))
  } finally {
    saving.value = false
  }
}

// 分类切换时，若当前册被过滤掉则跳到该分类第一册
watch(category, () => {
  const list = visibleChapters.value
  if (list.length && !list.some(c => c.id === chapterId.value)) selectChapter(list[0])
})

// 改筛选时回到第一页，避免停在越界页；切单元走 selectUnit 显式复位（watch 会在挂载恢复赋值时误触）
watch(filter, () => { if (hydrated) page.value = 1 })

// 遮罩档位/筛选变化后词条数可能变少，页码越界时钳到最后一页而不是跳回第 1 页
watch(totalPages, () => { nextTick(clampPage) })

const persistOnExit = () => persistBrowseState()

onMounted(async () => {
  getSpeechStatus().then(s => { ttsAvailable.value = s.tts }).catch(() => { ttsAvailable.value = false })
  window.addEventListener('beforeunload', persistOnExit)

  // 先用上次的册清单铺屏：书名/册标签/整本进度立刻可见，不用等网络
  const cached = readChaptersCache()
  if (cached) {
    meta.value = { ...meta.value, ...cached.series }
    chapters.value = cached.chapters
    if (cached.plan) applyPlan(cached.plan)
    chapterId.value = resolveChapterId(cached.chapters)
  }

  loading.value = !cached
  try {
    // 册清单和词表并行发：移动端一次往返就是几百毫秒，串行等三跳正是「打开很慢」的根源
    const prefetch = chapterId.value ? loadWords({ quiet: true }) : null
    await loadChapters()
    if (prefetch) await prefetch
    // 最新数据把默认册纠正成了别的册（如计划推进过），补一次
    if (wordsChapterId !== chapterId.value) await loadWords()
  } catch (e: any) {
    console.error('Failed to load series:', e)
    ElMessage.error(seriesError(e, '加载词书失败'))
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.vocab-series { max-width: 560px; margin: 0 auto; padding: 12px 16px 88px; min-height: 80vh; }

.vs-head { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
.vs-name { font-size: 17px; font-weight: 800; color: var(--text-primary); }
.vs-ver {
  font-size: 11px; color: var(--text-tertiary); background: var(--bg-secondary);
  border-radius: 10px; padding: 2px 8px;
}
.vs-src { margin: -4px 0 10px; font-size: 11.5px; color: var(--text-tertiary); }

/* 整本进度 */
.vs-book { background: var(--bg-primary); border-radius: 14px; padding: 12px 14px; margin-bottom: 10px; box-shadow: 0 2px 8px rgba(0,0,0,0.05); }
.vs-book-row { display: flex; align-items: center; gap: 8px; }
.vs-bar { flex: 1; height: 8px; background: var(--bg-secondary); border-radius: 4px; overflow: hidden; }
.vs-fill { height: 100%; background: linear-gradient(90deg, #67c23a, #85ce61); border-radius: 4px; transition: width 0.3s; }
.vs-book-text { font-size: 12px; color: var(--text-tertiary); white-space: nowrap; }
.vs-book-foot { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 8px; }
.vs-book-day { font-size: 12px; color: var(--text-secondary); }
.vs-book-day.idle { color: var(--text-tertiary); }
.vs-book-btns { display: flex; gap: 6px; }

/* 分类 / 册 / Unit 三层标签 */
.vs-cats { display: flex; gap: 6px; overflow-x: auto; padding-bottom: 8px; scrollbar-width: none; }
.vs-cats::-webkit-scrollbar { display: none; }
.vs-cat {
  flex-shrink: 0; padding: 4px 12px; border-radius: 14px; border: none;
  background: #eef0f2; font-size: 12.5px; color: var(--text-secondary); cursor: pointer;
}
.vs-cat.active { background: var(--text-primary); color: white; font-weight: 600; }

.vs-chapters { display: flex; gap: 8px; overflow-x: auto; padding: 4px 0 10px; scrollbar-width: none; }
.vs-chapters::-webkit-scrollbar { display: none; }
.vs-chapter {
  flex-shrink: 0; display: flex; flex-direction: column; align-items: center; gap: 2px;
  min-width: 72px; padding: 8px 12px; border-radius: 12px;
  border: 1.5px solid var(--border-light); background: white; cursor: pointer; transition: all 0.2s;
}
.vs-chapter.active { border-color: var(--color-primary); background: var(--color-primary); color: white; }
.vs-ch-name { font-size: 14px; font-weight: 600; white-space: nowrap; }
.vs-ch-prog { font-size: 11px; color: var(--text-tertiary); }
.vs-chapter.active .vs-ch-prog { color: rgba(255,255,255,0.85); }

.vs-units { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 10px; scrollbar-width: none; }
.vs-units::-webkit-scrollbar { display: none; }
.vs-unit {
  flex-shrink: 0; display: inline-flex; align-items: center; min-height: var(--touch-target); padding: 0 14px;
  border-radius: 16px;
  border: 1.5px solid #e5e7eb; background: white;
  font-size: 12.5px; color: var(--text-secondary); cursor: pointer; transition: all 0.2s;
}
.vs-unit.active { background: #1f2937; border-color: #1f2937; color: white; font-weight: 600; }

/* 控制条 */
.vs-controls {
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
  margin-bottom: 14px;
}
.mask-seg { display: inline-flex; background: #eef0f2; border-radius: 20px; padding: 3px; }
.filter-seg { margin-left: auto; }
.mask-btn {
  border: none; background: transparent; display: inline-flex; align-items: center; min-height: var(--touch-target);
  padding: 0 14px; border-radius: 21px;
  font-size: 13px; color: var(--text-secondary); cursor: pointer; transition: all 0.2s;
}
.mask-btn.active { background: var(--color-primary); color: white; font-weight: 600; }

/* 词表卡 */
.vs-list { display: flex; flex-direction: column; gap: 12px; }
.vs-more { display: flex; justify-content: center; margin-top: 12px; }
.vs-pager {
  display: flex; flex-direction: column; align-items: center; gap: 8px;
  margin-top: 14px; margin-bottom: 8px;
}
.vs-pager-tip {
  margin: 0; font-size: 12px; color: var(--text-tertiary); text-align: center;
}
.vs-pager-nav {
  display: flex; align-items: center; justify-content: center; gap: 16px;
}
.vs-page-btn {
  width: var(--touch-target); height: var(--touch-target); border-radius: 50%;
  border: 1.5px solid #d1d5db; background: white;
  font-size: 28px; line-height: 1; color: var(--text-primary); cursor: pointer;
  display: grid; place-items: center; transition: all 0.15s;
}
.vs-page-btn:disabled { opacity: 0.35; cursor: not-allowed; }
.vs-page-btn:not(:disabled):active { transform: scale(0.96); background: #f3f4f6; }
.vs-page-ind {
  min-width: 64px; text-align: center;
  font-size: 15px; font-weight: 700; color: var(--text-secondary); font-variant-numeric: tabular-nums;
}
.vb-card {
  display: flex; align-items: stretch; gap: 12px;
  background: var(--bg-primary); border-radius: 16px; padding: 16px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
  border: 1.5px solid transparent; transition: border-color 0.2s, transform 0.1s;
}
.vb-card.mastered { border-color: #d1efdc; }
.vb-left { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.vb-word { font-size: 24px; font-weight: 800; color: #e08a00; letter-spacing: 0.5px; word-break: break-word; }
.vb-phonetic { font-size: 13px; color: var(--text-tertiary); margin-top: 4px; }
.vb-phrases {
  margin-top: auto; padding-top: 6px;
  display: flex; flex-direction: column; gap: 4px;
}
.vb-phrase { font-size: 12.5px; color: #a06b00; line-height: 1.4; word-break: break-word; }
.vb-type { margin-top: auto; padding-top: 6px; font-size: 11px; color: var(--text-tertiary); }
.vb-right { flex: 1; min-width: 0; display: flex; flex-direction: column; background: #f6f7f9; border-radius: 12px; padding: 10px 12px; position: relative; }
.vb-meaning {
  font-size: 16px; font-weight: 600; color: var(--text-primary); line-height: 1.55; word-break: break-word;
}
.vb-sense {
  display: flex; align-items: flex-start; gap: 6px;
  margin-top: 6px; font-size: 13px; color: var(--text-secondary); line-height: 1.45; word-break: break-word;
}
.vb-pos {
  flex-shrink: 0; margin-top: 1px; padding: 0 5px; border-radius: 4px;
  background: #e8edf2; color: #5b6b7a; font-size: 11px; font-weight: 600; line-height: 1.6;
}
.vb-sense-text { flex: 1; min-width: 0; }
.vb-phrase-zh {
  margin-top: 6px; font-size: 12.5px; color: #3d5a4c; line-height: 1.45; word-break: break-word;
}
.vb-ph-tag {
  display: inline-block; margin-right: 6px; padding: 0 5px; border-radius: 4px;
  background: #e4f0ea; color: #3d7a5c; font-size: 11px; font-weight: 600; line-height: 1.6;
}
.vb-play {
  position: relative;
  flex-shrink: 0; width: 32px; height: 32px; border-radius: 50%;
  border: 1px solid #e5e7eb; background: white; font-size: 15px; line-height: 1;
  cursor: pointer; transition: all 0.2s;
}
/* 图标保持 32px 不抢版面，但点击区域扩到 44px（审计 F12） */
.vb-play::after,
.vb-know::after {
  /* 不可见的 44×44 命中区；用显式尺寸而不是 inset，避免 border-radius 把四角裁出命中区 */
  content: '';
  position: absolute;
  left: 50%;
  top: 50%;
  width: var(--touch-target);
  height: var(--touch-target);
  transform: translate(-50%, -50%);
}
.vb-play.playing { background: var(--color-primary); border-color: var(--color-primary); animation: pulse 0.9s infinite; }
@keyframes pulse { 50% { transform: scale(1.12); opacity: 0.8; } }
.vb-know {
  align-self: flex-end; margin-top: auto; position: relative;
  width: 32px; height: 32px; border-radius: 50%;
  display: grid; place-items: center;
  border: 1.5px solid #d1d5db; background: white; color: #cbd5e1;
  font-size: 17px; cursor: pointer; transition: all 0.2s;
}

.vb-know.on { background: var(--color-primary); border-color: var(--color-primary); color: white; }

/* 保留内容高度，遮罩与整块内容区域重合，操作按钮独立。 */
.vb-content { position: relative; flex: 1; min-height: 72px; border-radius: 10px; }
.vb-content.covered > div { visibility: hidden; }
.vb-mask-toggle { position: absolute; inset: 0; z-index: 1; width: 100%; height: 100%; min-height: 44px; border: 0; border-radius: 10px; background: transparent; cursor: pointer; }
.covered > .vb-mask-toggle { color: #397452; font-size: 12px; background: repeating-linear-gradient(45deg, #d7f0e0, #d7f0e0 8px, #cbead7 8px, #cbead7 16px); }
.vb-mask-toggle:focus-visible { outline: 2px solid var(--color-primary); outline-offset: 2px; }
.vb-word-play { align-self: flex-start; margin-top: 10px; }
.vb-actions { display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 12px; margin-top: 10px; }
.vb-actions .vb-know { margin-top: 0; align-self: center; }
.vb-detail { min-height: 44px; padding: 0 6px; border: 0; background: transparent; color: var(--color-primary); font-size: 13px; cursor: pointer; }

.vs-footer {
  position: fixed; bottom: 0; left: 0; right: 0;
  display: flex; justify-content: center; padding: 12px 16px;
  background: white; box-shadow: 0 -2px 8px rgba(0, 0, 0, 0.06);
}
/* 底栏内分页仅横屏显示 */
.vs-footer-pager { display: none; }
.vs-start { width: min(520px, 90%); height: 52px; font-size: 17px; font-weight: 600; }

/* 桌面（带侧边栏）：底栏不再用全视口 fixed，改为内容列内 sticky 浮动，避免压住侧边栏与按钮错位 */
@media (min-width: 769px) {
  .vocab-series { padding-bottom: 16px; }
  .vs-footer {
    position: sticky;
    left: auto; right: auto;
    margin: 12px -16px -16px;
  }
}

.dlg-tip { margin: 0 0 12px; font-size: 13px; color: var(--text-secondary); line-height: 1.6; }
.daily-opts { display: flex; gap: 8px; justify-content: center; margin-bottom: 10px; }
.daily-opt {
  min-width: 46px; padding: 8px 0; border-radius: 12px;
  border: 1.5px solid var(--border-light); background: white;
  font-size: 15px; font-weight: 700; color: var(--text-secondary); cursor: pointer;
}
.daily-opt.on { border-color: var(--color-primary); background: var(--color-primary); color: white; }
.dlg-est { text-align: center; font-size: 12px; color: var(--text-tertiary); margin: 0; }

@media (max-width: 480px) {
  .vb-word { font-size: 20px; }
  .filter-seg { margin-left: 0; }
}

/* ---------- 横屏：词表铺单列列表，一行一词、一屏 6 词不用竖滑 ---------- */
@media (orientation: landscape) {
  /* 一整页铺满：页内纵向 flex，词表吃掉剩余高度，6 行均分后底部不留空白 */
  .vocab-series {
    display: flex; flex-direction: column;
    max-width: 1280px; height: 100%; min-height: 0;
    padding: 8px 20px 10px;
  }

  /* 顶部信息压成一条，给词表留高度 */
  .vs-head { margin-bottom: 6px; }
  .vs-name { font-size: 16px; }
  .vs-src { display: none; }

  /* 整本进度改成单行：进度条 + 排期 + 按钮并排 */
  .vs-book { display: flex; align-items: center; gap: 12px; padding: 6px 12px; margin-bottom: 8px; border-radius: 12px; }
  .vs-book-row { flex: 1; min-width: 0; }
  .vs-book-foot { flex: 0 0 auto; margin-top: 0; gap: 8px; }

  .vs-cats { padding-bottom: 6px; }
  .vs-cat { padding: 2px 10px; font-size: 12px; }
  .vs-chapters { gap: 6px; padding: 2px 0 6px; }
  .vs-chapter { min-width: 62px; padding: 4px 10px; }
  .vs-ch-name { font-size: 13px; }
  .vs-ch-prog { font-size: 10.5px; }
  .vs-units { gap: 6px; padding-bottom: 6px; }
  .vs-unit { min-height: 34px; padding: 0 12px; }
  .vs-controls { margin-bottom: 8px; gap: 8px; }
  .mask-btn { min-height: 34px; padding: 0 12px; font-size: 12.5px; }

  /* 一行一条：词头 | 释义 + 义项 + 短语 | 操作；词表 flex:1 吃满剩余高度，卡片均分 */
  .vs-list { display: flex; flex-direction: column; flex: 1 1 auto; min-height: 0; gap: 5px; }
  .vs-list :deep(.el-empty) { width: 100%; }
  .vb-card { flex: 1 1 0; padding: 6px 12px; gap: 10px; border-radius: 12px; align-items: center; }

  /* 中英两栏等宽（各占一半，操作区另计）：两侧信息量观感一致，不会一栏长一栏短 */
  .vb-left { flex: 1 1 0; min-width: 0; flex-direction: row; align-items: center; gap: 8px; }
  /* 左栏宽度按内容自适应；容器给到 44px 触摸区高度，文字在内部垂直居中（grid 居中不改宽度） */
  .vb-left .vb-content { flex: 1 1 auto; min-width: 0; max-width: 100%; min-height: var(--touch-target); display: grid; align-content: center; }
  /* 遮罩按钮基础规则是 min-height:44px，比一行内容高，会把 overflow:hidden 容器变成可滚动，
     点击后浏览器把内容滚出可视区——表现就是「点击显示后文字不全」。这里让按钮撑满容器、不再产生滚动 */
  .vb-mask-toggle { min-height: 0; height: 100%; }
  /* 遮罩内层才是词/音标的真正父级，网格要打在它上面；三列：单词 · 音标 · 英文短语，同排不换行 */
  .vb-left .vb-content > div {
    display: grid; grid-template-columns: minmax(0, auto) minmax(0, auto) minmax(0, 1fr);
    align-items: baseline; column-gap: 8px; overflow: hidden;
  }
  /* line-height 留出行盒余量，g/y/p 等下伸字母才不会被 overflow 裁掉 */
  .vb-word { grid-column: 1; font-size: 22px; line-height: 1.4; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .vb-phonetic {
    grid-column: 2; margin-top: 0; font-size: 12.5px; line-height: 1.4;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  /* 英文短语跟在音标后面同排，只展示第一条，宽度不够时先省略短语、不挤单词和音标 */
  .vb-phrases { display: flex; grid-column: 3; margin-top: 0; padding-top: 0; flex-direction: row; align-items: baseline; gap: 8px; min-width: 0; overflow: hidden; }
  .vb-phrase {
    min-width: 0; font-size: 12.5px; line-height: 1.4; color: #a06b00;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .vb-phrase ~ .vb-phrase, .vb-type { display: none; }
  .vb-play { width: 28px; height: 28px; font-size: 13px; }
  .vb-word-play { margin-top: 0; }

  .vb-right { flex: 1 1 0; flex-direction: row; align-items: center; gap: 8px; padding: 0; background: transparent; min-width: 0; }
  .vb-right .vb-content { min-height: var(--touch-target); display: grid; align-content: center; overflow: hidden; }
  /* 右栏也严格一行：主释义 · 义项，同基线不换行 */
  .vb-right .vb-content > div {
    display: flex; align-items: baseline; min-width: 0;
    white-space: nowrap; overflow: hidden;
  }
  /* 释义优先完整，空间不足时义项先让位省略（shrink 大于释义） */
  .vb-meaning {
    flex: 0 1 auto; min-width: 0; font-size: 15px; line-height: 1.45;
    display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  /* 义项同行，同类只留第一条，用·分隔 */
  .vb-sense {
    flex: 0 8 auto; min-width: 0; display: inline-flex; align-items: baseline; gap: 4px;
    margin: 0; font-size: 13px; line-height: 1.45; overflow: hidden;
  }
  .vb-sense::before { content: '·'; flex-shrink: 0; margin: 0 6px; color: var(--text-tertiary); }
  .vb-sense-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  /* 短语（中英）和词性一并收进「详解」，横屏不展示，把宽度留给单词、音标与义项 */
  .vb-phrase-zh, .vb-ph-tag { display: none; }
  .vb-sense ~ .vb-sense { display: none; }

  .vb-actions { flex: 0 0 auto; flex-direction: row; align-items: center; gap: 4px; margin-top: 0; }
  .vb-detail { min-height: 32px; font-size: 12.5px; padding: 0 4px; }
  .vb-know { width: 28px; height: 28px; font-size: 16px; }

  .vs-more { margin-top: 8px; }
  /* 分页并进底栏，列表下不再单独占一行 */
  .vs-pager { display: none; }
  /* 底栏回到页内流式：清掉桌面档的 sticky 负外边距，否则会溢出页底 */
  .vs-footer { position: static; flex-shrink: 0; display: flex; align-items: center; justify-content: center; gap: 16px; padding: 6px 20px 0; margin: 0; }
  .vs-footer-pager { display: flex; align-items: center; gap: 6px; }
  .vs-start { height: 44px; font-size: 15px; width: min(420px, 70%); }
}

/* 矮屏横屏（如 1024×600 学习机）：再收掉非关键条，把 6 词挤进一屏 */
@media (orientation: landscape) and (max-height: 620px) {
  .vs-book, .vs-cats { display: none; }
  .vs-head { margin-bottom: 0; }
  .vs-chapters { gap: 4px; padding: 0 0 2px; }
  .vs-chapter { padding: 2px 8px; }
  .vs-units { padding-bottom: 4px; }
  .vs-controls { margin-bottom: 2px; }
  .vs-list { gap: 3px; }
  .vb-card { padding: 2px 10px; }
  .vb-word { font-size: 18px; }
  .vb-meaning { font-size: 13.5px; }
  .vb-sense { font-size: 12px; }
  .vs-footer { padding: 0 20px; }
}

/* 大屏横屏（高度 ≥ 900）：行被拉高，字号与图标同步放大，避免一行内容显得空 */
@media (orientation: landscape) and (min-height: 900px) {
  .vb-word { font-size: 26px; }
  .vb-phonetic { font-size: 14px; }
  .vb-meaning { font-size: 17px; }
  .vb-sense, .vb-phrase-zh { font-size: 14px; }
  .vb-play { width: 34px; height: 34px; font-size: 15px; }
  .vb-detail { min-height: 36px; font-size: 13.5px; }
  .vb-know { width: 34px; height: 34px; font-size: 17px; }
}
</style>

<style scoped>
.vb-detail { min-width: 64px; min-height: 48px; padding: 8px 12px; font-size: 16px; font-weight: 600; border-radius: 10px; background: var(--bg-primary); }
</style>

<style scoped>
.mistake-add { white-space:nowrap; }
.mistake-add:disabled { color:#50775c; cursor:default; opacity:.75; }
</style>
