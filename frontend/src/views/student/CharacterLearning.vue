<template>
  <div class="char-learn">
    <!-- 顶部：年级选择 + 进度 -->
    <div class="top-bar">
      <select class="grade-select" v-model="selectedGrade" @change="onGradeChange">
        <option v-for="g in grades" :key="g.grade + g.semester" :value="`${g.grade}-${g.semester}`">
          {{ g.grade }}年级{{ g.semester === 'upper' ? '上' : '下' }}册 ({{ g.character_count }}字)
        </option>
      </select>
      <div class="stat-badges">
        <span class="stat-b mastered">认识 <b>{{ masteredCount }}</b></span>
        <span class="stat-b learning">学习中 <b>{{ learningCount }}</b></span>
        <span class="stat-b unknown">不认识 <b>{{ unknownCount }}</b></span>
      </div>
    </div>

    <!-- 复习按钮行 -->
    <div class="review-btn-row">
      <button class="review-btn review-yesterday" @click="startReview('yesterday')" :disabled="reviewLoading">
        昨日复习
      </button>
      <button class="review-btn review-today" @click="startReview('today')" :disabled="reviewLoading">
        今日巩固
      </button>
    </div>

    <!-- 复习模式遮罩 -->
    <div class="review-overlay" v-if="reviewMode">
      <div class="review-header">
        <button class="review-close" @click="exitReview">✕</button>
        <span class="review-title">{{ reviewMode === 'yesterday' ? '昨日复习' : '今日巩固' }}</span>
        <span class="review-progress">{{ reviewIndex + 1 }} / {{ reviewChars.length }}</span>
      </div>
      <div class="review-tian" :style="{ width: reviewCardSize + 'px', height: reviewCardSize + 'px' }" role="button" tabindex="0" :aria-pressed="reviewFlipped" aria-label="点击卡片揭示详细解释"
        @click="reviewFlipped = !reviewFlipped" @keydown.enter.prevent="reviewFlipped = !reviewFlipped" @keydown.space.prevent="reviewFlipped = !reviewFlipped" v-if="currentReviewChar">
        <div class="review-tian-inner" :class="{ flipped: reviewFlipped }">
          <div class="review-tian-front">
            <div class="review-tian-cross"><div class="rcross-h"></div><div class="rcross-v"></div></div>
            <div class="review-char-main">{{ currentReviewChar.character }}</div>
          </div>
          <div class="review-tian-back">
            <div class="rcard-content">
              <div class="rcard-pinyin">{{ currentReviewChar.pinyin }}</div>
              <div class="rcard-words" v-if="currentReviewChar.words?.length">
                <span class="rcw-tag" v-for="(w, i) in currentReviewChar.words" :key="i">{{ w }}</span>
              </div>
              <div class="rcard-sentence" v-if="currentReviewChar.example_sentence">
                {{ currentReviewChar.example_sentence }}
              </div>
            </div>
          </div>
        </div>
      </div>
      <div class="review-status-row">
        <span :class="'rs-' + currentReviewChar?.status">
          {{ currentReviewChar?.status === 'unknown' ? '不认识' : '学习中' }}
        </span>
        <span class="review-hint">点击卡片翻转</span>
      </div>
      <div class="review-actions">
        <button class="ra-btn ra-known" @click="reviewMark('mastered')">✓ 认识</button>
        <button class="ra-btn ra-unknown" @click="reviewMark('learning')">✗ 还不认识</button>
      </div>
      <div class="review-progress-bar">
        <div class="rpb-fill" :style="{ width: reviewProgressPercent + '%' }"></div>
      </div>
    </div>

    <!-- 复习结果页 -->
    <div class="review-overlay" v-if="reviewDone">
      <div class="review-result">
        <div class="rr-icon">完成</div>
        <div class="rr-title">{{ reviewMode === 'yesterday' ? '昨日复习完成！' : '今日巩固完成！' }}</div>
        <div class="rr-stats">
          <div class="rr-item">
            <span class="rr-num rr-known">{{ reviewKnownCount }}</span>
            <span class="rr-label">认识</span>
          </div>
          <div class="rr-item">
            <span class="rr-num rr-unknown">{{ reviewUnknownCount }}</span>
            <span class="rr-label">还不认识</span>
          </div>
        </div>
        <button class="rr-btn" @click="exitReview">继续学习</button>
      </div>
    </div>

    <!-- 主内容区：田字格 + 详情 + 朗读 + 标记 -->
    <div class="main-area" v-if="currentCharacter && !reviewMode && !reviewDone">
      <!-- 田字格（自适应填充剩余空间） -->
      <div class="char-section">
        <button class="nav-btn card-arrow" aria-label="上一个字" :disabled="currentIndex === 0" @click="prevCharacter">←</button>
        <div class="tian-grid" :style="{ width: cardSize + 'px', height: cardSize + 'px' }" role="button" tabindex="0" :aria-pressed="isFlipped" aria-label="点击卡片切换字卡正反面" @click="flipCard" @keydown.enter.prevent="flipCard" @keydown.space.prevent="flipCard">
          <div class="tian-grid-inner" :class="{ flipped: isFlipped }">
            <div class="tian-front">
              <div class="tian-cross"><div class="cross-h"></div><div class="cross-v"></div></div>
              <div class="char-main" :class="statusClass">{{ currentCharacter.character }}</div>
            </div>
            <div class="tian-back">
              <div class="card-content">
                <div class="card-pinyin">{{ currentCharacter.pinyin }}</div>
                <div class="card-words" v-if="currentCharacter.words?.length">
                  <span class="cw-tag" v-for="(w, i) in currentCharacter.words" :key="i">{{ w }}</span>
                </div>
                <div class="card-structure" v-if="currentCharacter.stroke_count || currentCharacter.radical">
                  <span class="cs-item" v-if="currentCharacter.stroke_count">{{ currentCharacter.stroke_count }}画</span>
                  <span class="cs-item" v-if="currentCharacter.radical">部首：{{ currentCharacter.radical }}</span>
                </div>
                <div class="card-sentence" v-if="currentCharacter.example_sentence">
                  <div class="cs-text">{{ currentCharacter.example_sentence }}</div>
                </div>
              </div>
            </div>
          </div>
        </div>
        <button class="nav-btn card-arrow" aria-label="下一个字" :disabled="nextCardIndex < 0" @click="nextCharacter">→</button>
      </div>

      <!-- 朗读 -->
      <div class="speak-row">
        <button class="speak-btn" @click="speakAll" :disabled="ttsPlaying">
          朗读 {{ ttsPlaying ? '中…' : '' }}
        </button>
      </div>

      <!-- 标记 -->
      <div class="mark-row" v-if="!currentStatus && !savingIds.has(currentCharacter.id)">
        <button class="mark-btn mark-unknown" :class="{ active: currentStatus === 'unknown' }" @click="markStatus('unknown')">不认识</button>
        <button class="mark-btn mark-learning" :class="{ active: currentStatus === 'learning' }" @click="markStatus('learning')">学习中</button>
        <button class="mark-btn mark-mastered" :class="{ active: currentStatus === 'mastered' }" @click="markStatus('mastered')">认识</button>
      </div>
      <div v-else class="mark-row">{{ currentStatus ? '已学过' : '正在保存…' }}</div>
    </div>

    <!-- 空状态 -->
    <div class="empty-area" v-else>
      <div class="empty-icon">空</div>
      <div class="empty-text">请先选择年级和学期</div>
    </div>

    <!-- 底部导航 + 进度 -->
    <div class="bottom-nav" v-if="currentCharacter && !reviewMode && !reviewDone">
      <div class="prog-row">
        <span class="prog-label">已学 {{ studiedCount }} / {{ characters.length }} 字</span>
        <div class="prog-bar"><div class="prog-fill" :style="{ width: progressPercent + '%' }"></div></div>
      </div>
      <div class="progress-actions">
        <button v-if="semesterComplete" class="nav-btn" :disabled="resetting" @click="resetSemester">重置本册</button>
        <button v-else class="nav-btn" :disabled="nextStudyIndex < 0" @click="continueLearning">继续学习</button>
      </div>
      <span class="nav-label">{{ currentCharacter.unit }} · {{ currentIndex + 1 }} / {{ characters.length }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { getGradeList, getCharacterList, markCharacter, getStudentRecords, getReviewChars, resetCharacterSemester } from '@/api/characters'
import type { ReviewChar } from '@/api/characters'
import type { Character } from '@/api/characters'
import { fetchTTS } from '@/api/speech'
import { useAuthStore } from '@/store/auth'
import { useAppSettingsStore } from '@/store/appSettings'
import { playClickSound } from '@/utils/soundEffects'
import { confirmAction } from '@/composables/useConfirmAction'
import { ElMessage } from 'element-plus'

const auth = useAuthStore()
const appSettings = useAppSettingsStore()

// 状态
const grades = ref<Array<{ grade: number; semester: string; character_count: number }>>([])
const selectedGrade = ref('')
const characters = ref<Character[]>([])
const currentIndex = ref(0)
const isFlipped = ref(false)
const characterStatuses = ref<Record<string, string>>({})
const savingIds = ref(new Set<string>())
const resetting = ref(false)
const ttsPlaying = ref(false)
const cardSize = ref(200)

// 复习模式状态
const reviewMode = ref<'yesterday' | 'today' | null>(null)
const reviewDone = ref(false)
const reviewLoading = ref(false)
const reviewChars = ref<ReviewChar[]>([])
const reviewIndex = ref(0)
const reviewKnownCount = ref(0)
const reviewUnknownCount = ref(0)
const reviewFlipped = ref(false)
const reviewCardSize = ref(200)

function updateCardSize() {
  requestAnimationFrame(() => {
    const el = document.querySelector('.char-learn') as HTMLElement
    if (!el) return

    // 用 window.innerHeight 直接算可用高度
    const totalH = window.innerHeight

    // 减去所有固定高度元素
    let fixedH = 0
    // 1) MobileLayout header
    const safeTop = parseInt(getComputedStyle(document.documentElement).getPropertyValue('env(safe-area-inset-top)')) || 0
    fixedH += 48 + safeTop
    // 2) 底部 tabbar
    const tabbar = document.querySelector('.mobile-tabbar') as HTMLElement
    if (tabbar) fixedH += tabbar.offsetHeight
    // 3) 容器内所有 flex-shrink:0 的元素
    const parts = el.querySelectorAll<HTMLElement>('.top-bar, .review-btn-row, .speak-row, .mark-row, .bottom-nav')
    parts.forEach(p => { fixedH += p.offsetHeight })

    // 容器 padding + 各元素间距
    const spacing = 32
    const availH = totalH - fixedH - spacing

    // 宽度：容器内容宽度减去左右 padding
    const availW = el.clientWidth - 124

    cardSize.value = Math.max(80, Math.min(availH, availW))
  })
}

// 计算属性
const currentCharacter = computed(() => characters.value[currentIndex.value] || null)
const currentStatus = computed(() => {
  if (!currentCharacter.value) return ''
  return characterStatuses.value[currentCharacter.value.id] || ''
})
const progressPercent = computed(() => {
  if (characters.value.length === 0) return 0
  return (studiedCount.value / characters.value.length) * 100
})
const statusClass = computed(() => {
  const s = currentStatus.value
  if (s === 'mastered') return 'status-mastered'
  if (s === 'learning') return 'status-learning'
  if (s === 'unknown') return 'status-unknown'
  return ''
})
const masteredCount = computed(() => Object.values(characterStatuses.value).filter(s => s === 'mastered').length)
const learningCount = computed(() => Object.values(characterStatuses.value).filter(s => s === 'learning').length)
const unknownCount = computed(() => Object.values(characterStatuses.value).filter(s => s === 'unknown').length)
const studiedCount = computed(() => masteredCount.value + learningCount.value + unknownCount.value)

const semesterComplete = computed(() => characters.value.length > 0 && studiedCount.value === characters.value.length)
const nextStudyIndex = computed(() => characters.value.findIndex(
  char => !characterStatuses.value[char.id] && !savingIds.value.has(char.id),
))

const nextCardIndex = computed(() => characters.value.findIndex(
  (char, index) => index > currentIndex.value && (
    semesterComplete.value || (!characterStatuses.value[char.id] && !savingIds.value.has(char.id))
  ),
))

// 复习计算属性
const currentReviewChar = computed(() => reviewChars.value[reviewIndex.value] || null)
const reviewProgressPercent = computed(() => {
  if (reviewChars.value.length === 0) return 0
  return ((reviewIndex.value + 1) / reviewChars.value.length) * 100
})

// 方法
async function loadGrades() {
  try {
    const data = await getGradeList()
    grades.value = data
    if (data.length > 0) {
      // 从 localStorage 恢复上次选择的年级
      const savedGrade = loadSelectedGrade()
      const matched = savedGrade && data.some((g: any) => `${g.grade}-${g.semester}` === savedGrade)
      const recentGrade = matched ? null : await getRecentGrade()
      selectedGrade.value = matched ? savedGrade : recentGrade || `${data[0].grade}-${data[0].semester}`
      handleGradeChange()
    }
  } catch (e) {
    console.error('Failed to load grades:', e)
  }
}

async function getRecentGrade(): Promise<string | null> {
  try {
    const records = await getStudentRecords()
    const recent = records[0]
    return recent ? `${recent.grade}-${recent.semester}` : null
  } catch {
    return null
  }
}

function onGradeChange() {
  playClickSound()
  saveSelectedGrade()
  handleGradeChange()
}

async function handleGradeChange() {
  if (!selectedGrade.value) return
  const [grade, semester] = selectedGrade.value.split('-')
  await loadCharacters(parseInt(grade), semester)
}

let gradeLoadId = 0
let pendingMarks = Promise.resolve()

async function loadCharacters(grade: number, semester: string) {
  const loadId = ++gradeLoadId
  characters.value = []
  characterStatuses.value = {}
  try {
    const [data, statuses] = await Promise.all([
      getCharacterList(grade, semester, undefined, 1, 10000),
      getStatusMap(grade, semester),
    ])
    if (loadId !== gradeLoadId) return
    characters.value = (data.items as Character[]).sort(
      (a, b) => a.order_index - b.order_index || a.id.localeCompare(b.id),
    )
    characterStatuses.value = statuses
    currentIndex.value = Math.max(0, nextStudyIndex.value)
    isFlipped.value = false
    await nextTick()
    updateCardSize()
  } catch (e) {
    if (loadId !== gradeLoadId) return
    console.error('Failed to load characters:', e)
    ElMessage.error('加载识字进度失败')
  }
}

async function getStatusMap(grade: number, semester: string) {
  await pendingMarks
  const records = await getStudentRecords(undefined, grade, semester)
  const statusMap: Record<string, string> = {}
  // 接口按更新时间倒序，重复记录取最新状态。
  for (const record of records) {
    statusMap[record.character_id] ??= record.status
  }
  return statusMap
}

function saveMark(id: string, character: string, status: string, learnOnce = false) {
  if (learnOnce) savingIds.value.add(id)
  pendingMarks = pendingMarks.then(async () => {
    try {
      const saved = await markCharacter(id, status, learnOnce)
      if (characters.value.some(item => item.id === id)) {
        characterStatuses.value[id] = saved.status ?? status
      }
    } catch {
      ElMessage.error(`“${character}”标记未保存，请重新标记`)
    } finally {
      if (learnOnce) savingIds.value.delete(id)
    }
  })
}

// ============ 复习功能 ============
async function startReview(mode: 'yesterday' | 'today') {
  playClickSound()
  reviewLoading.value = true
  try {
    await pendingMarks
    const data = await getReviewChars(mode)
    if (!data.items || data.items.length === 0) {
      ElMessage.info(mode === 'yesterday' ? '昨天没有需要复习的字' : '今天还没有学习新字')
      return
    }
    reviewMode.value = mode
    reviewDone.value = false
    reviewChars.value = data.items
    reviewIndex.value = 0
    reviewKnownCount.value = 0
    reviewUnknownCount.value = 0
    reviewFlipped.value = false
    // 计算复习卡片尺寸
    await nextTick()
    updateReviewCardSize()
  } catch (e) {
    ElMessage.error('加载复习字失败')
  } finally {
    reviewLoading.value = false
  }
}

function updateReviewCardSize() {
  const vh = window.innerHeight
  const vw = window.innerWidth
  // 减去 header + status-row + actions + progress-bar + padding
  reviewCardSize.value = Math.max(120, Math.min(vw - 60, vh * 0.38))
}

function reviewMark(status: string) {
  const char = currentReviewChar.value
  if (!reviewMode.value || !char) return
  playClickSound()
  saveMark(char.character_id, char.character, status)
  if (status === 'mastered') {
    reviewKnownCount.value++
  } else {
    reviewUnknownCount.value++
  }
  if (reviewIndex.value < reviewChars.value.length - 1) {
    reviewIndex.value++
    reviewFlipped.value = false
  } else {
    reviewMode.value = null
    reviewDone.value = true
  }
}

function exitReview() {
  playClickSound()
  reviewMode.value = null
  reviewDone.value = false
  reviewChars.value = []
  reviewIndex.value = 0
}

// ============ 年级选择持久化 ============
const gradeKey = computed(() => `char-learn-selected-grade:${auth.user?.id}`)

function saveSelectedGrade() {
  if (!selectedGrade.value) return
  try { localStorage.setItem(gradeKey.value, selectedGrade.value) } catch {}
}

function loadSelectedGrade(): string {
  try { return localStorage.getItem(gradeKey.value) || '' } catch { return '' }
}

function continueLearning() {
  if (nextStudyIndex.value < 0) return
  playClickSound()
  currentIndex.value = nextStudyIndex.value
  isFlipped.value = false
}

async function resetSemester() {
  if (!semesterComplete.value || resetting.value) return
  const selected = selectedGrade.value
  const [grade, semester] = selected.split('-')
  const label = `${grade}年级${semester === 'upper' ? '上' : '下'}册`
  resetting.value = true
  try {
    await confirmAction({
      title: '重置识字进度',
      message: `将清除${label}的识字标记，确认后可从第一个字重新学习。`,
      confirmButtonText: '重置本册',
      danger: true,
    })
    await pendingMarks
    await resetCharacterSemester(Number(grade), semester)
    if (selectedGrade.value === selected) await loadCharacters(Number(grade), semester)
    ElMessage.success('本册识字进度已重置')
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error('重置识字进度失败')
  } finally {
    resetting.value = false
  }
}

function prevCharacter() {
  if (currentIndex.value > 0) {
    playClickSound()
    currentIndex.value--
    isFlipped.value = false
  }
}

function nextCharacter() {
  if (nextCardIndex.value >= 0) {
    playClickSound()
    currentIndex.value = nextCardIndex.value
    isFlipped.value = false
  }
}

function flipCard() {
  isFlipped.value = !isFlipped.value
  playClickSound()
}

function markStatus(status: string) {
  const char = currentCharacter.value
  if (!char || currentStatus.value || savingIds.value.has(char.id)) return
  saveMark(char.id, char.character, status, true)
  if (nextStudyIndex.value >= 0) continueLearning()
  else playClickSound()
}

// TTS 播放
function getZhVoice(): string {
  return appSettings.settings.zhVoice || ''
}

async function playText(text: string) {
  if (!text || ttsPlaying.value) return
  ttsPlaying.value = true
  try {
    const url = await fetchTTS(text, 'zh_child', getZhVoice())
    const audio = new Audio(url)
    audio.play()
    await new Promise<void>((resolve) => {
      audio.onended = () => { URL.revokeObjectURL(url); resolve() }
      audio.onerror = () => resolve()
    })
  } finally {
    ttsPlaying.value = false
  }
}

// 统一朗读：依次朗读 字 → 组词 → 例句
function speakAll() {
  if (!currentCharacter.value || ttsPlaying.value) return
  playClickSound()
  const c = currentCharacter.value
  const parts: string[] = [c.character]
  if (c.words?.length) parts.push(c.words.join('、'))
  if (c.example_sentence) parts.push(c.example_sentence)
  playText(parts.join('。'))
}

// 键盘导航
function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'ArrowLeft') prevCharacter()
  else if (e.key === 'ArrowRight') nextCharacter()
  else if (e.key === ' ') isFlipped.value = !isFlipped.value
}

onMounted(() => {
  // 锁定父容器 MobileLayout 的滚动（真正的滚动源）
  const mobileMain = document.querySelector('.mobile-main') as HTMLElement
  if (mobileMain) {
    mobileMain.style.overflow = 'hidden'
  }
  document.body.style.overflow = 'hidden'
  loadGrades()
  window.addEventListener('keydown', handleKeydown)
  // 延迟一帧确保 DOM 布局完成后再计算
  requestAnimationFrame(() => {
    updateCardSize()
  })
  window.addEventListener('resize', updateCardSize)
})

onUnmounted(() => {
  const mobileMain = document.querySelector('.mobile-main') as HTMLElement
  if (mobileMain) mobileMain.style.overflow = ''
  document.body.style.overflow = ''
  window.removeEventListener('keydown', handleKeydown)
  window.removeEventListener('resize', updateCardSize)
})
</script>

<style scoped>
.char-learn {
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  max-width: 600px;
  margin: 0 auto;
  padding: 6px 14px;
  background: #fafbfc;
  box-sizing: border-box;
}

/* 顶部栏 */
.top-bar {
  display: flex;
  flex-direction: column;
  gap: 6px;
  flex-shrink: 0;
  padding: 4px 0;
}
.grade-select {
  width: 100%;
  padding: 5px 8px; border-radius: 8px;
  border: 1.5px solid #d9d9d9; background: var(--bg-primary);
  font-size: 14px; color: var(--text-primary); font-weight: 500;
  outline: none; cursor: pointer;
}
.grade-select:focus { border-color: var(--color-primary); }
.stat-badges { display: flex; gap: 4px; align-items: center; }
.grade-label {
  font-size: 11px; font-weight: 600; color: var(--color-primary);
  padding: 2px 8px; border-radius: 8px; background: #f0f5ff;
  white-space: nowrap;
}
.stat-b {
  font-size: 11px; font-weight: 500;
  padding: 2px 6px; border-radius: 8px;
  white-space: nowrap;
}
.stat-b b { font-weight: 700; }
.stat-b.mastered { color: #67c23a; background: #f0f9eb; }
.stat-b.learning { color: #e6a23c; background: #fdf6ec; }
.stat-b.unknown { color: #f56c6c; background: #fef0f0; }

/* 主内容区 — flex 撑满，禁止溢出 */
.main-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  min-height: 0;
  overflow: visible;
  gap: 4px;
}

/* 卡片容器 */
.char-section {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

/* 田字格 — 正方形，自适应填充 */
.tian-grid {
  max-width: 100%;
  cursor: pointer;
  perspective: 1000px;
  flex-shrink: 0;
}
.tian-grid-inner {
  position: relative;
  width: 100%;
  height: 100%;
  transition: transform 0.5s;
  transform-style: preserve-3d;
}
.tian-grid-inner.flipped { transform: rotateY(180deg); }
.tian-front, .tian-back {
  position: absolute;
  width: 100%;
  height: 100%;
  backface-visibility: hidden;
  border: 4px solid #333;
  border-radius: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--bg-primary);
  overflow: hidden;
}
.tian-back {
  transform: rotateY(180deg);
  background: var(--bg-primary);
  align-items: stretch;
}
.tian-cross { position: absolute; width: 100%; height: 100%; pointer-events: none; }
.cross-h { position: absolute; top: 50%; left: 10%; right: 10%; height: 1px; background: #ddd; border-style: dashed; }
.cross-v { position: absolute; left: 50%; top: 10%; bottom: 10%; width: 1px; background: #ddd; border-style: dashed; }

.char-main {
  font-size: min(52vw, 230px);
  font-weight: bold;
  color: var(--text-primary);
  z-index: 1;
  transition: color 0.3s;
}
.char-main.status-mastered { color: #67c23a; }
.char-main.status-learning { color: #e6a23c; }
.char-main.status-unknown { color: #f56c6c; }

/* 背面 — 知识卡片风格 */
.card-content {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 100%;
  overflow: hidden;
}
.card-pinyin {
  text-align: center;
  font-size: 42px;
  font-weight: 700;
  color: #389e0d;
  background: #f6ffed;
  padding: 10px 0;
  border-bottom: 1px solid #e8f5e0;
  flex-shrink: 0;
}
.card-words {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  justify-content: center;
  padding: 10px 10px 6px;
  flex: 1;
  align-content: center;
}
.cw-tag {
  font-size: 28px;
  color: var(--text-primary);
  background: #f5f5f5;
  padding: 4px 14px;
  border-radius: 12px;
  font-weight: 500;
  white-space: nowrap;
}
.card-structure {
  display: flex;
  justify-content: center;
  gap: 20px;
  background: #f0f7ff;
  padding: 8px 10px;
  flex-shrink: 0;
}
.cs-item {
  font-size: 22px;
  color: #1d6fa5;
  font-weight: 500;
}
.card-sentence {
  background: #fff7e6;
  padding: 8px 12px;
  flex-shrink: 0;
}
.cs-label {
  font-size: 18px;
  color: #ad6800;
  font-weight: 600;
  display: block;
  margin-bottom: 2px;
}
.cs-text {
  font-size: 24px;
  color: #614700;
  line-height: 1.4;
}

/* 朗读按钮 — 独立一行 */
.speak-row {
  flex-shrink: 0;
  display: flex;
  justify-content: center;
}
.speak-btn {
  display: flex; align-items: center; gap: 8px;
  padding: 12px 36px; border-radius: 26px;
  border: none;
  background: linear-gradient(135deg, var(--color-primary), #66b1ff);
  font-size: 20px; color: #fff;
  cursor: pointer; transition: all 0.2s; font-weight: 600;
  box-shadow: 0 2px 8px rgba(64,158,255,0.3);
  touch-action: manipulation;
  -webkit-tap-highlight-color: transparent;
}
.speak-btn:hover:not(:disabled) { transform: scale(1.05); box-shadow: 0 4px 12px rgba(64,158,255,0.4); }
.speak-btn:active:not(:disabled) { transform: scale(0.97); }
.speak-btn:disabled { opacity: 0.5; cursor: not-allowed; }

/* 标记按钮 */
.mark-row {
  display: flex;
  gap: 10px;
  flex-shrink: 0;
}
.mark-btn {
  padding: 12px 24px; border-radius: 12px;
  border: 2px solid transparent;
  font-size: 18px; font-weight: 600;
  cursor: pointer; transition: all 0.2s;
  white-space: nowrap;
  touch-action: manipulation;
  -webkit-tap-highlight-color: transparent;
  min-height: 48px;
}
.mark-unknown { background: #fef0f0; color: #f56c6c; border-color: #fbc4c4; }
.mark-unknown:hover, .mark-unknown.active { background: #f56c6c; color: #fff; transform: scale(1.05); }
.mark-learning { background: #fdf6ec; color: #e6a23c; border-color: #f5dab1; }
.mark-learning:hover, .mark-learning.active { background: #e6a23c; color: #fff; transform: scale(1.05); }
.mark-mastered { background: #f0f9eb; color: #67c23a; border-color: #c2e7b0; }
.mark-mastered:hover, .mark-mastered.active { background: #67c23a; color: #fff; transform: scale(1.05); }

/* 空状态 */
.empty-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}
.empty-icon { font-size: 18px; font-weight: 700; color: var(--color-primary); margin-bottom: 12px; }
.empty-text { font-size: 16px; color: var(--text-tertiary); }

/* 底部导航 + 进度 */
.bottom-nav {
  flex-shrink: 0;
  margin-top: auto;
  padding: 4px 0 2px;
}
.prog-row {
  display: flex; align-items: center; gap: 8px;
  margin-bottom: 4px;
}
.prog-label { font-size: 12px; color: var(--text-secondary); white-space: nowrap; font-weight: 600; min-width: 48px; }
.prog-bar { flex: 1; height: 5px; background: #e8e8e8; border-radius: 3px; overflow: hidden; }
.prog-fill { height: 100%; background: linear-gradient(90deg, #67c23a, #85ce61); border-radius: 3px; transition: width 0.3s; }
.progress-actions { display: inline-flex; margin-right: 8px; }
.card-arrow {
  flex: 0 0 40px;
}
.nav-btn {
  display: inline-flex; align-items: center; justify-content: center; min-height: var(--touch-target);
  padding: 0 12px; border-radius: 8px;
  border: 1.5px solid var(--border-light); background: var(--bg-primary);
  font-size: 13px; color: var(--text-primary);
  cursor: pointer; transition: all 0.2s;
  touch-action: manipulation;
  -webkit-tap-highlight-color: transparent;
}
.nav-btn:hover:not(:disabled) { background: #f5f5f5; }
.nav-btn:disabled { opacity: 0.4; cursor: not-allowed; }
.nav-label { font-size: 12px; color: #bbb; }

/* 复习按钮行 */
.review-btn-row {
  display: flex;
  gap: 10px;
  flex-shrink: 0;
  justify-content: center;
  padding: 4px 0;
}
.review-btn {
  display: inline-flex; align-items: center; justify-content: center;
  min-height: var(--touch-target);
  padding: 0 20px;
  border-radius: 22px;
  border: none;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}
.review-yesterday {
  background: linear-gradient(135deg, #e6a23c, #f5dab1);
  color: #fff;
}
.review-today {
  background: linear-gradient(135deg, var(--color-primary), #66b1ff);
  color: #fff;
}
.review-btn:hover:not(:disabled) { transform: scale(1.05); }
.review-btn:disabled { opacity: 0.5; cursor: not-allowed; }

/* 复习模式遮罩 */
.review-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.85);
  z-index: 9999;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 20px;
}
.review-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 20px;
}
.review-close {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  border: none;
  background: rgba(255, 255, 255, 0.2);
  color: #fff;
  font-size: 18px;
  cursor: pointer;
  transition: all 0.2s;
}
.review-close:hover { background: rgba(255, 255, 255, 0.3); }
.review-title {
  font-size: 20px;
  font-weight: 700;
  color: #fff;
}
.review-progress {
  font-size: 14px;
  color: rgba(255, 255, 255, 0.7);
}

/* 复习翻转卡片 - 田字格风格 */
.review-tian {
  cursor: pointer;
  perspective: 1000px;
  flex-shrink: 0;
  margin-bottom: 8px;
}
.review-tian-inner {
  position: relative;
  width: 100%;
  height: 100%;
  transition: transform 0.5s;
  transform-style: preserve-3d;
}
.review-tian-inner.flipped { transform: rotateY(180deg); }
.review-tian-front, .review-tian-back {
  position: absolute;
  width: 100%;
  height: 100%;
  backface-visibility: hidden;
  border: 4px solid #555;
  border-radius: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--bg-primary);
  overflow: hidden;
}
.review-tian-back {
  transform: rotateY(180deg);
  background: var(--bg-primary);
  align-items: stretch;
}
.review-tian-cross { position: absolute; width: 100%; height: 100%; pointer-events: none; }
.rcross-h { position: absolute; top: 50%; left: 10%; right: 10%; height: 1px; background: #ddd; border-style: dashed; }
.rcross-v { position: absolute; left: 50%; top: 10%; bottom: 10%; width: 1px; background: #ddd; border-style: dashed; }
.review-char-main {
  font-size: min(45vw, 180px);
  font-weight: bold;
  color: var(--text-primary);
  z-index: 1;
}
/* 背面卡片内容 */
.rcard-content {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 100%;
  overflow: hidden;
}
.rcard-pinyin {
  text-align: center;
  font-size: 32px;
  font-weight: 700;
  color: #389e0d;
  background: #f6ffed;
  padding: 8px 0;
  border-bottom: 1px solid #e8f5e0;
  flex-shrink: 0;
}
.rcard-words {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  justify-content: center;
  padding: 8px;
  flex: 1;
  align-content: center;
}
.rcw-tag {
  font-size: 20px;
  color: var(--text-primary);
  background: #f5f5f5;
  padding: 3px 10px;
  border-radius: 10px;
  font-weight: 500;
}
.rcard-sentence {
  font-size: 16px;
  color: #614700;
  background: #fff7e6;
  padding: 8px 10px;
  line-height: 1.4;
  flex-shrink: 0;
}
.review-status-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
  max-width: 320px;
  margin-bottom: 8px;
  padding: 0 4px;
}
.rs-unknown { color: #f56c6c; font-weight: 600; font-size: 14px; }
.rs-learning { color: #e6a23c; font-weight: 600; font-size: 14px; }
.review-hint { color: rgba(255,255,255,0.5); font-size: 12px; }

/* 复习操作按钮 */
.review-actions {
  display: flex;
  gap: 16px;
  margin-bottom: 16px;
}
.ra-btn {
  padding: 14px 32px;
  border-radius: 12px;
  border: none;
  font-size: 18px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}
.ra-known {
  background: #67c23a;
  color: #fff;
}
.ra-unknown {
  background: #f56c6c;
  color: #fff;
}
.ra-btn:hover { transform: scale(1.05); }

/* 复习进度条 */
.review-progress-bar {
  width: 100%;
  max-width: 320px;
  height: 6px;
  background: rgba(255, 255, 255, 0.2);
  border-radius: 3px;
  overflow: hidden;
}
.rpb-fill {
  height: 100%;
  background: linear-gradient(90deg, #67c23a, #85ce61);
  border-radius: 3px;
  transition: width 0.3s;
}

/* 复习结果页 */
.review-result {
  text-align: center;
  color: #fff;
}
.rr-icon { font-size: 18px; font-weight: 700; color: var(--color-primary); margin-bottom: 8px; }
.rr-title {
  font-size: 24px;
  font-weight: 700;
  margin-bottom: 24px;
}
.rr-stats {
  display: flex;
  gap: 40px;
  justify-content: center;
  margin-bottom: 30px;
}
.rr-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}
.rr-num {
  font-size: 48px;
  font-weight: 700;
}
.rr-known { color: #67c23a; }
.rr-unknown { color: #f56c6c; }
.rr-label {
  font-size: 16px;
  color: rgba(255, 255, 255, 0.8);
}
.rr-btn {
  padding: 14px 40px;
  border-radius: 12px;
  border: none;
  background: var(--color-primary);
  color: #fff;
  font-size: 18px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}
.rr-btn:hover { transform: scale(1.05); background: #66b1ff; }

@media (max-width: 480px) {
  .char-main { font-size: min(56vw, 200px); }
  .cw-tag { font-size: 18px; padding: 3px 10px; }
  .card-pinyin { font-size: 28px; }
  .grade-select { font-size: 13px; max-width: 140px; }
  .stat-b { font-size: 10px; padding: 2px 4px; }
  .mark-btn { padding: 10px 20px; font-size: 16px; }
  .speak-btn { padding: 10px 32px; font-size: 18px; }
  .review-btn { padding: 6px 16px; font-size: 13px; }
  .review-char-main { font-size: min(50vw, 140px); }
  .review-tian { margin-bottom: 6px; }
  .ra-btn { padding: 12px 24px; font-size: 16px; }
  .rcard-pinyin { font-size: 24px; }
  .rcw-tag { font-size: 16px; }
}
</style>
