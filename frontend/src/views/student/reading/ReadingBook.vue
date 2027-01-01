<template>
  <div class="reading-book" :class="`theme-${theme}`" v-loading="loading">
    <!-- 顶部导航 -->
    <div class="top-nav">
      <div class="nav-title">{{ book?.title }}</div>
      <div class="nav-right">
        <el-button text @click="exportEpub" title="导出 EPUB" v-if="book?.book_format === 'md' || book?.book_format === 'txt'" :loading="exporting">
          <span class="export-btn">📖 导出</span>
        </el-button>
        <el-button text @click="cycleTheme" title="切换阅读主题" v-if="book?.book_format !== 'pdf'">
          <span class="theme-btn">{{ themeLabel }}</span>
        </el-button>
        <el-button text @click="cycleFontSize" title="调整字号" v-if="book?.book_format !== 'pdf'">
          <span class="font-size-btn">A{{ fontSizeLabel }}</span>
        </el-button>
        <el-button text class="toc-toggle" @click="tocVisible = true" v-if="book?.book_format !== 'pdf' && (book?.toc?.length || epubToc.length)">
          <el-icon><Menu /></el-icon> 目录
        </el-button>
      </div>
    </div>

    <!-- 阅读进度条 -->
    <div class="reading-progress-bar" v-if="book">
      <div class="reading-progress-fill" :style="{ width: scrollPercent + '%' }"></div>
    </div>

    <div class="content-layout" :class="{ 'epub-full': book?.book_format === 'epub' }" v-if="book">
      <!-- 桌面端侧边目录 -->
      <aside class="side-toc" v-if="book.book_format !== 'pdf' && (book.toc?.length || epubToc.length)">
        <div class="toc-title">目录</div>
        <div class="toc-list">
          <!-- md/txt 目录 -->
          <template v-if="book.book_format === 'md' || book.book_format === 'txt'">
            <div
              v-for="item in book.toc || []"
              :key="item.anchor"
              class="toc-item"
              :class="{ [`level-${item.level}`]: true, active: activeAnchor === item.anchor }"
              @click="scrollToAnchor(item.anchor)"
            >
              {{ item.title }}
            </div>
          </template>
          <!-- epub 目录 -->
          <template v-else-if="book.book_format === 'epub'">
            <div
              v-for="item in epubToc"
              :key="item.href"
              class="toc-item"
              :class="{ [`level-${item.level || 2}`]: true, active: activeEpubHref === item.href }"
              @click="navigateEpub(item.href)"
            >
              {{ item.label }}
            </div>
          </template>
        </div>
      </aside>

      <!-- 正文：md/txt 滚动模式 -->
      <main
        v-if="book.book_format === 'md' || book.book_format === 'txt'"
        class="book-body"
        :class="`font-${fontSize}`"
        ref="bodyRef"
        @scroll="onScroll"
      >
        <div class="md-content" v-html="contentHtml" @click="handleContentClick"></div>
        <div class="body-bottom">
          <el-button type="primary" size="large" round class="quiz-btn" @click="openQuizDialog">
            🎯 开始闯关
          </el-button>
        </div>
      </main>

      <!-- 正文：epub 渲染容器 -->
      <main
        v-else-if="book.book_format === 'epub'"
        class="book-body epub-container"
        :class="`font-${fontSize}`"
        ref="epubRef"
      >
        <div id="epub-viewer"></div>
      </main>

      <!-- 正文：pdf 渲染 -->
      <main
        v-else-if="book.book_format === 'pdf'"
        class="book-body pdf-container"
        ref="pdfRef"
        @scroll="onPdfScroll"
      >
        <div class="pdf-pages">
          <div v-for="page in pdfRenderedPages" :key="page" class="pdf-page-wrapper">
            <canvas :ref="el => setPdfCanvasRef(el as HTMLCanvasElement, page)"></canvas>
          </div>
        </div>
        <div v-if="pdfLoading" class="pdf-loading">
          <el-icon class="is-loading"><Loading /></el-icon> 加载中...
        </div>
      </main>
    </div>

    <!-- 移动端目录抽屉 -->
    <el-drawer v-model="tocVisible" title="目录" direction="rtl" size="75%">
      <div class="toc-list drawer-toc">
        <template v-if="book?.book_format === 'md' || book?.book_format === 'txt'">
          <div
            v-for="item in book?.toc || []"
            :key="item.anchor"
            class="toc-item"
            :class="{ [`level-${item.level}`]: true }"
            @click="scrollToAnchor(item.anchor); tocVisible = false"
          >
            {{ item.title }}
          </div>
        </template>
        <template v-else-if="book?.book_format === 'epub'">
          <div
            v-for="item in epubToc"
            :key="item.href"
            class="toc-item"
            :class="{ [`level-${item.level || 2}`]: true }"
            @click="navigateEpub(item.href); tocVisible = false"
          >
            {{ item.label }}
          </div>
        </template>
      </div>
    </el-drawer>

    <!-- 闯关设置弹窗（仅 md/txt） -->
    <el-dialog v-model="quizDialogVisible" title="开始闯关" width="360px" :close-on-click-modal="false">
      <div class="quiz-form">
        <div class="form-row">
          <span class="form-label">出题范围</span>
          <el-select v-model="quizSection" placeholder="全书" style="flex:1">
            <el-option label="全书随机" value="" />
            <el-option
              v-for="sec in sectionOptions"
              :key="sec"
              :label="sec"
              :value="sec"
            />
          </el-select>
        </div>
        <div class="form-row">
          <span class="form-label">题目数量</span>
          <el-radio-group v-model="quizCount">
            <el-radio-button :value="5">5题</el-radio-button>
            <el-radio-button :value="8">8题</el-radio-button>
            <el-radio-button :value="10">10题</el-radio-button>
          </el-radio-group>
        </div>
        <p class="quiz-tip">题库里没有的题会由 AI 现场生成，可能需要等待十几秒哦。</p>
      </div>
      <template #footer>
        <el-button @click="quizDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="creatingQuiz" @click="startQuiz">出发！</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Menu, Loading } from '@element-plus/icons-vue'
import { marked } from 'marked'
import { readingApi } from '@/api/reading'
import type { ReadingBookDetail } from '@/api/reading'
import { playClickSound } from '@/utils/soundEffects'
import request from '@/utils/request'

const route = useRoute()
const router = useRouter()
const bookId = route.params.id as string

const loading = ref(false)
const book = ref<ReadingBookDetail | null>(null)
const contentHtml = ref('')
const activeAnchor = ref('')
const tocVisible = ref(false)
const bodyRef = ref<HTMLElement | null>(null)

// 字号：1=小 2=中 3=大
const fontSize = ref(2)
const fontSizeLabel = computed(() => ['', '小', '中', '大'][fontSize.value])
function cycleFontSize() {
  playClickSound()
  fontSize.value = fontSize.value >= 3 ? 1 : fontSize.value + 1
}

// 阅读主题：paper 护眼纸黄 / white 素白 / night 夜间（选择持久化）
type ReaderTheme = 'paper' | 'white' | 'night'
const READER_THEMES: ReaderTheme[] = ['paper', 'white', 'night']
const THEME_LABELS: Record<ReaderTheme, string> = { paper: '📜 纸黄', white: '⬜ 素白', night: '🌙 夜间' }
// epub 由 epub.js 独立渲染，无法吃页面 CSS 变量，单独给一组 body/html 配色
const EPUB_THEME_BG: Record<ReaderTheme, { bg: string; color: string }> = {
  paper: { bg: '#f3ece0', color: '#4a4033' },
  white: { bg: '#ffffff', color: '#333333' },
  night: { bg: '#1b1f24', color: '#c7cdd4' },
}
const THEME_STORAGE_KEY = 'edu_reader_theme'
const theme = ref<ReaderTheme>((localStorage.getItem(THEME_STORAGE_KEY) as ReaderTheme) || 'paper')
const themeLabel = computed(() => THEME_LABELS[theme.value])
function cycleTheme() {
  playClickSound()
  const i = READER_THEMES.indexOf(theme.value)
  theme.value = READER_THEMES[(i + 1) % READER_THEMES.length]
  localStorage.setItem(THEME_STORAGE_KEY, theme.value)
}

// 滚动进度
const scrollPercent = ref(0)
let saveTimer: ReturnType<typeof setTimeout> | null = null

// 闯关弹窗
const quizDialogVisible = ref(false)
const creatingQuiz = ref(false)
const quizCount = ref(8)
const quizSection = ref('')

// 导出 EPUB
const exporting = ref(false)
const sectionOptions = computed(() =>
  (book.value?.toc || []).filter(t => t.level === 2).map(t => t.title)
)

// ============ EPUB 相关 ============
const epubRef = ref<HTMLElement | null>(null)
const epubToc = ref<{ label: string; href: string; level?: number }[]>([])
const activeEpubHref = ref('')
let epubBook: any = null
let epubRendition: any = null

// ============ PDF 相关 ============
const pdfRef = ref<HTMLElement | null>(null)
const pdfLoading = ref(false)
const pdfRenderedPages = ref<number[]>([])
let pdfDoc: any = null
const pdfCanvasRefs = new Map<number, HTMLCanvasElement>()

function setPdfCanvasRef(el: HTMLCanvasElement | null, page: number) {
  if (el) {
    pdfCanvasRefs.set(page, el)
  }
}

function openQuizDialog() {
  playClickSound()
  quizDialogVisible.value = true
}

async function startQuiz() {
  if (!book.value) return
  creatingQuiz.value = true
  try {
    const res = await readingApi.createQuiz(book.value.id, {
      question_count: quizCount.value,
      section_title: quizSection.value || undefined,
    })
    quizDialogVisible.value = false
    router.push({
      path: `/student/reading/quiz/${res.session_id}`,
      state: {
        bookId: book.value.id,
        bookTitle: res.book_title,
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        questions: res.questions as any,
      },
    })
  } catch (e: any) {
    console.error('创建闯关失败', e)
    ElMessage.error(e?.response?.data?.detail || '创建闯关失败，请稍后重试')
  } finally {
    creatingQuiz.value = false
  }
}

// ============ 导出 EPUB ============
async function exportEpub() {
  if (!book.value) return
  playClickSound()
  exporting.value = true
  try {
    const blob = await readingApi.exportEpub(book.value.id)
    // 创建下载链接
    const url = window.URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${book.value.title}.epub`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    window.URL.revokeObjectURL(url)
    ElMessage.success('导出成功')
  } catch (e: any) {
    console.error('导出 EPUB 失败', e)
    ElMessage.error(e?.response?.data?.detail || '导出失败，请稍后重试')
  } finally {
    exporting.value = false
  }
}

// ============ MD/TXT 渲染 ============

function scrollToAnchor(anchor: string) {
  playClickSound()
  const el = document.getElementById(anchor)
  if (el) {
    el.scrollIntoView({ behavior: 'smooth', block: 'start' })
    activeAnchor.value = anchor
  }
}

function handleContentClick(e: MouseEvent) {
  const target = (e.target as HTMLElement).closest('[id^="sec-"]')
  if (target) activeAnchor.value = target.id
}

function onScroll() {
  const el = bodyRef.value
  if (!el) return

  const scrollTop = el.scrollTop
  const scrollHeight = el.scrollHeight - el.clientHeight
  const percent = scrollHeight > 0 ? Math.round((scrollTop / scrollHeight) * 100) : 0
  scrollPercent.value = Math.min(100, Math.max(0, percent))

  const toc = book.value?.toc || []
  for (let i = toc.length - 1; i >= 0; i--) {
    const el2 = document.getElementById(toc[i].anchor)
    if (el2) {
      const rect = el2.getBoundingClientRect()
      const bodyRect = el.getBoundingClientRect()
      if (rect.top <= bodyRect.top + 100) {
        activeAnchor.value = toc[i].anchor
        break
      }
    }
  }

  debouncedSaveProgress()
}

function debouncedSaveProgress() {
  if (saveTimer) clearTimeout(saveTimer)
  saveTimer = setTimeout(() => saveProgress(), 2000)
}

function renderMarkdown() {
  if (!book.value?.content_md) return
  const html = marked.parse(book.value.content_md, { async: false }) as string
  const tpl = document.createElement('template')
  tpl.innerHTML = html
  const toc = book.value.toc || []
  let idx = 0
  tpl.content.querySelectorAll('h2, h3').forEach(h => {
    if (idx < toc.length) {
      h.id = toc[idx].anchor
      idx += 1
    }
  })
  contentHtml.value = tpl.innerHTML
}

// ============ EPUB 渲染 ============

async function initEpub() {
  if (!book.value) return
  try {
    const ePub = (await import('epubjs')).default
    // 获取文件
    const res = await request.get(`/api/v1/reading/books/${bookId}/file`, {
      responseType: 'arraybuffer',
    })
    epubBook = ePub(res.data)
    await epubBook.ready

    // 获取目录
    const navigation = epubBook.navigation?.toc || []
    epubToc.value = flattenToc(navigation)

    // 渲染
    epubRendition = epubBook.renderTo('epub-viewer', {
      width: '100%',
      height: '100%',
      flow: 'scrolled',
      spread: 'none',
    })

    // 设置字体大小
    updateEpubFontSize()

    // 监听位置变化（进度追踪）
    epubRendition.on('relocated', (location: any) => {
      if (location?.start?.cfi) {
        // 找到当前章节
        const href = location.start.href
        activeEpubHref.value = href
        // 计算百分比
        const progress = epubBook.locations?.percentageFromCfi?.(location.start.cfi)
        if (progress !== undefined && progress !== null) {
          scrollPercent.value = Math.round(progress * 100)
        }
        debouncedSaveProgress()
      }
    })

    // 恢复进度
    await loadProgress()

    // 如果没有进度，显示第一页
    if (!activeEpubHref.value && epubToc.value.length > 0) {
      const firstHref = epubToc.value[0].href
      activeEpubHref.value = firstHref
      if (epubRendition) {
        epubRendition.display(firstHref)
      }
    } else if (!activeEpubHref.value && epubBook.locations?.length) {
      // 无目录但有内容，显示起始位置
      if (epubRendition) {
        epubRendition.display()
      }
    }
  } catch (e) {
    console.error('EPUB 加载失败', e)
    ElMessage.error('EPUB 加载失败')
  }
}

function flattenToc(toc: any[], level = 2): { label: string; href: string; level: number }[] {
  const result: { label: string; href: string; level: number }[] = []
  for (const item of toc) {
    if (item.label) {
      result.push({ label: item.label, href: item.href || '', level })
    }
    if (item.subitems?.length) {
      result.push(...flattenToc(item.subitems, level + 1))
    }
  }
  return result
}

function navigateEpub(href: string) {
  playClickSound()
  if (epubRendition && href) {
    epubRendition.display(href)
  }
}

function updateEpubFontSize() {
  if (!epubRendition) return
  const sizes = ['100%', '120%', '140%']
  const size = sizes[fontSize.value - 1] || '120%'
  const t = EPUB_THEME_BG[theme.value]
  epubRendition.themes?.default?.override?.({
    html: { background: t.bg },
    body: { 'font-size': size, background: t.bg, color: t.color },
  })
}

function cleanupEpub() {
  if (epubRendition) {
    epubRendition.destroy()
    epubRendition = null
  }
  if (epubBook) {
    epubBook.destroy()
    epubBook = null
  }
}

watch(fontSize, () => {
  if (book.value?.book_format === 'epub') {
    updateEpubFontSize()
  }
})

watch(theme, () => {
  if (book.value?.book_format === 'epub') {
    updateEpubFontSize()
  }
})

// ============ PDF 渲染 ============

async function initPdf() {
  if (!book.value) return
  pdfLoading.value = true
  try {
    const pdfjsLib = await import('pdfjs-dist')
    // 设置 worker
    pdfjsLib.GlobalWorkerOptions.workerSrc = new URL(
      'pdfjs-dist/build/pdf.worker.min.mjs',
      import.meta.url,
    ).toString()

    // 获取文件
    const res = await request.get(`/api/v1/reading/books/${bookId}/file`, {
      responseType: 'arraybuffer',
    })

    pdfDoc = await pdfjsLib.getDocument({ data: res.data }).promise

    // 初始渲染前3页
    const totalPages = pdfDoc.numPages
    const initialPages = Math.min(3, totalPages)
    pdfRenderedPages.value = Array.from({ length: initialPages }, (_, i) => i + 1)

    await nextTick()
    for (let i = 1; i <= initialPages; i++) {
      await renderPdfPage(i)
    }
  } catch (e) {
    console.error('PDF 加载失败', e)
    ElMessage.error('PDF 加载失败')
  } finally {
    pdfLoading.value = false
  }
}

async function renderPdfPage(pageNum: number) {
  if (!pdfDoc) return
  const canvas = pdfCanvasRefs.get(pageNum)
  if (!canvas) return

  try {
    const page = await pdfDoc.getPage(pageNum)
    const scale = fontSize.value === 1 ? 1.2 : fontSize.value === 2 ? 1.5 : 1.8
    const viewport = page.getViewport({ scale })

    canvas.height = viewport.height
    canvas.width = viewport.width

    const ctx = canvas.getContext('2d')
    if (!ctx) return

    await page.render({
      canvasContext: ctx,
      viewport: viewport,
    }).promise
  } catch (e) {
    console.error(`PDF 第${pageNum}页渲染失败`, e)
  }
}

async function onPdfScroll() {
  const el = pdfRef.value
  if (!el || !pdfDoc) return

  // 计算进度
  const scrollTop = el.scrollTop
  const scrollHeight = el.scrollHeight - el.clientHeight
  const percent = scrollHeight > 0 ? Math.round((scrollTop / scrollHeight) * 100) : 0
  scrollPercent.value = Math.min(100, Math.max(0, percent))

  debouncedSaveProgress()

  // 懒加载：检查是否需要加载更多页
  const totalPages = pdfDoc.numPages
  const currentMax = Math.max(...pdfRenderedPages.value)
  if (currentMax < totalPages) {
    const scrollBottom = el.scrollTop + el.clientHeight
    const threshold = el.scrollHeight - 500
    if (scrollBottom >= threshold) {
      const newPages = Math.min(currentMax + 3, totalPages)
      for (let i = currentMax + 1; i <= newPages; i++) {
        pdfRenderedPages.value.push(i)
      }
      await nextTick()
      for (let i = currentMax + 1; i <= newPages; i++) {
        await renderPdfPage(i)
      }
    }
  }
}

function cleanupPdf() {
  if (pdfDoc) {
    pdfDoc.destroy()
    pdfDoc = null
  }
  pdfCanvasRefs.clear()
  pdfRenderedPages.value = []
}

// ============ 进度保存/恢复 ============

async function saveProgress() {
  if (!book.value) return
  try {
    let currentSection: string | null = null
    if (book.value.book_format === 'md' || book.value.book_format === 'txt') {
      const toc = book.value.toc || []
      for (const t of toc) {
        if (t.anchor === activeAnchor.value) {
          currentSection = t.title
          break
        }
      }
    } else if (book.value.book_format === 'epub') {
      const item = epubToc.value.find(t => t.href === activeEpubHref.value)
      if (item) currentSection = item.label
    }
    await request.put(`/api/v1/reading/books/${book.value.id}/progress`, {
      scroll_percent: scrollPercent.value,
      current_section: currentSection,
    })
  } catch (e) {
    console.warn('保存进度失败', e)
  }
}

async function loadProgress() {
  if (!book.value) return
  try {
    const res = await request.get(`/api/v1/reading/books/${book.value.id}/progress`)
    const percent = res.data?.scroll_percent || 0
    const section = res.data?.current_section

    if (book.value.book_format === 'md' || book.value.book_format === 'txt') {
      if (percent > 0 && bodyRef.value) {
        await nextTick()
        const el = bodyRef.value
        const scrollHeight = el.scrollHeight - el.clientHeight
        el.scrollTop = Math.round((percent / 100) * scrollHeight)
        scrollPercent.value = percent
      }
      if (section && book.value) {
        const toc = book.value.toc || []
        const item = toc.find(t => t.title === section)
        if (item) activeAnchor.value = item.anchor
      }
    } else if (book.value.book_format === 'epub') {
      scrollPercent.value = percent
      if (section) {
        const item = epubToc.value.find(t => t.label === section)
        if (item) {
          activeEpubHref.value = item.href
          if (epubRendition) {
            epubRendition.display(item.href)
          }
        }
      }
    }
    // PDF 进度恢复在 initPdf 后通过 scrollTop 实现
  } catch (e) {
    console.warn('加载进度失败', e)
  }
}

// ============ 加载书籍 ============

async function loadBook() {
  loading.value = true
  try {
    book.value = await readingApi.getBook(bookId)

    if (book.value.book_format === 'md' || book.value.book_format === 'txt') {
      renderMarkdown()
      await nextTick()
      await loadProgress()
      // 支持 ?section= 直达
      const sectionTitle = route.query.section as string
      if (sectionTitle) {
        const item = (book.value.toc || []).find(t => t.title === sectionTitle)
        if (item) setTimeout(() => scrollToAnchor(item.anchor), 300)
      }
    } else if (book.value.book_format === 'epub') {
      await nextTick()
      await initEpub()
    } else if (book.value.book_format === 'pdf') {
      await nextTick()
      await initPdf()
    }
  } catch (e) {
    console.error('加载书籍失败', e)
    ElMessage.error('加载书籍失败')
  } finally {
    loading.value = false
  }
}

onMounted(loadBook)

onUnmounted(() => {
  saveProgress()
  cleanupEpub()
  cleanupPdf()
})
</script>

<style scoped>
.reading-book {
  min-height: 100vh;
  /* 默认：护眼纸黄 */
  --rd-bg: #efe6d6;
  --rd-surface: #f7f0e2;
  --rd-ink: #4a4033;
  --rd-heading: #33291d;
  --rd-accent: #c8791f;
  --rd-quote-bg: #f1e6cf;
  --rd-quote-ink: #7a6a52;
  --rd-line: #e0d3ba;
  --rd-thead: #ece0c6;
  --rd-nav-bg: rgba(247, 240, 226, 0.95);
  --rd-toc-hover: #ece1cc;
  --rd-toc-active-bg: #f6e4c4;
  --rd-muted: #8a7a60;
  background: var(--rd-bg);
}

.reading-book.theme-white {
  --rd-bg: #f3f4f6;
  --rd-surface: #ffffff;
  --rd-ink: #374151;
  --rd-heading: #111827;
  --rd-accent: #d98a2b;
  --rd-quote-bg: #f6f7f9;
  --rd-quote-ink: #6b7280;
  --rd-line: #e5e7eb;
  --rd-thead: #f3f4f6;
  --rd-nav-bg: rgba(255, 255, 255, 0.95);
  --rd-toc-hover: #f3f4f6;
  --rd-toc-active-bg: #fdf0dd;
  --rd-muted: #9ca3af;
}

.reading-book.theme-night {
  --rd-bg: #14181d;
  --rd-surface: #1e2329;
  --rd-ink: #c3cad2;
  --rd-heading: #e6e9ec;
  --rd-accent: #d7a34a;
  --rd-quote-bg: #262c33;
  --rd-quote-ink: #a7afb8;
  --rd-line: #333b44;
  --rd-thead: #2a3138;
  --rd-nav-bg: rgba(30, 35, 41, 0.95);
  --rd-toc-hover: #2a3138;
  --rd-toc-active-bg: #3a3320;
  --rd-muted: #7e8894;
}

.top-nav {
  position: sticky;
  top: 0;
  z-index: 10;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: var(--rd-nav-bg);
  backdrop-filter: blur(6px);
  border-bottom: 1px solid var(--rd-line);
}

.nav-title {
  flex: 1;
  text-align: center;
  font-size: 16px;
  font-weight: 600;
  color: var(--rd-heading);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.nav-right {
  display: flex;
  align-items: center;
}

.font-size-btn {
  font-weight: 700;
  font-size: 15px;
}

.theme-btn {
  font-size: 13px;
  font-weight: 600;
  color: var(--rd-ink);
}

/* 阅读进度条 */
.reading-progress-bar {
  height: 3px;
  background: var(--rd-line);
  position: sticky;
  top: 49px;
  z-index: 9;
}

.reading-progress-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--rd-accent), color-mix(in srgb, var(--rd-accent) 55%, #ffffff));
  transition: width 0.3s ease;
  border-radius: 0 2px 2px 0;
}

.content-layout {
  display: flex;
  max-width: 1100px;
  margin: 0 auto;
  gap: 20px;
  padding: 16px;
}

.content-layout.epub-full {
  max-width: 100%;
  padding: 0 8px;
}

.side-toc {
  display: none;
  width: 240px;
  flex-shrink: 0;
  position: sticky;
  top: 60px;
  max-height: calc(100vh - 80px);
  overflow-y: auto;
  background: var(--rd-surface);
  border-radius: 12px;
  padding: 12px;
}

@media (min-width: 900px) {
  .side-toc {
    display: block;
  }
  .toc-toggle {
    display: none;
  }
}

.toc-title {
  font-weight: 600;
  color: var(--rd-heading);
  margin-bottom: 8px;
  padding-left: 8px;
}

.toc-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.toc-item {
  padding: 6px 10px;
  border-radius: 8px;
  font-size: 14px;
  color: var(--rd-ink);
  cursor: pointer;
  line-height: 1.4;
}

.toc-item:hover {
  background: var(--rd-toc-hover);
}

.toc-item.active {
  background: var(--rd-toc-active-bg);
  color: var(--rd-accent);
  font-weight: 600;
}

.toc-item.level-3 {
  padding-left: 24px;
  font-size: 13px;
  color: var(--rd-muted);
}

.book-body {
  flex: 1;
  min-width: 0;
  background: var(--rd-surface);
  border-radius: 14px;
  padding: 16px 10px 32px;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.06);
  overflow-y: auto;
  max-height: calc(100vh - 80px);
}

.book-body.font-1 { font-size: 14px; }
.book-body.font-2 { font-size: 16px; }
.book-body.font-3 { font-size: 19px; }

/* MD/TXT 样式 */
.md-content {
  color: var(--rd-ink);
  line-height: 1.9;
}

.md-content :deep(h1) {
  font-size: 1.6em;
  text-align: center;
  margin: 0.6em 0 1em;
  color: var(--rd-heading);
}

.md-content :deep(h2) {
  font-size: 1.35em;
  margin: 1.6em 0 0.8em;
  padding-left: 10px;
  border-left: 5px solid var(--rd-accent);
  color: var(--rd-heading);
  scroll-margin-top: 70px;
}

.md-content :deep(h3) {
  font-size: 1.15em;
  margin: 1.2em 0 0.6em;
  color: var(--rd-heading);
  scroll-margin-top: 70px;
}

.md-content :deep(p) {
  margin: 0.8em 0;
}

.md-content :deep(blockquote) {
  margin: 1em 0;
  padding: 10px 16px;
  background: var(--rd-quote-bg);
  border-left: 4px solid var(--rd-accent);
  border-radius: 0 8px 8px 0;
  color: var(--rd-quote-ink);
}

.md-content :deep(table) {
  width: 100%;
  border-collapse: collapse;
  margin: 1em 0;
  font-size: 0.92em;
  display: block;
  overflow-x: auto;
}

.md-content :deep(th),
.md-content :deep(td) {
  border: 1px solid var(--rd-line);
  padding: 8px 10px;
  text-align: left;
}

.md-content :deep(th) {
  background: var(--rd-thead);
  font-weight: 600;
}

.md-content :deep(hr) {
  border: none;
  border-top: 1px dashed var(--rd-line);
  margin: 2em 0;
}

.md-content :deep(strong) {
  color: var(--rd-accent);
}

/* EPUB 样式 */
.book-body.epub-container {
  background: transparent;
  border-radius: 0;
  box-shadow: none;
  padding: 0;
  max-height: calc(100vh - 56px);
}

#epub-viewer {
  width: 100%;
  height: calc(100vh - 56px);
  overflow: hidden;
}

#epub-viewer :deep(.epub-container) {
  padding: 0;
}

/* PDF 样式 */
.pdf-container {
  padding: 0;
  background: #f5f5f5;
}

.pdf-pages {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  padding: 16px;
}

.pdf-page-wrapper {
  background: #fff;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  border-radius: 4px;
  overflow: hidden;
}

.pdf-page-wrapper canvas {
  display: block;
  max-width: 100%;
  height: auto;
}

.pdf-loading {
  text-align: center;
  padding: 40px;
  color: #909399;
  font-size: 14px;
}

.pdf-loading .is-loading {
  font-size: 24px;
  margin-right: 8px;
}

.body-bottom {
  margin-top: 32px;
  text-align: center;
}

.quiz-btn {
  padding: 14px 48px;
  font-size: 17px;
}

.quiz-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.form-row {
  display: flex;
  align-items: center;
  gap: 12px;
}

.form-label {
  width: 70px;
  flex-shrink: 0;
  color: #606266;
}

.quiz-tip {
  margin: 0;
  font-size: 12px;
  color: #909399;
}

.drawer-toc {
  padding: 8px;
}

/* 导出按钮 */
.export-btn {
  font-size: 13px;
  color: var(--color-primary);
}

.nav-right .export-btn:hover {
  color: var(--color-primary);
}
</style>
