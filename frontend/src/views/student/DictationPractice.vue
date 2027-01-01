<template>
  <div class="dictation-practice">
    <!-- 顶部信息栏 -->
    <header class="top-bar">
      <div class="top-left">
        <div class="lesson-info">
          <div class="lesson-name">{{ kpName }}({{ currentIndex + 1 }}/{{ items.length }})</div>
          <div class="lesson-sub">{{ modeLabel }}</div>
        </div>
      </div>
      <div class="top-right">
        <button class="tool-btn" @click="showContent = !showContent" :title="showContent ? '隐藏内容' : '显示内容'">
          <el-icon><View /></el-icon>
        </button>
        <button class="tool-btn" @click="toggleHelp" title="帮助">
          <el-icon><QuestionFilled /></el-icon>
        </button>
      </div>
    </header>

    <!-- 控制区 -->
    <div class="controls">
      <div class="timer">
        <el-icon><Timer /></el-icon>
        <span>{{ formatTime(elapsed) }}</span>
      </div>
      <label class="toggle-control">
        <input type="checkbox" v-model="autoPlay" />
        <span>自动播放</span>
      </label>
    </div>

    <!-- 主内容区 -->
    <main class="main-area">
      <!-- 单词模式 -->
      <template v-if="mode === 'word'">
        <div class="word-mode">
          <!-- 中文提示 -->
          <div v-if="!showContent" class="meaning-hint">
            {{ currentItem?.meaning || '' }}
          </div>

          <!-- 提示信息 -->
          <div v-if="hint" class="hint-display">
            {{ hint }}
          </div>

          <!-- 输入区 -->
          <div class="input-area">
            <input
              ref="wordInput"
              v-model="currentAnswer"
              class="word-input"
              :class="{
                correct: submitted && currentItemResult?.is_correct,
                wrong: submitted && !currentItemResult?.is_correct,
              }"
              :placeholder="submitted ? '' : '输入听到的单词...'"
              :disabled="submitted"
              @keyup.enter="onEnter"
              autofocus
            />
          </div>

          <!-- 单词卡片（提交后显示） -->
          <div v-if="submitted && currentItem" class="word-card-result">
            <div class="wc-phonetic">{{ currentItem.phonetic || '' }}</div>
            <div class="wc-word" :class="currentItemResult?.is_correct ? 'correct' : 'wrong'">
              {{ currentItem.word }}
            </div>
            <div class="wc-meaning">{{ currentItem.meaning }}</div>
          </div>

          <!-- 反馈 -->
          <div v-if="submitted" class="feedback" :class="currentItemResult?.is_correct ? 'correct' : 'wrong'">
            <span class="feedback-icon">{{ currentItemResult?.is_correct ? '✓' : '✗' }}</span>
            <span class="feedback-text">
              {{ currentItemResult?.is_correct ? '正确！' : `正确答案：${currentItem?.word}` }}
            </span>
          </div>
        </div>
      </template>

      <!-- 句子模式 -->
      <template v-else>
        <div class="sentence-mode">
          <!-- 中文提示 -->
          <div v-if="!showContent" class="meaning-hint sentence-meaning">
            {{ currentItem?.meaning || '' }}
          </div>

          <!-- 提示信息 -->
          <div v-if="hint" class="hint-display">
            {{ hint }}
          </div>

          <!-- 逐词输入 -->
          <div class="sentence-input">
            <div
              v-for="(word, wi) in sentenceWords"
              :key="wi"
              class="word-slot"
              :class="{
                active: wi === activeWordIndex,
                correct: word.checked && word.userCorrect,
                wrong: word.checked && !word.userCorrect,
              }"
              @click="changeWordSlot(wi)"
            >
              <input
                v-model="word.userAnswer"
                class="slot-input"
                :disabled="submitted"
                :maxlength="word.target.length + 3"
                @keyup.enter="nextWordSlot"
                @keyup.space.prevent="nextWordSlot"
                @keyup.backspace="onBackspace"
                @keyup.arrow-right="nextWordSlot"
                @keyup.arrow-left="prevWordSlot"
              />
              <!-- 即时反馈标记 -->
              <span v-if="word.checked" class="word-check-mark" :class="word.userCorrect ? 'correct' : 'wrong'">
                {{ word.userCorrect ? '✓' : '✗' }}
              </span>
            </div>
          </div>

          <!-- 句子解析卡片（提交后显示） -->
          <div v-if="submitted && currentItem" class="sentence-analysis">
            <div class="sa-words">
              <div
                v-for="(w, wi) in getDisplayWords()"
                :key="wi"
                class="sa-word-card"
                :style="{ background: getPosColor(wi) }"
              >
                <div class="sa-phonetic">{{ w.phonetic || '' }}</div>
                <div class="sa-pos">{{ w.pos || getWordPos(wi) }}</div>
                <div class="sa-word">{{ getTargetWord(wi) }}</div>
                <div class="sa-meaning">{{ w.meaning_cn || '' }}</div>
              </div>
            </div>
            <div class="sa-chinese">{{ currentItem.meaning }}</div>
          </div>

          <!-- 反馈 -->
          <div v-if="submitted" class="feedback sentence-feedback" :class="currentItemResult?.is_correct ? 'correct' : 'wrong'">
            <span class="feedback-icon">{{ currentItemResult?.is_correct ? '✓' : '✗' }}</span>
            <span class="feedback-text">
              {{ currentItemResult?.is_correct
                ? '完全正确！'
                : `对了 ${currentItemResult?.word_correct_count || 0}/${currentItemResult?.word_total_count || 0} 个词`
              }}
            </span>
          </div>
        </div>
      </template>
    </main>

    <!-- 音频波形 -->
    <div class="waveform-area">
      <div class="waveform-bars">
        <span
          v-for="i in 60"
          :key="i"
          class="wave-bar"
          :class="{ active: isPlaying }"
          :style="{ animationDelay: `${(i % 8) * 0.08}s`, height: isPlaying ? undefined : `${3 + Math.sin(i * 0.5) * 2}px` }"
        ></span>
      </div>
      <div class="progress-track">
        <div class="progress-fill" :style="{ width: progressPercent + '%' }"></div>
      </div>
    </div>

    <!-- 底部工具栏（单行快捷键） -->
    <footer class="bottom-toolbar">
      <button class="tb-btn" @click="prevItem" :disabled="currentIndex === 0">
        <span class="tb-icon">‹</span> 上一题
      </button>
      <button class="tb-btn" @click="jumpSlot">
        <span class="tb-shortcut">空格 / ←→</span> 跳格
      </button>
      <button class="tb-btn" @click="playAudio">
        <span class="tb-shortcut">Ctrl A</span> 朗读
      </button>
      <button class="tb-btn" @click="markMastered">
        <span class="tb-shortcut">Ctrl M</span> 掌握
      </button>
      <button class="tb-btn" @click="markUnfamiliar">
        <span class="tb-shortcut">Ctrl Q</span> 不熟悉
      </button>
      <button v-if="!submitted" class="tb-btn" @click="submitAnswer">
        <span class="tb-shortcut">空格</span> 提交
      </button>
      <button v-else class="tb-btn" @click="nextItem">
        <span class="tb-shortcut">空格</span> 下一题
      </button>
      <button class="tb-btn" @click="showAnswer">
        <span class="tb-shortcut">↓↑</span> 答案
      </button>
      <button class="tb-btn" @click="skipItem">
        <span class="tb-shortcut">Shift ←→</span> 切题
      </button>
      <button class="tb-btn" @click="nextItem" :disabled="currentIndex >= items.length - 1">
        下一题 <span class="tb-icon">›</span>
      </button>
    </footer>

    <!-- 帮助弹窗 -->
    <div v-if="showHelp" class="help-overlay" @click.self="showHelp = false">
      <div class="help-dialog">
        <h3>快捷键</h3>
        <div class="help-list">
          <div class="help-item"><kbd>空格</kbd><span>提交答案 / 下一题</span></div>
          <div class="help-item"><kbd>空格 / ←→</kbd><span>跳格（句子模式）</span></div>
          <div class="help-item"><kbd>Ctrl A</kbd><span>朗读当前项</span></div>
          <div class="help-item"><kbd>Ctrl M</kbd><span>标记掌握</span></div>
          <div class="help-item"><kbd>Ctrl Q</kbd><span>标记不熟悉</span></div>
          <div class="help-item"><kbd>↓↑</kbd><span>显示答案</span></div>
          <div class="help-item"><kbd>Shift ←→</kbd><span>切题（跳过）</span></div>
          <div class="help-item"><kbd>Esc</kbd><span>退出听写</span></div>
        </div>
        <button class="help-close" @click="showHelp = false">知道了</button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Timer, View, QuestionFilled } from '@element-plus/icons-vue'
import { getDictationSession, submitDictation, type DictationPracticeItem } from '@/api/dictation'
import { fetchTTS } from '@/api/speech'
import { useAnswerFeedback } from '@/composables/useAnswerFeedback'
import { registerPageBack, unregisterPageBack } from '@/composables/usePageBack'

const route = useRoute()
const router = useRouter()
const sessionId = route.query.sessionId as string

// 状态
const items = ref<DictationPracticeItem[]>([])
const mode = ref<'word' | 'sentence'>('word')
const kpName = ref('')
const currentIndex = ref(0)
const currentAnswer = ref('')
const submitted = ref(false)
const showContent = ref(false)
const showHelp = ref(false)
const autoPlay = ref(true)
const elapsed = ref(0)
const isPlaying = ref(false)
const progressPercent = ref(0)
const hint = ref('')  // 提示信息

// 句子模式状态
const sentenceWords = ref<Array<{ target: string; userAnswer: string; userCorrect: boolean; checked: boolean }>>([])
const activeWordIndex = ref(0)
const wordInput = ref<HTMLInputElement>()

// 音频
let audioEl: HTMLAudioElement | null = null
let ttsUrlMap = new Map<number, string>()
let timerInterval: ReturnType<typeof setInterval> | null = null

const currentItem = computed(() => items.value[currentIndex.value] || null)
const fb = useAnswerFeedback()
const currentItemResult = computed(() => {
  const item = currentItem.value
  if (!item) return null
  return {
    is_correct: (item as any)._is_correct ?? 0,
    word_correct_count: (item as any)._word_correct_count ?? 0,
    word_total_count: (item as any)._word_total_count ?? 0,
  }
})

const modeLabel = computed(() => mode.value === 'word' ? '单词听写' : '句子听写')

// 计时器
function startTimer() {
  timerInterval = setInterval(() => { elapsed.value++ }, 1000)
}
function stopTimer() {
  if (timerInterval) { clearInterval(timerInterval); timerInterval = null }
}
function formatTime(s: number) {
  const m = Math.floor(s / 60)
  const sec = s % 60
  return `${String(m).padStart(2, '0')}:${String(sec).padStart(2, '0')}`
}

// TTS 播放：仅使用服务端 NLS TTS
async function playAudio() {
  const item = currentItem.value
  if (!item) return

  let text = ''
  if (mode.value === 'word') {
    text = item.word || ''
  } else {
    text = item.text || ''
  }
  if (!text) return

  isPlaying.value = true
  progressPercent.value = 0

  try {
    let url = ttsUrlMap.get(currentIndex.value)
    if (!url) {
      url = await fetchTTS(text, 'en_word')
      ttsUrlMap.set(currentIndex.value, url)
    }

    if (audioEl) { audioEl.pause() }
    audioEl = new Audio(url)
    audioEl.onended = () => { isPlaying.value = false; progressPercent.value = 100 }
    audioEl.ontimeupdate = () => {
      if (audioEl && audioEl.duration) {
        progressPercent.value = (audioEl.currentTime / audioEl.duration) * 100
      }
    }
    audioEl.onerror = () => { isPlaying.value = false }
    await audioEl.play()
  } catch {
    isPlaying.value = false
  }
}

// 显示答案（Ctrl+↓↑）
function showAnswer() {
  if (mode.value === 'word') {
    hint.value = currentItem.value?.word || ''
  } else {
    hint.value = currentItem.value?.text || ''
  }
  setTimeout(() => { hint.value = '' }, 2000)
}

// 跳格（空格 / ←→）
function jumpSlot() {
  if (mode.value === 'sentence') {
    nextWordSlot()
  } else {
    playAudio()
  }
}

// 标记掌握
function markMastered() {
  const item = currentItem.value
  if (!item) return
  ;(item as any)._mastery = 'mastered'
  // 自动进入下一题
  setTimeout(() => {
    if (currentIndex.value < items.value.length - 1) {
      nextItem()
    } else {
      finishDictation()
    }
  }, 300)
}

// 标记不熟悉
function markUnfamiliar() {
  const item = currentItem.value
  if (!item) return
  ;(item as any)._mastery = 'unfamiliar'
  // 自动进入下一题
  setTimeout(() => {
    if (currentIndex.value < items.value.length - 1) {
      nextItem()
    } else {
      finishDictation()
    }
  }, 300)
}

// 检查当前单词是否正确（句子模式切换时调用）
function checkCurrentWord() {
  if (mode.value !== 'sentence') return
  const word = sentenceWords.value[activeWordIndex.value]
  if (!word || word.checked || !word.userAnswer.trim()) return

  const correct = word.target.toLowerCase().replace(/[.,!?;:"']/g, '')
  const answer = word.userAnswer.trim().toLowerCase().replace(/[.,!?;:"']/g, '')
  word.userCorrect = correct === answer
  word.checked = true
}

// 回车键处理：未提交时提交，已提交时进入下一题
function onEnter() {
  if (submitted.value) {
    nextItem()
  } else {
    submitAnswer()
  }
}

// 提交当前答案
function submitAnswer() {
  if (submitted.value) return
  const item = currentItem.value
  if (!item) return

  let answer = ''
  if (mode.value === 'word') {
    answer = currentAnswer.value.trim()
  } else {
    answer = sentenceWords.value.map(w => w.userAnswer.trim()).join(' ')
  }

  if (!answer) return

  submitted.value = true

  // 本地判分
  let allCorrect = false
  if (mode.value === 'word') {
    const correct = item.word || ''
    allCorrect = correct.toLowerCase() === answer.toLowerCase()
    ;(item as any)._is_correct = allCorrect ? 1 : 0
    ;(item as any)._student_answer = answer
  } else {
    const correctWords = (item.text || '').trim().split(' ')
    const userWords = answer.split(' ')
    let correctCount = 0
    const wordResults = correctWords.map((cw, i) => {
      const sw = (userWords[i] || '').toLowerCase().replace(/[.,!?;:"']/g, '')
      const isCorrect = cw.toLowerCase().replace(/[.,!?;:"']/g, '') === sw && sw !== ''
      if (isCorrect) correctCount++
      sentenceWords.value[i].userCorrect = isCorrect
      return { word: cw, student_answer: userWords[i] || '', is_correct: isCorrect ? 1 : 0 }
    })
    allCorrect = correctCount === correctWords.length && userWords.length === correctWords.length
    ;(item as any)._is_correct = allCorrect ? 1 : 0
    ;(item as any)._student_answer = answer
    ;(item as any)._word_results = wordResults
    ;(item as any)._word_correct_count = correctCount
    ;(item as any)._word_total_count = correctWords.length
  }

  // 即时反馈：此页原本已有绿红样式，补上音效、抖动/迸星与鼓励
  fb.judge(allCorrect, { anchor: wordInput.value || null })

  // 自动进入下一题（延迟）
  setTimeout(() => {
    if (currentIndex.value < items.value.length - 1) {
      nextItem()
    } else {
      finishDictation()
    }
  }, 1500)
}

function nextItem() {
  if (currentIndex.value >= items.value.length - 1) {
    finishDictation()
    return
  }
  currentIndex.value++
  resetCurrent()
}

function prevItem() {
  if (currentIndex.value > 0) {
    currentIndex.value--
    resetCurrent()
  }
}

function skipItem() {
  if (currentIndex.value < items.value.length - 1) {
    nextItem()
  } else {
    finishDictation()
  }
}

function resetCurrent() {
  submitted.value = false
  currentAnswer.value = ''
  progressPercent.value = 0
  const item = currentItem.value
  if (item && mode.value === 'sentence') {
    // 优先使用后端返回的 words 数组（已清理标点），否则才用 text 分割
    if (item.words && item.words.length > 0) {
      sentenceWords.value = item.words.map(w => ({
        target: w.word || '',
        userAnswer: '',
        userCorrect: false,
        checked: false
      }))
    } else {
      const words = (item.text || '').trim().split(/\s+/)
      sentenceWords.value = words.map(w => ({ target: w, userAnswer: '', userCorrect: false, checked: false }))
    }
    activeWordIndex.value = 0
  }
  nextTick(() => {
    wordInput.value?.focus()
    if (autoPlay.value) playAudio()
  })
}

// 句子模式导航
function nextWordSlot() {
  // 先检查当前单词
  checkCurrentWord()
  if (activeWordIndex.value < sentenceWords.value.length - 1) {
    activeWordIndex.value++
  }
}
function prevWordSlot() {
  const word = sentenceWords.value[activeWordIndex.value]
  if (word && word.userAnswer === '' && activeWordIndex.value > 0) {
    activeWordIndex.value--
  }
}

// 切换单词槽（点击时）
function changeWordSlot(wi: number) {
  // 先检查当前单词
  checkCurrentWord()
  activeWordIndex.value = wi
  // 自动播放新单词的发音
  const word = sentenceWords.value[wi]
  if (word) {
    isPlaying.value = true
    const cacheKey = currentIndex.value * 1000 + wi
    ttsUrlMap.get(cacheKey)
      ? playCached(cacheKey)
      : fetchTTS(word.target, 'en_word').then(url => { ttsUrlMap.set(cacheKey, url); playCached(cacheKey) })
  }
}

async function playCached(cacheKey: number) {
  const url = ttsUrlMap.get(cacheKey)
  if (!url) return
  if (audioEl) { audioEl.pause() }
  audioEl = new Audio(url)
  audioEl.onended = () => { isPlaying.value = false }
  audioEl.onerror = () => { isPlaying.value = false }
  await audioEl.play()
}

// 退格键处理
function onBackspace() {
  const word = sentenceWords.value[activeWordIndex.value]
  // 如果当前词为空且不是第一个词，跳到上一个词
  if (word && word.userAnswer === '' && activeWordIndex.value > 0) {
    activeWordIndex.value--
  }
}

// 完成听写
async function finishDictation() {
  stopTimer()
  const answers = items.value.map((item, idx) => ({
    item_index: idx,
    student_answer: (item as any)._student_answer || '',
    hint_used: false,
  }))

  try {
    await submitDictation(sessionId, answers, elapsed.value)
    router.push({
      path: '/student/english/dictation/result',
      query: { sessionId },
    })
  } catch (err) {
    console.error('提交听写失败:', err)
  }
}

function goBack() {
  if (confirm('确定要退出听写吗？当前进度将不会保存。')) {
    stopTimer()
    router.push('/student/english/dictation')
  }
}

// 接管全局顶栏/物理返回键：走带确认弹窗的退出逻辑，防误触丢失听写进度
function handleBack(): boolean {
  goBack()
  return true
}

function toggleHelp() {
  showHelp.value = !showHelp.value
}

// 句子模式辅助
function getDisplayWords(): Array<{ phonetic?: string; pos?: string; meaning_cn?: string }> {
  const item = currentItem.value
  if (!item) return []
  if (item.words && item.words.length > 0) return item.words
  return sentenceWords.value as any
}

function getTargetWord(index: number): string {
  const item = currentItem.value
  if (!item) return ''
  if (item.words && item.words[index]) return item.words[index].word
  const words = (item.text || '').trim().split(/\s+/)
  return words[index] || ''
}

function getWordPos(index: number): string {
  const positions = ['主语', '谓语', '宾语', '定语', '状语', '补语']
  return positions[index % positions.length]
}

function getPosColor(index: number): string {
  const colors = [
    'rgba(220, 53, 69, 0.2)',   // 红色 - 代词/主语
    'rgba(111, 66, 193, 0.2)',  // 紫色 - 动词/谓语
    'rgba(23, 162, 184, 0.2)',  // 蓝色 - 名词/宾语
    'rgba(40, 167, 69, 0.2)',   // 绿色 - 形容词
    'rgba(255, 193, 7, 0.2)',   // 黄色 - 副词
    'rgba(108, 117, 125, 0.2)', // 灰色 - 其他
  ]
  return colors[index % colors.length]
}

// 键盘快捷键
function handleKeydown(e: KeyboardEvent) {
  if (showHelp.value) {
    if (e.key === 'Escape') showHelp.value = false
    return
  }
  // Ctrl+A: 朗读
  if (e.ctrlKey && e.key === 'a') {
    e.preventDefault()
    playAudio()
    return
  }
  // Ctrl+M: 掌握
  if (e.ctrlKey && e.key === 'm') {
    e.preventDefault()
    markMastered()
    return
  }
  // Ctrl+Q: 不熟悉
  if (e.ctrlKey && e.key === 'q') {
    e.preventDefault()
    markUnfamiliar()
    return
  }
  // Shift+←→: 切题（跳过）
  if (e.shiftKey && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) {
    e.preventDefault()
    skipItem()
    return
  }
  // ↓↑: 显示答案
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    // 只在非输入状态下响应
    const tag = (e.target as HTMLElement).tagName
    if (tag !== 'INPUT' && tag !== 'TEXTAREA') {
      e.preventDefault()
      showAnswer()
    }
    return
  }
  // 空格: 提交或下一题（仅在非输入状态）
  if (e.key === ' ') {
    const tag = (e.target as HTMLElement).tagName
    if (tag !== 'INPUT' && tag !== 'TEXTAREA') {
      e.preventDefault()
      if (submitted.value) {
        nextItem()
      } else {
        submitAnswer()
      }
      return
    }
  }
  // Escape: 退出
  if (e.key === 'Escape') {
    goBack()
  }
}

// 初始化
onMounted(async () => {
  if (!sessionId) {
    router.push('/student/english/dictation')
    return
  }

  try {
    const data = await getDictationSession(sessionId)
    mode.value = data.mode
    items.value = data.items || []
    kpName.value = data.knowledge_points?.[0]?.name || '听写练习'

    if (mode.value === 'sentence' && items.value.length > 0) {
      const first = items.value[0]
      // 优先使用后端返回的 words 数组
      if (first.words && first.words.length > 0) {
        sentenceWords.value = first.words.map(w => ({
          target: w.word || '',
          userAnswer: '',
          userCorrect: false,
          checked: false
        }))
      } else {
        const words = (first.text || '').trim().split(/\s+/)
        sentenceWords.value = words.map(w => ({ target: w, userAnswer: '', userCorrect: false, checked: false }))
      }
    }

    startTimer()
    nextTick(() => {
      wordInput.value?.focus()
      if (autoPlay.value) playAudio()
    })
  } catch (err) {
    console.error('加载听写会话失败:', err)
    router.push('/student/english/dictation')
  }

  document.addEventListener('keydown', handleKeydown)
  registerPageBack(handleBack)
})

onUnmounted(() => {
  stopTimer()
  document.removeEventListener('keydown', handleKeydown)
  unregisterPageBack(handleBack)
  if (audioEl) { audioEl.pause(); if (audioEl.src) URL.revokeObjectURL(audioEl.src) }
  ttsUrlMap.forEach(url => URL.revokeObjectURL(url))
  if ('speechSynthesis' in window) window.speechSynthesis.cancel()  // 保留以防之前使用过
})
</script>

<style scoped>
/* ===== 哇学社风格深色主题 ===== */
.dictation-practice {
  position: fixed;
  top: 0; left: 0; right: 0; bottom: 0;
  background: #0a0a12;
  color: #e0e0e0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}

/* 顶部栏 */
.top-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;
  background: rgba(20, 20, 35, 0.95);
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
  flex-shrink: 0;
}

.top-left {
  display: flex;
  align-items: center;
  gap: 10px;
}

.lesson-name {
  font-size: 15px;
  font-weight: 600;
  color: #c4b5fd;
}

.lesson-sub {
  font-size: 12px;
  color: #666;
}

.top-right {
  display: flex;
  gap: 6px;
}

.tool-btn {
  background: rgba(255,255,255,0.06);
  border: none;
  color: #999;
  cursor: pointer;
  padding: 8px;
  border-radius: 8px;
  display: flex;
  align-items: center;
}
.tool-btn:hover { background: rgba(255,255,255,0.12); color: #fff; }

/* 控制区 */
.controls {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 8px 16px;
  flex-shrink: 0;
}

.timer {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  color: #888;
  font-variant-numeric: tabular-nums;
}

.toggle-control {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: #888;
  cursor: pointer;
}
.toggle-control input { accent-color: #7c3aed; }

/* 主内容区 */
.main-area {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  min-height: 0;
  overflow-y: auto;
}

/* 单词模式 */
.word-mode {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 20px;
  width: 100%;
  max-width: 500px;
}

.meaning-hint {
  font-size: 22px;
  color: #ccc;
  text-align: center;
  padding: 12px 24px;
  background: rgba(255,255,255,0.04);
  border-radius: 12px;
}

.sentence-meaning {
  font-size: 18px;
}

.input-area {
  width: 100%;
}

.word-input {
  width: 100%;
  padding: 16px 20px;
  font-size: 28px;
  font-weight: 600;
  text-align: center;
  background: rgba(255,255,255,0.06);
  border: 2px solid rgba(255,255,255,0.1);
  border-radius: 16px;
  color: #fff;
  outline: none;
  transition: border-color 0.3s, background 0.3s;
  letter-spacing: 2px;
}

.word-input:focus {
  border-color: #7c3aed;
  background: rgba(124, 58, 237, 0.08);
}

.word-input.correct {
  border-color: #22c55e;
  background: rgba(34, 197, 94, 0.1);
  color: #22c55e;
}

.word-input.wrong {
  border-color: #ef4444;
  background: rgba(239, 68, 68, 0.1);
  color: #ef4444;
}

/* 单词卡片结果 */
.word-card-result {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 16px 24px;
  background: rgba(255,255,255,0.04);
  border-radius: 16px;
  animation: fadeIn 0.3s ease;
}

.wc-phonetic {
  font-size: 14px;
  color: #888;
}

.wc-word {
  font-size: 32px;
  font-weight: 700;
  color: #fff;
}

.wc-word.correct { color: #22c55e; }
.wc-word.wrong { color: #ef4444; }

.wc-meaning {
  font-size: 16px;
  color: #aaa;
}

/* 反馈 */
.feedback {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 20px;
  border-radius: 12px;
  font-size: 15px;
  font-weight: 500;
  animation: fadeIn 0.3s ease;
}

.feedback.correct {
  background: rgba(34, 197, 94, 0.15);
  color: #22c55e;
}

.feedback.wrong {
  background: rgba(239, 68, 68, 0.15);
  color: #ef4444;
}

.feedback-icon {
  font-size: 20px;
  font-weight: 700;
}

/* 句子模式 */
.sentence-mode {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 20px;
  width: 100%;
  max-width: 600px;
}

.sentence-input {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: center;
  padding: 16px;
}

.word-slot {
  border-bottom: 3px solid rgba(255,255,255,0.15);
  transition: border-color 0.2s;
}

.word-slot.active {
  border-bottom-color: #7c3aed;
}

.word-slot.correct {
  border-bottom-color: #22c55e;
}

.word-slot.wrong {
  border-bottom-color: #ef4444;
}

.slot-input {
  width: 80px;
  padding: 8px 4px;
  font-size: 20px;
  font-weight: 500;
  text-align: center;
  background: transparent;
  border: none;
  color: #fff;
  outline: none;
}

.slot-input:focus {
  background: rgba(124, 58, 237, 0.1);
  border-radius: 6px;
}

.slot-input:disabled {
  color: #888;
}

/* 句子解析 */
.sentence-analysis {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  animation: fadeIn 0.4s ease;
}

.sa-words {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: center;
}

.sa-word-card {
  padding: 10px 14px;
  border-radius: 12px;
  text-align: center;
  min-width: 60px;
  backdrop-filter: blur(10px);
}

.sa-phonetic {
  font-size: 11px;
  color: #999;
}

.sa-pos {
  font-size: 10px;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(255,255,255,0.1);
  color: #ccc;
  display: inline-block;
  margin: 2px 0;
}

.sa-word {
  font-size: 20px;
  font-weight: 700;
  color: #fff;
  margin: 2px 0;
}

.sa-meaning {
  font-size: 12px;
  color: #aaa;
}

.sa-chinese {
  font-size: 16px;
  color: #ccc;
}

.sentence-feedback {
  margin-top: 8px;
}

/* 波形区 */
.waveform-area {
  padding: 0 24px 6px;
  flex-shrink: 0;
}

.waveform-bars {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 2px;
  height: 24px;
}

.wave-bar {
  width: 3px;
  min-height: 3px;
  background: #3b82f6;
  border-radius: 2px;
  opacity: 0.35;
  transition: height 0.15s ease, opacity 0.15s ease;
}

.wave-bar.active {
  opacity: 0.9;
  animation: waveAnim 0.6s ease-in-out infinite alternate;
}

@keyframes waveAnim {
  0% { height: 3px; }
  100% { height: 22px; }
}

/* 进度条 */
.progress-track {
  height: 4px;
  background: rgba(255,255,255,0.08);
  border-radius: 2px;
  margin-top: 6px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #7c3aed, #6366f1, #3b82f6);
  border-radius: 2px;
  transition: width 0.3s ease;
}

/* 底部工具栏（单行快捷键风格） */
.bottom-toolbar {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  padding: 8px 12px;
  background: rgba(20, 20, 35, 0.98);
  border-top: 1px solid rgba(255,255,255,0.06);
  flex-shrink: 0;
  flex-wrap: wrap;
}

.tb-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 6px 12px;
  border-radius: 6px;
  border: 1px solid rgba(255,255,255,0.08);
  background: rgba(255,255,255,0.03);
  color: #ccc;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.15s;
  white-space: nowrap;
}

.tb-btn:hover:not(:disabled) {
  background: rgba(255,255,255,0.08);
  color: #fff;
  border-color: rgba(255,255,255,0.15);
}

.tb-btn:active:not(:disabled) {
  background: rgba(124, 58, 237, 0.2);
  border-color: rgba(124, 58, 237, 0.4);
}

.tb-btn:disabled {
  opacity: 0.3;
  cursor: not-allowed;
}

/* 快捷键标签 */
.tb-shortcut {
  font-size: 11px;
  color: #888;
  background: rgba(255,255,255,0.06);
  padding: 1px 5px;
  border-radius: 3px;
  font-family: 'SF Mono', 'Menlo', monospace;
}

/* 箭头图标 */
.tb-icon {
  font-size: 18px;
  font-weight: 300;
  color: #aaa;
}

/* 帮助弹窗 */
.help-overlay {
  position: fixed;
  top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(0,0,0,0.7);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 100;
}

.help-dialog {
  background: #1a1a2e;
  border-radius: 16px;
  padding: 24px;
  max-width: 400px;
  width: 90%;
}

.help-dialog h3 {
  margin: 0 0 16px;
  color: #fff;
  font-size: 18px;
}

.help-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.help-item {
  display: flex;
  align-items: center;
  gap: 12px;
}

.help-item kbd {
  padding: 3px 8px;
  background: rgba(255,255,255,0.1);
  border-radius: 4px;
  font-size: 12px;
  color: #ccc;
  min-width: 60px;
  text-align: center;
}

.help-item span {
  font-size: 14px;
  color: #aaa;
}

.help-close {
  margin-top: 16px;
  width: 100%;
  padding: 10px;
  border-radius: 8px;
  border: none;
  background: #7c3aed;
  color: #fff;
  font-size: 14px;
  cursor: pointer;
}

/* 提示信息 - 显示完整单词 */
.hint-display {
  padding: 12px 24px;
  background: rgba(124, 58, 237, 0.2);
  border: 2px solid rgba(124, 58, 237, 0.5);
  border-radius: 12px;
  color: #c4b5fd;
  font-size: 24px;
  font-weight: 700;
  text-align: center;
  letter-spacing: 2px;
  animation: hintFlash 1s ease;
}

@keyframes hintFlash {
  0% { opacity: 0; transform: scale(0.9); }
  20% { opacity: 1; transform: scale(1); }
  80% { opacity: 1; transform: scale(1); }
  100% { opacity: 0; transform: scale(0.95); }
}

/* 单词检查标记 */
.word-check-mark {
  position: absolute;
  bottom: -18px;
  left: 50%;
  transform: translateX(-50%);
  font-size: 14px;
  font-weight: 700;
}

.word-check-mark.correct {
  color: #22c55e;
}

.word-check-mark.wrong {
  color: #ef4444;
}

.word-slot {
  position: relative;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}

@media (max-width: 480px) {
  .word-input { font-size: 22px; padding: 12px 16px; }
  .wc-word { font-size: 26px; }
  .meaning-hint { font-size: 18px; }
  .slot-input { width: 60px; font-size: 16px; }
  .bottom-toolbar { gap: 3px; padding: 6px 8px; }
  .tb-btn { padding: 5px 8px; font-size: 12px; }
  .tb-shortcut { font-size: 10px; padding: 1px 3px; }
}
</style>
