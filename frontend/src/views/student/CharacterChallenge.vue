<template>
  <div class="challenge-page" :class="{ 'pinyin-playing': phase === 'pinyin-quiz' }" v-loading="loading" element-loading-text="加载中…">
    <!-- ============ 模式选择 ============ -->
    <div v-if="phase === 'select'" class="select-card">
      <div class="select-icon">关</div>
      <h2 class="select-title">识字闯关</h2>
      <p v-if="selectedIds.length" class="select-desc">本轮从你选的 {{ selectedIds.length }} 个生字出题</p>
      <p v-else class="select-desc">选择一种闯关方式（从生字本出题）</p>

      <div class="mode-list" role="radiogroup" aria-label="闯关方式">
        <div class="mode-card" :class="{ active: mode === 'reading' }" role="radio" :aria-checked="mode === 'reading'" tabindex="0"
          @click="mode = 'reading'" @keydown.enter.prevent="mode = 'reading'" @keydown.space.prevent="mode = 'reading'">
          <div class="mode-icon">读</div>
          <div class="mode-info">
            <div class="mode-label">跟读闯关</div>
            <div class="mode-desc">看字读词读句，语音评测</div>
          </div>
        </div>
        <div class="mode-card" :class="{ active: mode === 'pinyin' }" role="radio" :aria-checked="mode === 'pinyin'" tabindex="0"
          @click="mode = 'pinyin'" @keydown.enter.prevent="mode = 'pinyin'" @keydown.space.prevent="mode = 'pinyin'">
          <div class="mode-icon">拼</div>
          <div class="mode-info">
            <div class="mode-label">拼音闯关</div>
            <div class="mode-desc">看汉字，选正确拼音</div>
          </div>
        </div>
      </div>

      <!-- 设置 -->
      <div v-if="!selectedIds.length && !bookLoading" class="settings">
        <div class="setting-item">
          <label>{{ mode === 'pinyin' ? '年级范围（待复习生字）' : '年级范围（生字本）' }}</label>
          <div v-if="bookGrades.length" class="grade-options" role="radiogroup" aria-label="年级范围">
            <div v-if="bookGrades.length > 1" class="grade-option" :class="{ selected: selectedGrade === '' }" role="radio" :aria-checked="selectedGrade === ''" tabindex="0"
              @click="selectedGrade = ''" @keydown.enter.prevent="selectedGrade = ''" @keydown.space.prevent="selectedGrade = ''">全部 ({{ bookTotal }}字)</div>
            <div v-for="g in bookGrades" :key="`${g.grade}-${g.semester}`" class="grade-option"
              :class="{ selected: selectedGrade === `${g.grade}-${g.semester}` }" role="radio" :aria-checked="selectedGrade === `${g.grade}-${g.semester}`" tabindex="0"
              @click="selectedGrade = `${g.grade}-${g.semester}`" @keydown.enter.prevent="selectedGrade = `${g.grade}-${g.semester}`" @keydown.space.prevent="selectedGrade = `${g.grade}-${g.semester}`"
            >{{ gradeLabel(g) }}</div>
          </div>
          <div v-else class="book-empty">
            <span>{{ mode === 'pinyin' ? '生字本里没有待复习的生字' : '生字本里还没有生字' }}</span>
            <button class="book-empty-btn" @click="goLearn">去识字学习</button>
          </div>
        </div>
        <div v-if="bookGrades.length" class="setting-item">
          <label>{{ mode === 'reading' ? '闯关字数' : '题目数量' }}</label>
          <div class="count-options" role="radiogroup" aria-label="数量">
            <div v-for="n in [5, 10, 15, 20]" :key="n" class="count-option"
              :class="{ selected: (mode === 'reading' ? charLimit : pinyinCount) === n }"
              role="radio" :aria-checked="(mode === 'reading' ? charLimit : pinyinCount) === n" tabindex="0"
              @click="mode === 'reading' ? charLimit = n : pinyinCount = n"
              @keydown.enter.prevent="mode === 'reading' ? charLimit = n : pinyinCount = n"
              @keydown.space.prevent="mode === 'reading' ? charLimit = n : pinyinCount = n"
            >{{ n }}{{ mode === 'reading' ? '字' : '题' }}</div>
          </div>
          <p v-if="fewerThanChosen" class="count-hint">
            本轮可练 {{ selectedGradeTotal }}{{ mode === 'reading' ? '字' : '题' }}
          </p>
        </div>
      </div>

      <button class="start-btn" @click="startChallenge" :disabled="loading || (!selectedIds.length && !bookGrades.length)">开始闯关</button>
    </div>

    <!-- ============ 跟读闯关 ============ -->
    <template v-if="mode === 'reading'">
      <!-- 闯关阶段标题 -->
      <div v-if="phase === 'playing' || phase === 'done'" class="phase-header">
        <span class="phase-icon">关</span>
        <span class="phase-title">识字闯关</span>
      </div>
      <div v-if="!loading && currentChar && phase === 'playing'" class="reading-one-screen">
        <!-- 顶部进度 -->
        <div class="r-progress">
          <span>{{ currentIndex + 1 }}/{{ characters.length }}</span>
          <div class="r-bar"><div class="r-fill" :style="{ width: progressPercent + '%' }"></div></div>
          <span class="r-stars">{{ '★'.repeat(completedCount) }}{{ '☆'.repeat(characters.length - completedCount) }}</span>
        </div>

        <!-- 大字 + 拼音 -->
        <div class="r-char-area">
          <div class="r-char">{{ currentChar.character }}</div>
          <div class="r-pinyin">{{ currentChar.pinyin }}</div>
        </div>

        <!-- 词语 + 句子 -->
        <div class="r-words-sentence">
          <div class="r-words">
            <span v-for="(w, i) in currentChar.words" :key="i" class="r-word">{{ w }}</span>
          </div>
          <div class="r-sentence" v-if="currentChar.example_sentence">{{ currentChar.example_sentence }}</div>
        </div>

        <!-- 控制按钮 -->
        <div class="r-controls">
          <button class="r-btn listen" @click="playAll" :disabled="playing">
            {{ playing ? '播放中…' : '听一遍' }}
          </button>
          <button class="r-btn record" :class="{ recording: isRecording, disabled: !asrAvailable }"
            @click="toggleRecordAll" :disabled="playing">
            {{ isRecording ? '停止' : '我来读' }}
          </button>
        </div>

        <!-- 结果 + 转写对照 -->
        <div v-if="overallResult" class="r-result" :class="overallResult.passed ? 'pass' : 'retry'">
          <div class="r-result-icon">{{ overallResult.passed ? '通过' : '继续加油' }}</div>
          <div class="r-result-text">{{ overallResult.feedback }}</div>
          <div v-if="overallResult.recognized" class="r-compare">
            <div class="r-compare-row"><span class="r-compare-label">原文</span><span class="r-compare-val">{{ expectedText }}</span></div>
            <div class="r-compare-row"><span class="r-compare-label">听到</span><span class="r-compare-val recognized">{{ overallResult.recognized }}</span></div>
          </div>
        </div>

        <!-- 操作 -->
        <div class="r-actions">
          <button v-if="overallResult?.passed" class="action-primary" @click="nextChar">
            {{ isLast ? '完成闯关' : '下一个 →' }}
          </button>
          <button v-else-if="overallResult && !overallResult.passed" class="action-retry" @click="retryChar">再读一次</button>
          <button v-else class="action-skip" @click="skipChar">跳过</button>
        </div>
      </div>

      <!-- 跟读完成页 -->
      <div v-if="phase === 'done'" class="done-card">
        <div class="done-icon">完成</div>
        <div class="done-title">闯关完成！</div>
        <div class="done-stats">
          <div class="done-stat"><div class="done-value">{{ completedCount }}</div><div class="done-label">读完</div></div>
          <div class="done-stat"><div class="done-value">{{ characters.length }}</div><div class="done-label">总共</div></div>
        </div>
        <button class="start-btn" @click="backToSelect">再来一轮</button>
      </div>

      <div v-if="!loading && !characters.length && phase !== 'done'" class="empty-state">
        <div class="empty-icon">空</div>
        <div class="empty-text">暂无可复习的字</div>
        <button class="action-skip" @click="backToSelect">返回</button>
      </div>
    </template>

    <!-- ============ 拼音闯关 ============ -->
    <template v-if="mode === 'pinyin'">
      <div v-if="phase === 'pinyin-quiz' && currentPinyinQ" class="pinyin-one-screen">
        <header class="p-header">
          <h2>拼音闯关</h2>
          <span>第 {{ pinyinIndex + 1 }} / {{ pinyinQuestions.length }} 题</span>
        </header>
        <div class="p-bar"><div class="p-fill" :style="{ width: pinyinProgress + '%' }"></div></div>

        <div class="p-question">
          <section class="p-char-area">
            <h3 class="p-hint">选出正确的拼音</h3>
            <div class="p-char">{{ currentPinyinQ.character }}</div>
            <dl class="p-char-detail">
              <div v-if="currentPinyinQ.words?.length">
                <dt>组词</dt><dd>{{ currentPinyinQ.words.join('、') }}</dd>
              </div>
              <div v-if="currentPinyinQ.example_sentence">
                <dt>例句</dt><dd>{{ currentPinyinQ.example_sentence }}</dd>
              </div>
            </dl>
          </section>

          <section class="p-answer-area" aria-label="拼音选项">
            <div class="p-options">
              <button v-for="(opt, idx) in currentPinyinQ.options" :key="idx" type="button" class="p-opt"
                :class="{
                  correct: pinyinAnswered && idx === currentPinyinQ.answer_index,
                  wrong: pinyinAnswered && pinyinSelected === idx && idx !== currentPinyinQ.answer_index,
                }"
                @click="selectPinyinAnswer(idx, $event)" :disabled="pinyinAnswered"
              ><span class="p-option-letter">{{ 'ABCD'[idx] }}</span>{{ opt }}</button>
            </div>
            <div v-if="pinyinAnswered" class="p-feedback">
              <span role="status">
                {{ pinyinIsCorrect ? '回答正确！' : `正确答案是 ${currentPinyinQ.correct_pinyin}` }}
              </span>
              <span v-if="pinyinSaveFailed" role="alert">进度保存失败，请重试</span>
              <button type="button" class="p-next-btn" :disabled="pinyinSaving" @click="nextPinyinQ">
                {{ pinyinSaveFailed ? '重试保存' : pinyinIsLast ? '查看结果' : '下一题' }}
              </button>
            </div>
          </section>
        </div>
      </div>

      <!-- 拼音结果页 -->
      <div v-if="phase === 'pinyin-result'" class="pinyin-result-card">
        <div class="p-result-icon">{{ pinyinAccuracy >= 0.8 ? '出色' : pinyinAccuracy >= 0.6 ? '不错' : '加油' }}</div>
        <h2 class="p-result-title">闯关完成！</h2>
        <div class="p-result-stats">
          <div class="stat-item"><div class="stat-value">{{ pinyinCorrect }}</div><div class="stat-label">答对</div></div>
          <div class="stat-item"><div class="stat-value">{{ pinyinQuestions.length }}</div><div class="stat-label">总题数</div></div>
          <div class="stat-item"><div class="stat-value">{{ (pinyinAccuracy * 100).toFixed(0) }}%</div><div class="stat-label">正确率</div></div>
        </div>
        <button class="start-btn" @click="backToSelect">再来一轮</button>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { useRoute, useRouter } from 'vue-router'
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { fetchTTS, fetchASR, getSpeechStatus } from '@/api/speech'
import { WavRecorder } from '@/utils/wavRecorder'
import { pinyinQuizApi, type PinyinQuizQuestion, type QuizAnswer } from '@/api/pinyinQuiz'
import { getBookGrades, type BookGrade } from '@/api/characters'
import { useAnswerFeedback } from '@/composables/useAnswerFeedback'
import { useAppSettingsStore } from '@/store/appSettings'
import { registerPageBack, unregisterPageBack } from '@/composables/usePageBack'
import request from '@/utils/request'

const router = useRouter()

const appSettings = useAppSettingsStore()

interface ChallengeChar {
  id: string
  character: string
  pinyin: string | null
  words: string[]
  meaning: string | null
  example_sentence: string | null
  grade: number
  semester: string
  status: string
  review_count: number
}

const recorder = new WavRecorder()

const loading = ref(false)
type Phase = 'select' | 'playing' | 'done' | 'pinyin-quiz' | 'pinyin-result'
const phase = ref<Phase>('select')
const route = useRoute()
const mode = ref<'reading' | 'pinyin'>(route.query.mode === 'pinyin' ? 'pinyin' : 'reading')

// 跟读
const characters = ref<ChallengeChar[]>([])
const currentIndex = ref(0)
const completedCharIds = ref<Set<string>>(new Set())
const isRecording = ref(false)
const playing = ref(false)
const overallResult = ref<{ passed: boolean; feedback: string; recognized?: string } | null>(null)
const asrAvailable = ref(true)
const ttsAvailable = ref(true)
const charLimit = ref(10)
const selectedIds = computed(() => {
  const chars = route.query.chars
  return typeof chars === 'string' ? [...new Set(chars.split(',').filter(Boolean))].slice(0, 30) : []
})
const selectedParams = computed(() => ({
  character_ids: selectedIds.value.join(','),
}))

const challengeMode = ref('review')

// 拼音
const pinyinQuestions = ref<PinyinQuizQuestion[]>([])
const pinyinIndex = ref(0)
const pinyinSelected = ref<number | null>(null)
const pinyinAnswered = ref(false)
const pinyinCorrect = ref(0)
const pinyinWrong = ref(0)
const pinyinAnswer = ref<QuizAnswer | null>(null)
const pinyinScope = ref<string>()
const pinyinSaving = ref(false)
const pinyinSaveFailed = ref(false)
const pinyinCount = ref(15)
const fb = useAnswerFeedback()

// 年级筛选：选项来自学生生字本（只在生字本里有的册次列出），'' = 全部
const grades = ref<BookGrade[]>([])
const bookGrades = computed(() => grades.value
  .map(grade => ({ ...grade, total: mode.value === 'pinyin' ? grade.pinyin_total : grade.total }))
  .filter(grade => grade.total > 0))
const bookTotal = computed(() => bookGrades.value.reduce((total, grade) => total + grade.total, 0))
const bookLoading = ref(true)
const selectedGrade = ref('')

function gradeLabel(g: BookGrade): string {
  return `${g.grade}年级${g.semester === 'upper' ? '上' : '下'} · ${g.total}字`
}

const currentCount = computed(() => (mode.value === 'reading' ? charLimit.value : pinyinCount.value))
const selectedGradeTotal = computed<number | null>(() => {
  if (selectedGrade.value === '') return bookTotal.value
  const found = bookGrades.value.find(g => `${g.grade}-${g.semester}` === selectedGrade.value)
  return found ? found.total : null
})
const fewerThanChosen = computed(() =>
  selectedGradeTotal.value !== null && selectedGradeTotal.value > 0 && selectedGradeTotal.value < currentCount.value
)

function gradeParams(): { grade?: number; semester?: string } {
  if (!selectedGrade.value) return {}
  const [grade, semester] = selectedGrade.value.split('-')
  return { grade: parseInt(grade), semester }
}

function goLearn() {
  router.push('/student/characters')
}

async function loadGrades() {
  bookLoading.value = true
  try {
    const data = await getBookGrades()
    grades.value = data.grades
  } catch { /* ignore */ } finally { bookLoading.value = false }
}

watch(bookGrades, (available, previous) => {
  if (selectedGrade.value === '' && previous.length > 0) return
  if (available.some(grade => `${grade.grade}-${grade.semester}` === selectedGrade.value)) return

  const latest = [...available].sort((a, b) =>
    (b.last_studied_at || '').localeCompare(a.last_studied_at || '')
  )[0]
  selectedGrade.value = latest ? `${latest.grade}-${latest.semester}` : ''
})

// Computed - 跟读
const currentChar = computed(() => characters.value[currentIndex.value] || null)
const isLast = computed(() => currentIndex.value >= characters.value.length - 1)
const progressPercent = computed(() =>
  characters.value.length ? Math.round((completedCharIds.value.size / characters.value.length) * 100) : 0
)
const completedCount = computed(() => completedCharIds.value.size)
const expectedText = computed(() => {
  const c = currentChar.value
  if (!c) return ''
  return [...c.words, c.example_sentence || ''].filter(Boolean).join(' ')
})

// Computed - 拼音
const currentPinyinQ = computed(() => pinyinQuestions.value[pinyinIndex.value])
const pinyinProgress = computed(() =>
  pinyinQuestions.value.length ? Math.round((pinyinIndex.value / pinyinQuestions.value.length) * 100) : 0
)
const pinyinIsCorrect = computed(() => pinyinSelected.value === currentPinyinQ.value?.answer_index)
const pinyinIsLast = computed(() => pinyinIndex.value === pinyinQuestions.value.length - 1)
const pinyinAccuracy = computed(() =>
  pinyinQuestions.value.length ? pinyinCorrect.value / pinyinQuestions.value.length : 0
)

onMounted(async () => {
  loadGrades()
  try {
    const status = await getSpeechStatus()
    ttsAvailable.value = status.tts
    asrAvailable.value = status.asr
  } catch { /* ignore */ }
  registerPageBack(handleBack)
})

onUnmounted(() => { recorder.stop().catch(() => {}); unregisterPageBack(handleBack) })

// 接管全局顶栏/物理返回键：闯关进行中先回到选择阶段；已在选择阶段则走路由级后退
function handleBack(): boolean {
  if (phase.value !== 'select') {
    backToSelect()
    return true
  }
  return false
}

async function startChallenge() {
  if (mode.value === 'reading') await startReading()
  else await startPinyin()
}

function backToSelect() {
  phase.value = 'select'
  characters.value = []
  pinyinQuestions.value = []
  pinyinIndex.value = 0
  pinyinCorrect.value = 0
  pinyinWrong.value = 0
  pinyinAnswer.value = null
  pinyinSelected.value = null
  pinyinAnswered.value = false
  currentIndex.value = 0
  completedCharIds.value.clear()
  overallResult.value = null
}

// ============ 跟读闯关 ============
async function startReading() {
  loading.value = true
  try {
    const res = await request.get('/api/v1/characters/student/challenge/characters', {
      params: selectedIds.value.length
        ? { ...selectedParams.value, limit: selectedIds.value.length }
        : { limit: charLimit.value, mode: challengeMode.value, ...gradeParams() }
    })
    characters.value = res.data.items || []
    if (!characters.value.length) { ElMessage.warning('暂无可复习的字'); return }
    phase.value = 'playing'
    currentIndex.value = 0
    completedCharIds.value.clear()
    overallResult.value = null
  } catch (e) { ElMessage.error('加载闯关字失败') }
  finally { loading.value = false }
}

function buildFullText(): string {
  const c = currentChar.value
  if (!c) return ''
  return [...c.words, c.example_sentence || ''].filter(Boolean).join(' ')
}

function getZhVoice(): string { return appSettings.settings.zhVoice || '' }

async function playAll() {
  const c = currentChar.value
  if (!c || !ttsAvailable.value || playing.value) return
  playing.value = true
  const texts = [c.character, ...c.words]
  if (c.example_sentence) texts.push(c.example_sentence)
  try {
    for (const text of texts) {
      const url = await fetchTTS(text, 'zh_child', getZhVoice())
      await new Promise<void>((resolve) => {
        const audio = new Audio(url)
        audio.play()
        audio.onended = () => { URL.revokeObjectURL(url); resolve() }
        audio.onerror = () => resolve()
      })
      await new Promise(r => setTimeout(r, 300))
    }
  } finally { playing.value = false }
}

async function toggleRecordAll() {
  if (isRecording.value) { await stopAndEvaluate() }
  else {
    try {
      await recorder.start()
      isRecording.value = true
      overallResult.value = null
    } catch (e: any) { ElMessage.warning(e?.message || '麦克风不可用') }
  }
}

async function stopAndEvaluate() {
  isRecording.value = false
  const expected = buildFullText()
  try {
    const wav = await recorder.stop()
    const result = await fetchASR(wav, 'zh-cn')
    if (result.success && result.text) {
      const passed = evaluateResult(expected, result.text)
      overallResult.value = { passed, feedback: passed ? '读得很棒！' : '有几个字没读准，再试一次？', recognized: result.text }
    } else {
      overallResult.value = { passed: false, feedback: '没有听清，再大声读一次？' }
    }
  } catch (e) { ElMessage.error('语音识别失败') }
}

function evaluateResult(expected: string, actual: string): boolean {
  const exp = expected.replace(/[，。！？、\s]/g, '')
  const act = actual.replace(/[，。！？、\s]/g, '')
  if (exp === act) return true
  const expChars = exp.split('')
  const matchCount = expChars.filter(c => act.includes(c)).length
  return matchCount >= expChars.length * 0.6
}

function nextChar() {
  if (currentChar.value) completedCharIds.value.add(currentChar.value.id)
  if (isLast.value) { phase.value = 'done'; submitResults() }
  else { currentIndex.value++; overallResult.value = null; isRecording.value = false }
}

function skipChar() {
  if (isLast.value) { phase.value = 'done'; submitResults() }
  else { currentIndex.value++; overallResult.value = null; isRecording.value = false }
}

function retryChar() { overallResult.value = null }

async function submitResults() {
  try {
    await request.post('/api/v1/characters/student/challenge/complete', {
      character_ids: Array.from(completedCharIds.value), results: []
    })
  } catch (e) { console.error('Failed to submit:', e) }
}

// ============ 拼音闯关 ============
async function startPinyin() {
  if (pinyinSaving.value) return
  loading.value = true
  try {
    const data = await pinyinQuizApi.getQuestions(selectedIds.value.length
      ? { ...selectedParams.value, count: selectedIds.value.length, track_cycle: true }
      : { ...gradeParams(), count: pinyinCount.value, track_cycle: true })
    pinyinQuestions.value = data.questions
    pinyinScope.value = data.cycle_scope ?? undefined
    if (!pinyinQuestions.value.length) { ElMessage.warning('没有足够的题目'); return }
    phase.value = 'pinyin-quiz'
    pinyinIndex.value = 0; pinyinCorrect.value = 0; pinyinWrong.value = 0
    pinyinAnswer.value = null; pinyinSelected.value = null; pinyinAnswered.value = false
    pinyinSaveFailed.value = false
    fb.reset()
  } catch (e: any) { ElMessage.error(e?.message || '加载题目失败') }
  finally { loading.value = false }
}

function selectPinyinAnswer(idx: number, e?: MouseEvent) {
  if (pinyinAnswered.value) return
  pinyinSelected.value = idx
  pinyinAnswered.value = true
  const correct = idx === currentPinyinQ.value.answer_index
  if (correct) pinyinCorrect.value++
  else pinyinWrong.value++
  fb.judge(correct, { anchor: (e?.currentTarget as HTMLElement) || null })
  pinyinAnswer.value = {
    character: currentPinyinQ.value.character,
    character_id: currentPinyinQ.value.character_id,
    cycle_scope: pinyinScope.value,
    selected_index: idx,
    correct,
  }
  void savePinyinAnswer()
}

async function savePinyinAnswer() {
  const answer = pinyinAnswer.value
  if (!answer || pinyinSaving.value) return
  pinyinSaving.value = true
  pinyinSaveFailed.value = false
  try {
    await pinyinQuizApi.submitAnswers([answer])
    if (pinyinAnswer.value === answer) pinyinAnswer.value = null
  } catch {
    if (pinyinAnswer.value === answer) pinyinSaveFailed.value = true
  } finally {
    pinyinSaving.value = false
  }
}

async function nextPinyinQ() {
  if (pinyinSaving.value) return
  if (pinyinSaveFailed.value) {
    await savePinyinAnswer()
    if (pinyinSaveFailed.value || phase.value !== 'pinyin-quiz') return
  }
  if (pinyinIsLast.value) {
    phase.value = 'pinyin-result'
    fb.finish(pinyinAccuracy.value >= 0.6)
  } else {
    pinyinIndex.value++
    pinyinSelected.value = null
    pinyinAnswered.value = false
  }
}
</script>

<style scoped>
.challenge-page {
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  max-width: 500px;
  margin: 0 auto;
  padding: 10px 16px;
}

/* 模式选择 */
.select-card {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  overflow: hidden;
}
.select-icon,
.mode-icon,
.done-icon,
.empty-icon,
.p-result-icon,
.r-result-icon,
.phase-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  color: var(--color-primary);
}
.select-icon {
  width: 56px;
  height: 56px;
  margin: 0 auto 8px;
  border-radius: var(--radius-md);
  background: color-mix(in srgb, var(--color-primary) 14%, var(--bg-primary));
  font-size: 22px;
}
.mode-icon {
  width: 40px;
  height: 40px;
  border-radius: var(--radius-md);
  background: color-mix(in srgb, var(--color-primary) 14%, var(--bg-primary));
  font-size: 16px;
  flex-shrink: 0;
}
.phase-icon { font-size: 14px; margin-right: 4px; }
.done-icon, .empty-icon, .p-result-icon {
  font-size: 18px;
  margin-bottom: 8px;
}
.select-title { font-size: 22px; font-weight: 700; color: var(--text-primary); margin: 0 0 4px; }
.select-desc { font-size: 13px; color: var(--text-tertiary); margin: 0 0 16px; }

.mode-list { display: flex; flex-direction: column; gap: 10px; margin-bottom: 16px; width: 100%; max-width: 360px; }
.mode-card {
  display: flex; align-items: center; gap: 12px; padding: 12px 16px;
  border-radius: 12px; border: 2px solid var(--border-light); cursor: pointer; transition: all 0.2s; text-align: left;
  touch-action: manipulation;
  -webkit-tap-highlight-color: transparent;
  user-select: none;
}
.mode-card:hover { border-color: var(--text-tertiary); }
.mode-card.active { border-color: var(--el-color-success); background: color-mix(in srgb, var(--el-color-success) 12%, var(--bg-primary)); }
.mode-label { font-size: 15px; font-weight: 600; color: var(--text-primary); }
.mode-desc { font-size: 12px; color: var(--text-tertiary); margin-top: 2px; }

.settings { width: 100%; max-width: 360px; margin-bottom: 16px; }
.setting-item { margin-bottom: 12px; }
.setting-item label { display: block; font-size: 13px; font-weight: 600; color: var(--text-primary); margin-bottom: 8px; }
.count-options { display: flex; gap: 8px; }
.count-option {
  padding: 8px 16px; border-radius: 10px; background: #f5f5f5;
  font-size: 13px; cursor: pointer; transition: all 0.2s; border: 2px solid transparent;
  touch-action: manipulation;
  -webkit-tap-highlight-color: transparent;
  user-select: none;
}
.count-option.selected { background: #67c23a; color: white; border-color: #67c23a; }

.grade-options { display: flex; flex-wrap: wrap; gap: 8px; }
.grade-option {
  padding: 7px 12px; border-radius: 10px; background: #f5f5f5;
  font-size: 12px; cursor: pointer; transition: all 0.2s; border: 2px solid transparent;
  touch-action: manipulation;
  -webkit-tap-highlight-color: transparent;
  user-select: none;
}
.grade-option.selected { background: var(--color-primary); color: white; border-color: var(--color-primary); }
.book-empty {
  display: flex; flex-direction: column; align-items: center; gap: 8px;
  padding: 12px; border-radius: 10px; background: #f5f5f5;
  font-size: 13px; color: var(--text-secondary); text-align: center;
}
.book-empty-btn {
  padding: 6px 16px; border-radius: 8px; border: none;
  background: var(--color-primary); color: white; font-size: 13px; font-weight: 600;
  cursor: pointer;
}
.count-hint {
  margin: 8px 0 0; font-size: 12px; color: var(--text-tertiary);
}

.start-btn {
  width: 100%; max-width: 360px; padding: 14px; border-radius: 12px;
  background: var(--color-primary);
  color: white; font-size: 16px; font-weight: 700; border: none; cursor: pointer;
}

/* ============ 闯关阶段标题 ============ */
.phase-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 0;
  flex-shrink: 0;
}
.phase-title {
  font-size: 18px;
  font-weight: 700;
  color: var(--text-primary);
}

/* ============ 跟读一屏 ============ */
.reading-one-screen {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  gap: 4px;
}

.r-progress { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--text-secondary); flex-shrink: 0; }
.r-bar { flex: 1; height: 5px; background: #e8e8e8; border-radius: 3px; overflow: hidden; }
.r-fill { height: 100%; background: #67c23a; border-radius: 3px; transition: width 0.3s; }
.r-stars { font-size: 11px; color: #f7ba2e; letter-spacing: -1px; }

.r-char-area { text-align: center; flex-shrink: 0; padding: 2px 0; }
.r-char { font-size: min(25vw, 90px); font-weight: 800; color: var(--text-primary); line-height: 1.1; }
.r-pinyin { font-size: 18px; color: #67c23a; margin-top: 2px; }

.r-words-sentence {
  display: flex; flex-direction: column; align-items: center; gap: 4px;
  flex-shrink: 0; padding: 2px 0;
}
.r-words { display: flex; gap: 8px; flex-wrap: wrap; justify-content: center; }
.r-word {
  font-size: 22px; font-weight: 600; color: var(--text-primary);
  padding: 3px 12px; background: #f5f5f5; border-radius: 8px;
}
.r-sentence {
  font-size: 15px; color: #555; text-align: center; padding: 3px 10px;
  background: #f9f9f9; border-radius: 8px; width: 100%;
}

.r-controls { display: flex; gap: 8px; flex-shrink: 0; }
.r-btn {
  flex: 1; padding: 8px; border-radius: 10px; border: none;
  font-size: 14px; font-weight: 500; cursor: pointer; transition: all 0.2s;
}
.r-btn.listen { background: #e8f4fd; color: var(--color-primary); }
.r-btn.record { background: #fde8e8; color: #f56c6c; }
.r-btn.record.recording { background: #f56c6c; color: white; animation: pulse-bg 1s infinite; }
.r-btn:disabled { opacity: 0.5; cursor: not-allowed; }
@keyframes pulse-bg { 0%,100% { opacity:1; } 50% { opacity:0.7; } }

.r-result {
  padding: 6px 10px; border-radius: 10px; text-align: center; flex-shrink: 0;
  max-height: 120px; overflow-y: auto;
}
.r-result.pass { background: #f0f9eb; }
.r-result.retry { background: #fdf6ec; }
.r-result-text { font-size: 14px; font-weight: 600; }
.r-result.pass .r-result-text { color: #67c23a; }
.r-result.retry .r-result-text { color: #e6a23c; }

.r-compare { margin-top: 6px; text-align: left; }
.r-compare-row { display: flex; gap: 8px; font-size: 12px; margin-bottom: 2px; align-items: center; }
.r-compare-label { color: var(--text-tertiary); min-width: 28px; }
.r-compare-val { color: var(--text-primary); font-weight: 500; }
.r-compare-val.recognized { color: #e6a23c; }

.r-actions { flex-shrink: 0; }
.action-primary {
  width: 100%; padding: 10px; border-radius: 10px; border: none;
  background: linear-gradient(135deg, #67c23a, #529b2e);
  color: white; font-size: 15px; font-weight: 600; cursor: pointer;
}
.action-retry {
  width: 100%; padding: 10px; border-radius: 10px; border: none;
  background: linear-gradient(135deg, #e6a23c, #cf8a16);
  color: white; font-size: 15px; font-weight: 600; cursor: pointer;
}
.action-skip {
  width: 100%; padding: 11px; border-radius: 10px;
  border: 1.5px solid var(--border-dark); background: var(--bg-tertiary); color: var(--text-primary); font-size: 15px; font-weight: 600; cursor: pointer;
}

.done-card {
  flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 12px;
}
.done-title { font-size: 22px; font-weight: 700; }
.done-stats { display: flex; gap: 32px; margin-bottom: 12px; }
.done-stat { text-align: center; }
.done-value { font-size: 28px; font-weight: 700; color: #67c23a; }
.done-label { font-size: 12px; color: var(--text-tertiary); }

.empty-state { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; }
.empty-text { font-size: 16px; color: var(--text-tertiary); margin-bottom: 16px; }

/* ============ 拼音答题 ============ */
.challenge-page.pinyin-playing {
  width: 100%;
  overflow: auto;
}

.pinyin-one-screen {
  flex: 1;
  width: 100%;
  min-width: 0;
  padding: clamp(12px, 4vh, 32px) 0;
}

.p-header { display: flex; align-items: baseline; justify-content: space-between; gap: 16px; }
.p-header h2 { margin: 0; font-size: clamp(20px, 3vw, 28px); }
.p-header span { font-size: 15px; white-space: nowrap; }
.p-bar { height: 6px; margin-top: 8px; background: var(--border-light); border-radius: 4px; overflow: hidden; }
.p-fill { height: 100%; background: #65834d; border-radius: 4px; transition: width 0.3s; }

.p-question { display: grid; gap: 20px; padding: clamp(16px, 5vh, 42px) 0 12px; }
.p-char-area { min-width: 0; }
.p-hint { margin: 0 0 10px; font-size: clamp(16px, 2.4vw, 20px); }
.p-char {
  display: grid;
  place-items: center;
  width: clamp(76px, 25vh, 158px);
  aspect-ratio: 1;
  margin: 0 auto;
  border: 1px solid var(--color-primary);
  border-radius: 8px;
  background:
    linear-gradient(90deg, transparent calc(50% - .5px), var(--border-light) 50%, transparent calc(50% + .5px)),
    linear-gradient(transparent calc(50% - .5px), var(--border-light) 50%, transparent calc(50% + .5px));
  color: var(--text-primary);
  font-size: clamp(44px, 16vh, 95px);
  line-height: 1;
}
.p-char-detail { margin: 10px 0 0; font-size: clamp(14px, 2vw, 18px); line-height: 1.5; }
.p-char-detail div { display: flex; gap: .7em; margin-top: 3px; }
.p-char-detail dt { flex-shrink: 0; color: var(--color-primary); }
.p-char-detail dd { margin: 0; overflow-wrap: anywhere; }

.p-answer-area { min-width: 0; }
.p-options { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: clamp(8px, 2vw, 18px); }
.p-opt {
  position: relative;
  min-height: clamp(48px, 12vh, 88px);
  padding: 6px 8px 6px 28px;
  border: 1px solid var(--color-primary);
  border-radius: 9px;
  background: transparent;
  color: var(--text-primary);
  line-height: 1.2;
  font-family: inherit;
  font-size: clamp(19px, 3.6vw, 32px);
  font-weight: 600;
  overflow-wrap: anywhere;
  cursor: pointer;
}
.p-option-letter { position: absolute; top: 8px; left: 8px; font-size: 13px; color: var(--text-secondary); }
.p-opt:hover:not(:disabled), .p-opt:focus-visible { background: var(--el-color-primary-light-9); }
.p-opt.correct { background: #f0f9eb; border-color: #62844d; color: #365b2b; }
.p-opt.wrong { background: #fef0f0; border-color: #b74949; color: #992e2e; }
.p-opt:disabled { cursor: default; }
.p-feedback { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
.p-next-btn {
  padding: 8px 16px;
  margin-left: auto;
  border: 0;
  border-radius: 8px;
  background: var(--color-primary);
  color: white;
  cursor: pointer;
}
.p-next-btn:disabled { opacity: .6; cursor: wait; }

@media (orientation: landscape) and (min-width: 570px) {
  .challenge-page.pinyin-playing { max-width: 960px; padding-inline: clamp(24px, 9vw, 112px); }
  .p-question { grid-template-columns: minmax(0, 4fr) minmax(0, 6fr); column-gap: clamp(24px, 6vw, 78px); align-items: center; }
  .p-char { margin: 0; }
}

.pinyin-result-card {
  flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 12px;
}
.p-result-title { font-size: 22px; font-weight: 700; color: var(--text-primary); margin: 0; }
.p-result-stats { display: flex; gap: 32px; }
.p-result-stats .stat-item { text-align: center; }
.p-result-stats .stat-value { font-size: 28px; font-weight: 800; color: var(--color-primary); }
.p-result-stats .stat-label { font-size: 12px; color: var(--text-tertiary); }

@media (max-width: 480px) {
  .r-char { font-size: min(30vw, 80px); }
  .p-char { font-size: min(30vw, 70px); }
  .r-word { font-size: 18px; padding: 3px 10px; }
}
</style>
