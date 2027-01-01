<template>
  <div class="poster-library" data-subject="literacy">
    <header class="library-header">
      <button class="back-button" type="button" aria-label="返回拼音课堂" @click="router.push('/student/pinyin')">
        <el-icon><ArrowLeft /></el-icon>
      </button>
      <div class="header-copy">
        <span>识字乐园 · 拼音小课堂</span>
        <h1>拼音考试规则图鉴</h1>
        <p>20 张高密度知识海报，把常考规则、易错点和解题方法一次理清。</p>
      </div>
      <a class="pdf-button" :href="pdfUrl" download>
        <el-icon><Download /></el-icon>
        <span>下载整套 PDF</span>
      </a>
    </header>

    <section class="progress-panel" aria-label="海报学习进度">
      <div class="progress-orb"><strong>{{ learnedIds.length }}</strong><span>/ 20</span></div>
      <div class="progress-details">
        <div><strong>{{ progressTitle }}</strong><span>{{ progressHint }}</span></div>
        <div class="progress-track"><i :style="{ width: `${progressPercent}%` }"></i></div>
      </div>
      <button v-if="learnedIds.length" type="button" @click="clearProgress">重新学习</button>
    </section>

    <section class="library-tools">
      <div class="category-tabs" role="tablist" aria-label="海报分类">
        <button
          v-for="category in categories"
          :key="category.id"
          type="button"
          :class="{ active: activeCategory === category.id }"
          @click="activeCategory = category.id"
        >
          {{ category.label }}<small>{{ category.count }}</small>
        </button>
      </div>
      <label class="search-box">
        <el-icon><Search /></el-icon>
        <input v-model.trim="query" type="search" placeholder="搜规则，如：标调、ü、鼻音" />
      </label>
    </section>

    <main class="poster-grid" aria-live="polite">
      <button
        v-for="(card, index) in pagedCards"
        :key="card.id"
        class="poster-card"
        type="button"
        :style="{ animationDelay: `${Math.min(index, 8) * 45}ms` }"
        @click="openCard(card)"
      >
        <span class="poster-image-wrap">
          <img :src="card.thumbnail" :alt="card.title" loading="lazy" />
          <span class="poster-number">{{ String(card.order).padStart(2, '0') }}</span>
          <span v-if="isLearned(card.id)" class="learned-seal"><el-icon><Check /></el-icon> 已掌握</span>
        </span>
        <span class="poster-meta">{{ card.categoryLabel }} · 第 {{ card.order }} 张</span>
        <strong>{{ card.title }}</strong>
        <span class="open-hint">点击查看完整规则 <el-icon><ArrowRight /></el-icon></span>
      </button>
      <div v-if="!loading && !filteredCards.length" class="empty-state">
        <span>没有找到相关海报</span>
        <button type="button" @click="resetFilters">清除筛选</button>
      </div>
    </main>
    <button
      v-if="filteredCards.length > pageSize"
      type="button"
      class="poster-more"
      :aria-expanded="showAll"
      @click="showAll = !showAll"
    >{{ showAll ? '只看前 ' + pageSize + ' 张' : `显示全部 ${filteredCards.length} 张` }}</button>

    <section class="practice-bridge">
      <div><span>看完规则，马上检验</span><h2>回到课堂做一组拼音练习</h2></div>
      <button type="button" @click="router.push('/student/pinyin')">去练习 <el-icon><ArrowRight /></el-icon></button>
    </section>

    <Teleport to="body">
      <div v-if="activeCard" class="viewer-backdrop" role="dialog" aria-modal="true" :aria-label="activeCard.title" @click.self="closeViewer">
        <div class="viewer-shell">
          <header class="viewer-header">
            <div><span>{{ activeCard.categoryLabel }} · {{ activeIndex + 1 }}/{{ cards.length }}</span><strong>{{ activeCard.title }}</strong></div>
            <button type="button" aria-label="关闭海报" @click="closeViewer"><el-icon><Close /></el-icon></button>
          </header>
          <div class="viewer-stage">
            <button type="button" class="viewer-nav previous" aria-label="上一张" :disabled="activeIndex === 0" @click="showRelative(-1)">
              <el-icon><ArrowLeft /></el-icon>
            </button>
            <img :src="activeCard.image" :alt="activeCard.title" />
            <button type="button" class="viewer-nav next" aria-label="下一张" :disabled="activeIndex === cards.length - 1" @click="showRelative(1)">
              <el-icon><ArrowRight /></el-icon>
            </button>
          </div>
          <footer class="viewer-footer">
            <span>看懂后标记，方便下次从未掌握的规则继续。</span>
            <button type="button" :class="{ learned: isLearned(activeCard.id) }" @click="toggleLearned(activeCard.id)">
              <el-icon><Check /></el-icon>{{ isLearned(activeCard.id) ? '已掌握这张' : '标记为已掌握' }}
            </button>
          </footer>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ArrowLeft, ArrowRight, Check, Close, Download, Search } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { ElMessageBox } from 'element-plus'

interface PosterCard {
  id: string
  order: number
  title: string
  category: string
  categoryLabel: string
  image: string
  thumbnail: string
}

const router = useRouter()

// 整套海报 PDF（65MB）不随 dist/APK 打包，放在服务器 backend/uploads 由 nginx 直出；
// 网页版与 App 版统一拼 VITE_API_BASE_URL（生产构建时即公网 IP，与 request.ts 同源）
const pdfUrl = computed(() => {
  const path = '/uploads/pinyin-posters/拼音考试规则知识海报-20张.pdf'
  const base = import.meta.env.VITE_API_BASE_URL || ''
  return `${base}${encodeURI(path)}`
})
const cards = ref<PosterCard[]>([])
const loading = ref(true)
const activeCategory = ref('all')
const query = ref('')
const activeCard = ref<PosterCard | null>(null)
const learnedIds = ref<string[]>([])
const progressKey = 'pinyin-poster-progress-v1'
const categoryOrder = ['overview', 'foundation', 'spelling', 'tone', 'special', 'confusion', 'exam']

const categories = computed(() => [
  { id: 'all', label: '全部', count: cards.value.length },
  ...categoryOrder.map((id) => {
    const matches = cards.value.filter((card) => card.category === id)
    return { id, label: matches[0]?.categoryLabel || id, count: matches.length }
  }),
])
const filteredCards = computed(() => cards.value.filter((card) => {
  const categoryMatches = activeCategory.value === 'all' || card.category === activeCategory.value
  const keyword = query.value.toLocaleLowerCase()
  return categoryMatches && (!keyword || `${card.title}${card.categoryLabel}${card.id}`.toLocaleLowerCase().includes(keyword))
}))
watch([activeCategory, query], () => { showAll.value = false })
/* 审计 F13：先渲染前 8 张，其余用「显示全部」展开，避免一屏就是 3,700px */
const pageSize = 8
const showAll = ref(false)
const pagedCards = computed(() => (showAll.value ? filteredCards.value : filteredCards.value.slice(0, pageSize)))
const activeIndex = computed(() => activeCard.value ? cards.value.findIndex((card) => card.id === activeCard.value?.id) : -1)
const progressPercent = computed(() => cards.value.length ? Math.round(learnedIds.value.length / cards.value.length * 100) : 0)
const progressTitle = computed(() => learnedIds.value.length === cards.value.length && cards.value.length ? '整套规则已掌握' : '你的规则掌握进度')
const progressHint = computed(() => learnedIds.value.length ? `还剩 ${Math.max(cards.value.length - learnedIds.value.length, 0)} 张，按自己的节奏继续` : '先从知识地图开始，建立完整框架')

function isLearned(id: string) {
  return learnedIds.value.includes(id)
}

function saveProgress() {
  localStorage.setItem(progressKey, JSON.stringify(learnedIds.value))
}

function toggleLearned(id: string) {
  learnedIds.value = isLearned(id) ? learnedIds.value.filter((item) => item !== id) : [...learnedIds.value, id]
  saveProgress()
}

function openCard(card: PosterCard) {
  activeCard.value = card
  document.body.style.overflow = 'hidden'
}

function closeViewer() {
  activeCard.value = null
  document.body.style.overflow = ''
}

function showRelative(offset: number) {
  const next = cards.value[activeIndex.value + offset]
  if (next) activeCard.value = next
}

function handleKeydown(event: KeyboardEvent) {
  if (!activeCard.value) return
  if (event.key === 'Escape') closeViewer()
  if (event.key === 'ArrowLeft') showRelative(-1)
  if (event.key === 'ArrowRight') showRelative(1)
}

function resetFilters() {
  activeCategory.value = 'all'
  query.value = ''
}

async function clearProgress() {
  try {
    await ElMessageBox.confirm('清空 20 张海报的掌握记录，重新开始学习吗？', '重新学习', { confirmButtonText: '清空记录', cancelButtonText: '取消' })
    learnedIds.value = []
    saveProgress()
  } catch {
    // 用户取消时保持现有进度。
  }
}

onMounted(async () => {
  try {
    const saved = JSON.parse(localStorage.getItem(progressKey) || '[]')
    learnedIds.value = Array.isArray(saved) ? saved : []
  } catch {
    learnedIds.value = []
  }
  try {
    const response = await fetch('/pinyin-posters/catalog.json')
    if (!response.ok) throw new Error('catalog unavailable')
    const catalog = await response.json()
    cards.value = catalog.cards || []
    learnedIds.value = learnedIds.value.filter((id) => cards.value.some((card) => card.id === id))
  } catch {
    cards.value = []
  } finally {
    loading.value = false
  }
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
  document.body.style.overflow = ''
})
</script>

<style scoped>
.poster-library { --ink: #352c29; --red: #b54032; --jade: #356f65; --paper: #fffdfa; min-height: 100%; padding: 4px 0 56px; color: var(--ink); }
button, input { font: inherit; }
.library-header { position: relative; display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 20px; min-height: 210px; padding: 34px 40px; overflow: hidden; border: 1px solid rgba(83, 57, 45, .1); border-radius: 28px; background: radial-gradient(circle at 86% 8%, rgba(204, 164, 88, .24), transparent 28%), linear-gradient(135deg, #fffaf0, #f5e4cd); box-shadow: 0 18px 45px rgba(83, 56, 36, .08); }
.library-header::after { content: '规\A则'; white-space: pre; position: absolute; right: 190px; top: -24px; color: rgba(145, 78, 54, .055); font: 900 112px/1 'STKaiti', 'KaiTi', serif; transform: rotate(-8deg); pointer-events: none; }
.back-button, .viewer-header button { display: grid; place-items: center; width: var(--touch-target); height: var(--touch-target); border: 1px solid rgba(79, 55, 43, .15); border-radius: 50%; background: rgba(255,255,255,.72); color: var(--ink); cursor: pointer; }
.header-copy { position: relative; z-index: 1; }
.header-copy > span, .poster-meta, .practice-bridge span { color: var(--red); font-size: 11px; font-weight: 800; letter-spacing: .12em; }
.header-copy h1 { margin: 8px 0 7px; font: 900 clamp(31px, 4vw, 46px)/1.1 'STKaiti', 'KaiTi', serif; }
.header-copy p { max-width: 620px; margin: 0; color: #786760; font-size: 14px; }
.pdf-button { position: relative; z-index: 1; display: inline-flex; align-items: center; gap: 8px; padding: 12px 17px; border-radius: 13px; background: var(--red); color: #fff; text-decoration: none; font-size: 13px; font-weight: 800; box-shadow: 0 8px 18px rgba(181, 64, 50, .2); }
.progress-panel { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 15px; margin: -18px 30px 26px; padding: 15px 20px; position: relative; z-index: 2; border: 1px solid rgba(70, 49, 39, .1); border-radius: 18px; background: rgba(255, 253, 250, .94); box-shadow: 0 12px 30px rgba(73, 48, 36, .08); backdrop-filter: blur(12px); }
.progress-orb { display: flex; align-items: baseline; justify-content: center; width: 58px; height: 58px; border-radius: 50%; background: #e7f1ec; color: var(--jade); }
.progress-orb strong { align-self: center; font: 800 22px Georgia, serif; }.progress-orb span { align-self: center; font-size: 10px; }
.progress-details > div:first-child { display: flex; justify-content: space-between; gap: 12px; }.progress-details strong { font-size: 13px; }.progress-details span { color: #8a7a72; font-size: 11px; }
.progress-track { height: 6px; margin-top: 8px; overflow: hidden; border-radius: 99px; background: #ede7e2; }.progress-track i { display: block; height: 100%; border-radius: inherit; background: linear-gradient(90deg, var(--jade), #6da28a); transition: width .3s ease; }
.progress-panel > button { border: 0; background: transparent; color: #87756c; cursor: pointer; font-size: 11px; text-decoration: underline; }
.library-tools { display: flex; align-items: center; justify-content: space-between; gap: 18px; margin-bottom: 24px; }
.category-tabs { display: flex; flex-wrap: wrap; gap: 7px; }.category-tabs button { display: inline-flex; min-height: var(--touch-target); align-items: center; gap: 6px; padding: 0 11px; border: 1px solid #e2d7d0; border-radius: 99px; background: #fffdfa; color: #71615a; cursor: pointer; font-size: 12px; }.category-tabs button.active { border-color: var(--red); background: var(--red); color: white; }.category-tabs small { opacity: .65; }
.search-box { display: flex; align-items: center; gap: 8px; min-width: 260px; padding: 9px 13px; border: 1px solid #e2d7d0; border-radius: 12px; background: white; color: #9b8a81; }.search-box input { width: 100%; border: 0; outline: 0; color: var(--ink); background: transparent; font-size: 12px; }
.poster-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 20px; }
/* 审计 F13：海报库默认只出前 8 张，展开按钮本身也要是达标触摸目标 */
.poster-more { display: block; width: min(420px, 100%); min-height: var(--touch-target); margin: 22px auto 0; border: 1px dashed rgba(80, 55, 44, .22); border-radius: 14px; background: rgba(255, 255, 255, .6); color: #71615a; font-family: inherit; font-size: 13px; font-weight: 700; cursor: pointer; }
.poster-card { display: flex; min-width: 0; flex-direction: column; padding: 0 0 16px; overflow: hidden; border: 1px solid rgba(80, 55, 44, .12); border-radius: 18px; background: var(--paper); color: var(--ink); cursor: pointer; text-align: left; box-shadow: 0 7px 22px rgba(75, 49, 37, .06); opacity: 0; animation: card-enter .45s ease forwards; transition: transform .18s ease, box-shadow .18s ease; }
.poster-card:hover { transform: translateY(-5px) rotate(-.2deg); box-shadow: 0 16px 34px rgba(75, 49, 37, .13); }.poster-image-wrap { position: relative; display: block; aspect-ratio: 3 / 4; overflow: hidden; background: #eee5dc; }.poster-image-wrap img { width: 100%; height: 100%; object-fit: cover; transition: transform .3s ease; }.poster-card:hover img { transform: scale(1.025); }
.poster-number { position: absolute; top: 10px; left: 10px; display: grid; width: 31px; height: 31px; place-items: center; border-radius: 50%; background: rgba(52, 43, 39, .83); color: white; font: 700 10px Georgia, serif; backdrop-filter: blur(5px); }
.learned-seal { position: absolute; right: 9px; top: 10px; display: inline-flex; align-items: center; gap: 3px; padding: 5px 8px; border-radius: 99px; background: rgba(51, 108, 82, .9); color: white; font-size: 9px; font-weight: 800; }
.poster-meta { margin: 13px 14px 5px; font-size: 9px; }.poster-card > strong { min-height: 42px; margin: 0 14px; font: 800 16px/1.4 'STKaiti', 'KaiTi', serif; }.open-hint { display: flex; align-items: center; gap: 3px; margin: 8px 14px 0; color: #917e73; font-size: 10px; }
.empty-state { grid-column: 1 / -1; padding: 80px 20px; border: 1px dashed #d9ccc3; border-radius: 20px; color: #8a7970; text-align: center; }.empty-state span { display: block; margin-bottom: 12px; }.empty-state button { border: 0; background: transparent; color: var(--red); cursor: pointer; font-weight: 800; }
.practice-bridge { display: flex; align-items: center; justify-content: space-between; gap: 20px; margin-top: 34px; padding: 24px 28px; border-radius: 22px; background: linear-gradient(135deg, #e4f0ea, #d5e7dd); }.practice-bridge h2 { margin: 5px 0 0; font: 800 23px 'STKaiti', 'KaiTi', serif; }.practice-bridge button { display: inline-flex; align-items: center; gap: 6px; padding: 11px 16px; border: 0; border-radius: 12px; background: var(--jade); color: white; cursor: pointer; font-weight: 800; }
@keyframes card-enter { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: translateY(0); } }
.viewer-backdrop { --ink: #352c29; --red: #b54032; --jade: #356f65; position: fixed; inset: 0; z-index: 2200; display: grid; place-items: center; padding: 18px; background: rgba(29, 23, 21, .82); backdrop-filter: blur(10px); }
.viewer-shell { display: grid; grid-template-rows: auto minmax(0, 1fr) auto; width: min(980px, 100%); height: min(94vh, 980px); overflow: hidden; border-radius: 22px; background: #f8f1e9; box-shadow: 0 30px 90px rgba(0,0,0,.35); }
.viewer-header, .viewer-footer { display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 13px 18px; background: #fffdfa; }.viewer-header div { display: flex; flex-direction: column; min-width: 0; }.viewer-header span { color: var(--red); font-size: 9px; font-weight: 800; letter-spacing: .1em; }.viewer-header strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font: 800 17px 'STKaiti', 'KaiTi', serif; }.viewer-header button { width: 34px; height: 34px; flex: 0 0 auto; }
.viewer-stage { display: grid; grid-template-columns: 48px minmax(0, 1fr) 48px; align-items: center; gap: 14px; min-height: 0; padding: 14px; overflow: hidden; }.viewer-stage img { width: 100%; height: 100%; min-height: 0; object-fit: contain; filter: drop-shadow(0 10px 16px rgba(60, 39, 29, .16)); }.viewer-nav { display: grid; width: 42px; height: 42px; place-items: center; border: 0; border-radius: 50%; background: white; color: var(--ink); cursor: pointer; box-shadow: 0 5px 16px rgba(63, 43, 34, .12); }.viewer-nav:disabled { opacity: .25; cursor: default; }
.viewer-footer span { color: #87766e; font-size: 11px; }.viewer-footer button { display: inline-flex; align-items: center; gap: 6px; padding: 10px 15px; border: 1px solid var(--jade); border-radius: 11px; background: var(--jade); color: white; cursor: pointer; font-size: 12px; font-weight: 800; }.viewer-footer button.learned { background: #e6f1eb; color: var(--jade); }
@media (max-width: 980px) { .poster-grid { grid-template-columns: repeat(3, 1fr); }.library-header { padding: 30px; }.library-tools { align-items: stretch; flex-direction: column; }.search-box { min-width: 0; }.library-header::after { display: none; } }
@media (max-width: 680px) { .poster-library { padding-bottom: 28px; }.library-header { grid-template-columns: auto 1fr; min-height: 230px; padding: 24px 18px; align-items: start; }.back-button { margin-top: 4px; }.header-copy h1 { font-size: 30px; }.header-copy p { font-size: 12px; }.pdf-button { grid-column: 2; justify-self: start; }.progress-panel { grid-template-columns: auto 1fr; margin-inline: 12px; }.progress-panel > button { display: none; }.progress-details > div:first-child { flex-direction: column; gap: 2px; }.poster-grid { grid-template-columns: repeat(2, 1fr); gap: 12px; }.poster-card > strong { min-height: 38px; font-size: 14px; }.library-tools { margin-bottom: 16px; }.category-tabs { flex-wrap: nowrap; margin-inline: -2px; padding-bottom: 4px; overflow-x: auto; }.category-tabs button { flex: 0 0 auto; }.practice-bridge { align-items: flex-start; flex-direction: column; padding: 20px; }.practice-bridge button { width: 100%; justify-content: center; }.viewer-backdrop { padding: 0; }.viewer-shell { width: 100%; height: 100%; border-radius: 0; }.viewer-stage { grid-template-columns: 34px minmax(0, 1fr) 34px; gap: 4px; padding: 8px 3px; }.viewer-nav { width: 32px; height: 40px; border-radius: 10px; }.viewer-footer span { display: none; }.viewer-footer button { width: 100%; justify-content: center; } }
@media (max-width: 390px) { .poster-grid { grid-template-columns: 1fr; }.poster-card { display: grid; grid-template-columns: 104px 1fr; grid-template-rows: auto auto 1fr; padding: 0; }.poster-image-wrap { grid-row: 1 / 4; aspect-ratio: 3 / 4; }.poster-meta { align-self: end; margin-top: 14px; }.poster-card > strong { min-height: 0; }.open-hint { align-self: start; margin-bottom: 12px; } }
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; transition: none !important; }.poster-card { opacity: 1; } }
</style>
