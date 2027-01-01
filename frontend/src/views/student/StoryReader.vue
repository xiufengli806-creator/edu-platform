<template>
  <div class="story-reader" v-loading="loading">
    <template v-if="story">
      <!-- 顶部：进度条 + 页码 -->
      <div class="reader-head">
        <div class="head-progress">
          <el-progress
            :percentage="progressPercent"
            :stroke-width="4"
            :show-text="false"
            color="var(--color-primary)"
          />
        </div>
        <div class="head-page">{{ currentPage + 1 }}/{{ totalPages }}</div>
      </div>

      <!-- 书页区域 -->
      <div
        class="reader-page"
        @touchstart.passive="onTouchStart"
        @touchend.passive="onTouchEnd"
      >
        <Transition :name="flipDirection" mode="out-in">
          <div :key="currentPage" class="page-inner">
            <!-- 第一页：标题与插图 -->
            <div v-if="currentPage === 0" class="page-cover">
              <h2 class="cover-title">{{ story.title || '识字故事' }}</h2>
              <div v-if="story.image_svg" class="cover-illustration" v-html="story.image_svg" />
              <div class="cover-chars">
                <el-tag
                  v-for="char in story.characters_used"
                  :key="char"
                  type="primary"
                  effect="plain"
                  size="small"
                >
                  {{ char }}
                </el-tag>
              </div>
              <div class="cover-hint">点击故事里带颜色的字，可以查看它的意思</div>
            </div>

            <!-- 正文页（封面之后） -->
            <div class="page-text" v-if="currentPage > 0">
              <p v-for="(paragraph, pIndex) in pages[currentPage]" :key="pIndex" class="text-para">
                <template v-for="(part, sIndex) in parseParagraph(paragraph)" :key="sIndex">
                  <span
                    v-if="part.isTarget"
                    class="target-char"
                    @click="openCharDetail(part.text)"
                  >{{ part.text }}</span>
                  <span v-else>{{ part.text }}</span>
                </template>
              </p>
            </div>

            <!-- 最后一页：小测入口 -->
            <div v-if="isLastPage" class="page-end">
              <div class="end-title">读完啦！</div>
              <div class="end-desc">来做个小测，看看这些字你记住了吗</div>
              <el-button type="primary" size="large" round @click="goQuiz">
                <el-icon><EditPen /></el-icon>
                开始小测（{{ story.characters_used.length }} 个字）
              </el-button>
              <div v-if="story.last_quiz" class="end-last">
                上次成绩：{{ story.last_quiz.correct_count }}/{{ story.last_quiz.total_count }}
              </div>
            </div>
          </div>
        </Transition>
      </div>

      <!-- 底部翻页栏 -->
      <div class="reader-foot">
        <el-button
          class="foot-btn"
          :disabled="currentPage === 0"
          @click="prevPage"
        >
          <el-icon><ArrowLeft /></el-icon>
          上一页
        </el-button>
        <div class="foot-dots">
          <span
            v-for="index in totalPages"
            :key="index"
            class="dot"
            :class="{ active: index - 1 === currentPage }"
            @click="jumpTo(index - 1)"
          />
        </div>
        <el-button
          class="foot-btn"
          type="primary"
          :disabled="isLastPage"
          @click="nextPage"
        >
          下一页
          <el-icon><ArrowRight /></el-icon>
        </el-button>
      </div>

      <!-- 点字详情：移动端底部抽屉 / 桌面右侧抽屉 -->
      <el-drawer
        v-model="charDrawerVisible"
        :direction="isMobile ? 'btt' : 'rtl'"
        :size="isMobile ? 'auto' : '380px'"
        :with-header="false"
      >
        <div v-if="activeChar" class="char-detail">
          <div class="char-hero">
            <div class="char-big">{{ activeChar.character }}</div>
            <div class="char-meta">
              <div class="char-pinyin">{{ activeChar.pinyin }}</div>
              <div class="char-tags">
                <el-tag v-if="activeChar.stroke_count" size="small" type="info">{{ activeChar.stroke_count }}画</el-tag>
                <el-tag v-if="activeChar.radical" size="small" type="info">部首 {{ activeChar.radical }}</el-tag>
                <el-tag v-if="activeChar.structure" size="small" type="info">{{ activeChar.structure }}</el-tag>
              </div>
            </div>
          </div>

          <div v-if="activeChar.meaning" class="char-block">
            <div class="block-label">意思</div>
            <div class="block-text">{{ activeChar.meaning }}</div>
          </div>

          <div v-if="activeChar.words?.length" class="char-block">
            <div class="block-label">组词</div>
            <div class="block-words">
              <el-tag v-for="word in activeChar.words" :key="word" size="small" effect="plain">
                {{ word }}
              </el-tag>
            </div>
          </div>

          <div v-if="activeChar.example_sentence" class="char-block">
            <div class="block-label">造句</div>
            <div class="block-text">{{ activeChar.example_sentence }}</div>
          </div>

          <div class="char-actions">
            <el-button type="success" round @click="markChar('mastered')">认识了</el-button>
            <el-button type="warning" round plain @click="markChar('learning')">需要复习</el-button>
          </div>
        </div>
      </el-drawer>
    </template>

    <el-empty v-else-if="!loading" description="故事不存在或已被下架" />
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import { ArrowLeft, ArrowRight, EditPen } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getStoryDetail, updateStoryProgress, markCharacter } from '@/api/characters'
import type { StoryCharacterDetail, StoryDetail } from '@/api/characters'
import { useDevice } from '@/composables/useDevice'

const route = useRoute()
const router = useRouter()
const { isMobile } = useDevice()

const loading = ref(false)
const story = ref<StoryDetail | null>(null)
const currentPage = ref(0)
const flipDirection = ref('flip-next')

const charDrawerVisible = ref(false)
const activeChar = ref<StoryCharacterDetail | null>(null)

// 阅读计时与进度保存
const readStartAt = ref(Date.now())
let saveTimer: ReturnType<typeof setTimeout> | null = null

/** 每页字数预算：移动端小屏读起来更舒服 */
const charsPerPage = computed(() => (isMobile.value ? 120 : 300))

/** 按段落打包成页：段落不拆分，累计字数超预算就翻页 */
const pages = computed<string[][]>(() => {
  if (!story.value) return []
  const paragraphs = story.value.content
    .split('\n')
    .map((p) => p.trim())
    .filter(Boolean)

  if (!paragraphs.length) return [[]]

  const budget = charsPerPage.value
  const result: string[][] = []
  let bucket: string[] = []
  let count = 0

  for (const paragraph of paragraphs) {
    // 已有内容且加上本段会超出预算 -> 先翻页
    if (bucket.length && count + paragraph.length > budget) {
      result.push(bucket)
      bucket = []
      count = 0
    }
    bucket.push(paragraph)
    count += paragraph.length
  }
  if (bucket.length) result.push(bucket)

  return result
})

const totalPages = computed(() => Math.max(1, pages.value.length))
const isLastPage = computed(() => currentPage.value >= totalPages.value - 1)
const progressPercent = computed(() =>
  Math.round(((currentPage.value + 1) / totalPages.value) * 100)
)

/** 解析【】标注，兼容 AI 未标注时按目标字兜底高亮 */
function parseParagraph(text: string): Array<{ text: string; isTarget: boolean }> {
  const parts: Array<{ text: string; isTarget: boolean }> = []
  const regex = /【([^】]+)】/g
  let lastIndex = 0
  let match: RegExpExecArray | null

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push({ text: text.slice(lastIndex, match.index), isTarget: false })
    }
    parts.push({ text: match[1], isTarget: true })
    lastIndex = regex.lastIndex
  }
  if (lastIndex < text.length) {
    parts.push({ text: text.slice(lastIndex), isTarget: false })
  }

  // AI 未按格式标注时，按目标生字逐字高亮
  if (!parts.some((p) => p.isTarget)) {
    const targets = new Set(story.value?.characters_used || [])
    if (!targets.size) return [{ text, isTarget: false }]

    const fallback: Array<{ text: string; isTarget: boolean }> = []
    let buffer = ''
    for (const ch of text) {
      if (targets.has(ch)) {
        if (buffer) {
          fallback.push({ text: buffer, isTarget: false })
          buffer = ''
        }
        fallback.push({ text: ch, isTarget: true })
      } else {
        buffer += ch
      }
    }
    if (buffer) fallback.push({ text: buffer, isTarget: false })
    return fallback
  }

  return parts
}

function openCharDetail(character: string) {
  const detail = story.value?.character_details.find((c) => c.character === character)
  if (!detail) {
    ElMessage.info(`「${character}」暂无详细资料`)
    return
  }
  activeChar.value = detail
  charDrawerVisible.value = true
}

async function markChar(status: 'mastered' | 'learning') {
  if (!activeChar.value) return
  try {
    await markCharacter(activeChar.value.id, status)
    ElMessage.success(status === 'mastered' ? '已标记为认识' : '已加入复习')
    charDrawerVisible.value = false
  } catch (error) {
    ElMessage.error('标记失败')
  }
}

/** 节流保存进度：翻页 1.5 秒后落库，避免快速翻页刷接口 */
function scheduleSave() {
  if (saveTimer) clearTimeout(saveTimer)
  saveTimer = setTimeout(() => saveProgress(), 1500)
}

async function saveProgress() {
  if (!story.value) return
  if (saveTimer) {
    clearTimeout(saveTimer)
    saveTimer = null
  }

  const increment = Math.round((Date.now() - readStartAt.value) / 1000)
  readStartAt.value = Date.now()

  try {
    await updateStoryProgress(story.value.id, {
      current_page: currentPage.value,
      total_pages: totalPages.value,
      time_increment: increment,
    })
  } catch (error) {
    console.error('Failed to save reading progress:', error)
  }
}

function prevPage() {
  if (currentPage.value > 0) {
    flipDirection.value = 'flip-prev'
    currentPage.value--
  }
}

function nextPage() {
  if (!isLastPage.value) {
    flipDirection.value = 'flip-next'
    currentPage.value++
  }
}

function jumpTo(page: number) {
  flipDirection.value = page > currentPage.value ? 'flip-next' : 'flip-prev'
  currentPage.value = Math.min(Math.max(0, page), totalPages.value - 1)
}

watch(currentPage, () => {
  window.scrollTo({ top: 0 })
  scheduleSave()
})

// 触屏左右滑动翻页
let touchStartX = 0
let touchStartY = 0

function onTouchStart(event: TouchEvent) {
  touchStartX = event.changedTouches[0].clientX
  touchStartY = event.changedTouches[0].clientY
}

function onTouchEnd(event: TouchEvent) {
  const deltaX = event.changedTouches[0].clientX - touchStartX
  const deltaY = event.changedTouches[0].clientY - touchStartY
  // 横向位移足够大且明显大于纵向，才认定为翻页手势
  if (Math.abs(deltaX) < 50 || Math.abs(deltaX) < Math.abs(deltaY)) return
  if (deltaX < 0) nextPage()
  else prevPage()
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'ArrowRight') nextPage()
  else if (event.key === 'ArrowLeft') prevPage()
}

function goQuiz() {
  router.push(`/student/story/${story.value?.id}/quiz`)
}

async function load() {
  loading.value = true
  try {
    const detail = await getStoryDetail(route.params.id as string)
    story.value = detail

    // 询问是否续读（读到中途且未读完时）
    const savedPage = detail.current_page || 0
    if (savedPage > 0 && !detail.completed_at) {
      try {
        await ElMessageBox.confirm(
          `上次读到第 ${savedPage + 1} 页，要继续吗？`,
          '继续阅读',
          { confirmButtonText: '继续', cancelButtonText: '从头开始', type: 'info' }
        )
        currentPage.value = Math.min(savedPage, totalPages.value - 1)
      } catch {
        currentPage.value = 0
      }
    }
    readStartAt.value = Date.now()
  } catch (error) {
    console.error('Failed to load story:', error)
    ElMessage.error('加载故事失败')
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  load()
  window.addEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
})

// 离开页面前保存进度
onBeforeRouteLeave(() => {
  saveProgress()
})
</script>

<style scoped>
.story-reader {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: calc(100vh - 100px);
}

/* 顶部 */
.reader-head {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 0 12px;
}

.head-progress {
  flex: 1;
}

.head-page {
  font-size: 13px;
  color: #6b7280;
  flex-shrink: 0;
  font-variant-numeric: tabular-nums;
}

/* 书页 */
.reader-page {
  flex: 1;
  background: #fffdf8;
  border-radius: 14px;
  padding: 24px 20px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.05);
  overflow: hidden;
  position: relative;
}

.page-inner {
  height: 100%;
}

/* 翻页动画 —— 下一页：从右向左滑入 */
.flip-next-enter-active,
.flip-next-leave-active,
.flip-prev-enter-active,
.flip-prev-leave-active {
  transition: all 0.35s cubic-bezier(0.4, 0, 0.2, 1);
}

.flip-next-enter-from {
  opacity: 0;
  transform: translateX(60px);
}
.flip-next-leave-to {
  opacity: 0;
  transform: translateX(-60px);
}

/* 翻页动画 —— 上一页：从左向右滑入 */
.flip-prev-enter-from {
  opacity: 0;
  transform: translateX(-60px);
}
.flip-prev-leave-to {
  opacity: 0;
  transform: translateX(60px);
}

.page-cover {
  text-align: center;
  padding-bottom: 20px;
  margin-bottom: 20px;
  border-bottom: 1px dashed #e5e7eb;
}

.cover-title {
  font-size: 20px;
  color: #1f2937;
  margin: 0 0 14px;
}

.cover-illustration {
  display: flex;
  justify-content: center;
  margin-bottom: 14px;
}

.cover-illustration :deep(svg) {
  width: 140px;
  height: 140px;
}

.cover-chars {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  justify-content: center;
  margin-bottom: 10px;
}

.cover-hint {
  font-size: 12px;
  color: #9ca3af;
}

/* 正文 */
.text-para {
  font-size: 18px;
  line-height: 2.1;
  color: #1f2937;
  margin: 0 0 14px;
  text-indent: 2em;
}

.target-char {
  color: #f56c6c;
  font-weight: 700;
  background: #fef0f0;
  padding: 1px 3px;
  border-radius: 4px;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}

.target-char:active {
  background: #fde2e2;
}

/* 末页小测入口 */
.page-end {
  margin-top: 24px;
  padding-top: 20px;
  border-top: 1px dashed #e5e7eb;
  text-align: center;
}

.end-title {
  font-size: 18px;
  font-weight: 600;
  color: #67c23a;
  margin-bottom: 6px;
}

.end-desc {
  font-size: 14px;
  color: #6b7280;
  margin-bottom: 16px;
}

.end-last {
  margin-top: 10px;
  font-size: 12px;
  color: #9ca3af;
}

/* 底部翻页 */
.reader-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 0;
}

.foot-btn {
  min-height: 44px;
  min-width: 96px;
}

.foot-dots {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  justify-content: center;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #d1d5db;
  cursor: pointer;
  transition: all 0.2s ease;
}

.dot.active {
  background: var(--color-primary);
  transform: scale(1.4);
}

/* 点字详情 */
.char-detail {
  padding: 8px 4px 16px;
}

.char-hero {
  display: flex;
  align-items: center;
  gap: 16px;
  padding-bottom: 16px;
  border-bottom: 1px solid #f3f4f6;
}

.char-big {
  width: 76px;
  height: 76px;
  border: 2px solid #e5e7eb;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 44px;
  font-weight: 700;
  color: #1f2937;
  flex-shrink: 0;
}

.char-pinyin {
  font-size: 20px;
  color: var(--color-primary);
  margin-bottom: 8px;
}

.char-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.char-block {
  padding: 14px 0;
  border-bottom: 1px solid #f9fafb;
}

.block-label {
  font-size: 12px;
  color: #9ca3af;
  margin-bottom: 6px;
}

.block-text {
  font-size: 15px;
  color: #374151;
  line-height: 1.7;
}

.block-words {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.char-actions {
  display: flex;
  gap: 12px;
  margin-top: 18px;
}

.char-actions .el-button {
  flex: 1;
  min-height: 44px;
}

@media (max-width: 768px) {
  .story-reader {
    min-height: calc(100dvh - 90px);
  }

  .reader-page {
    padding: 16px 12px;
    border-radius: 0;
  }

  .text-para {
    font-size: 20px;
    line-height: 2.2;
  }

  .foot-btn {
    min-width: 84px;
  }

  .reader-foot {
    padding-bottom: calc(12px + env(safe-area-inset-bottom));
  }
}
</style>
