<template>
  <div class="word-study" v-loading="loading">
    <!-- 顶部：进度 + 今日任务标识 -->
    <div class="ws-header">
      <span class="ws-counter" v-if="words.length">{{ todayMode ? '今日 ' : '' }}{{ currentIndex + 1 }} / {{ words.length }}</span>
    </div>

    <!-- 单词 chips 导航 -->
    <div class="ws-chips" ref="chipsRef">
      <button
        v-for="(w, i) in words" :key="locateKey(w)"
        class="ws-chip" :class="{ active: i === currentIndex, known: w.status === 'mastered' }"
        @click="switchWord(i)"
      >{{ w.word }}</button>
    </div>

    <!-- 五步学习流（短语/句子不进拼与写） -->
    <div class="ws-stepper">
      <button
        v-for="s in visibleSteps" :key="s.key"
        class="step-tab" :class="{ active: activeStep === s.key }"
        @click="activeStep = s.key"
      >
        <span class="step-ico">{{ s.icon }}</span>
        <span class="step-label">{{ s.label }}</span>
      </button>
    </div>

    <div class="ws-body" v-if="current">
      <div v-if="activeStep !== 'learn'" class="ws-hero">
        <div class="ws-word">{{ current.word }}</div>
        <div class="ws-phonetic" v-if="current.phonetic">{{ current.phonetic }}</div>
        <el-button v-if="ttsAvailable" text circle class="ws-play" aria-label="播放单词发音" @click="playWord(current.word)"><el-icon :size="20"><Microphone /></el-icon></el-button>
      </div>

      <Transition name="word-flip" mode="out-in">
        <div v-if="activeStep === 'learn' && !cardBack" key="front" class="study-card study-card-front"
          role="button" tabindex="0" aria-label="翻开单词完整详情" @click="cardBack = true"
          @keydown.enter.self.prevent="cardBack = true" @keydown.space.self.prevent="cardBack = true">
          <div class="study-card-label">单词卡 <span>点击卡片查看详情 ↻</span></div>
          <div class="study-card-word">{{ current.word }}</div>
          <div class="study-card-sound">
            <span>{{ current.phonetic || detail?.phonetic }}</span>
            <button v-if="ttsAvailable" type="button" class="ws-audio" aria-label="播放单词发音" @click.stop="playWord(current.word)">🔊</button>
          </div>
          <div class="study-card-phrases" v-if="detail?.phrases?.length">
            <div v-for="(p, i) in detail.phrases" :key="i">
              {{ p.phrase }}<button v-if="ttsAvailable" type="button" class="ws-audio" aria-label="播放短语" @click.stop="playWord(p.phrase)">🔊</button>
            </div>
          </div>
          <div v-else-if="current.phrase" class="study-card-phrases">{{ current.phrase.split('｜')[0] }}</div>
        </div>
        <div v-else-if="activeStep === 'learn'" key="back" class="study-card study-card-back" tabindex="0" aria-label="单词完整详情，点击卡面返回正面"
          @click="flipDetailCard" @keydown.enter.self.prevent="cardBack = false" @keydown.space.self.prevent="cardBack = false">
          <div class="study-detail-head">
            <div><strong>{{ current.word }}</strong><span>{{ current.phonetic || detail?.phonetic }}</span>
              <button v-if="ttsAvailable" type="button" class="ws-audio" aria-label="播放单词发音" @click="playWord(current.word)">🔊</button>
            </div>
            <button type="button" class="study-card-return" @click="cardBack = false">↻ 返回单词卡</button>
          </div>
          <div class="study-detail-meaning">{{ current.meaning || detail?.meaning }}</div>
          <WordModules v-if="detail && hasRichModules" :detail="detail" compact @play="playWord" />
          <div v-else-if="detail" class="ws-lite-mods">
            <p v-if="current.phrase">{{ current.phrase }}</p>
            <p v-if="current.example || detail.example">{{ current.example || detail.example }}
              <button v-if="ttsAvailable" class="ws-audio" aria-label="播放例句" @click="playWord(current.example || detail.example || '')">🔊</button>
            </p>
          </div>
          <div v-else class="ws-loading-mods">正在加载完整详情…</div>
          <button class="study-ask" type="button" @click="askVisible = true">问问小老师</button>
        </div>
      </Transition>

      <!-- 读 -->
      <div v-show="activeStep === 'read'" class="ws-read">
        <div class="read-btns">
          <el-button type="primary" round size="large" class="read-play" @click="playWord(current.word)" :disabled="!ttsAvailable">
            <el-icon><Microphone /></el-icon> 标准速
          </el-button>
          <el-button round size="large" class="read-play slow" @click="playWord(current.word, 0.75)" :disabled="!ttsAvailable">
            <el-icon><Microphone /></el-icon> 3/4速
          </el-button>
        </div>
        <div class="decode-cards" v-if="detail?.phonics">
          <div class="dc-syllable">{{ detail.phonics.syllable_display }}</div>
          <div class="dc-row">
            <button
              v-for="(step, i) in detail.phonics.decode_steps" :key="i"
              class="decode-card" @click="playWord(current.word)"
            >
              <div class="dc-letters">{{ step.letters }}</div>
              <div class="dc-sound">{{ step.sound }}</div>
            </button>
          </div>
        </div>
        <p class="read-tip" v-else>{{ current && current.type === 'word' ? '该单词暂无拼读拆分数据' : '短语和句子整个跟读即可' }}</p>
      </div>

      <!-- 选 -->
      <div v-show="activeStep === 'choose'">
        <MCStep
          :series="seriesKey" :word-item="current"
          @done="onChooseDone"
        />
      </div>

      <!-- 拼 -->
      <div v-show="activeStep === 'spell'" class="ws-spell">
        <div class="spell-hint">
          <span v-if="detail?.phonics">{{ detail.phonics.syllable_display }}</span>
          <span v-else>{{ current.meaning }}</span>
        </div>
        <div class="spell-slots">
          <span
            v-for="i in spellTarget.length" :key="i"
            class="slot" :class="{ filled: (i - 1) < spellInput.length, ok: spellChecked && spellResult[i - 1] }"
          >{{ spellInput[i - 1] || '' }}</span>
        </div>
        <input
          v-model="spellInput" class="spell-input" placeholder="按字母拼出单词"
          autocomplete="off" autocapitalize="off" spellcheck="false"
          @keyup.enter="checkSpell"
        />
        <div class="spell-actions">
          <el-button v-if="!spellChecked" type="primary" round @click="checkSpell">确认</el-button>
          <el-button v-else round @click="resetSpell">再拼一次</el-button>
        </div>
        <div v-if="spellChecked" class="spell-result" :class="spellOk ? 'ok' : 'no'">
          {{ spellOk ? '✓ 拼写正确！' : '✗ 正确拼写：' + wordDisplay }}
        </div>
      </div>

      <!-- 写 -->
      <div v-show="activeStep === 'write'" class="ws-write">
        <div class="write-prompt">
          <div class="write-meaning">{{ current.meaning }}</div>
          <el-button text class="write-play" @click="playWord(current.word)" v-if="ttsAvailable">
            <el-icon><Microphone /></el-icon> 听发音
          </el-button>
        </div>
        <input
          v-model="writeInput" class="write-input" placeholder="默写英文单词"
          autocomplete="off" autocapitalize="off" spellcheck="false"
          @keyup.enter="checkWrite"
        />
        <div class="spell-actions">
          <el-button v-if="!writeChecked" type="primary" round @click="checkWrite">确认</el-button>
          <el-button v-else round @click="resetWrite">再写一次</el-button>
        </div>
        <div v-if="writeChecked" class="spell-result" :class="writeOk ? 'ok' : 'no'">
          {{ writeOk ? '✓ 正确！' : '✗ 正确答案：' + wordDisplay }}
        </div>
      </div>
    </div>

    <el-empty v-else-if="!loading" :description="emptyHint" />

    <!-- 底部导航 -->
    <div class="ws-nav" v-if="current">
      <el-button round :disabled="currentIndex <= 0" @click="prevWord">← 上一词</el-button>
      <el-button
        round class="ws-know" :class="{ on: current.status === 'mastered' }"
        @click="toggleKnow"
      >{{ current.status === 'mastered' ? '已掌握' : '掌握' }}</el-button>
      <el-button v-if="todayMode" type="success" round :loading="advancing" @click="finishToday">
        {{ todayBtnLabel }}
      </el-button>
      <el-button v-else type="primary" round :disabled="currentIndex >= words.length - 1" @click="nextWord">
        下一词 →
      </el-button>
    </div>

    <!-- 数字人问答面板 -->
    <AskTeacherPanel
      v-model="askVisible"
      :card="askCard"
      :asr-enabled="asrAvailable"
      :speak="speakZh"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Microphone } from '@element-plus/icons-vue'
import { registerPageBack, unregisterPageBack } from '@/composables/usePageBack'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  getSeriesWords, getSeriesChapters, getSeriesToday, advanceSeriesToday,
  seriesMarkMastered, seriesSubmitAnswer, seriesError, type SeriesWord,
} from '@/api/vocabSeries'
import { getWordDetail, type WordDetail } from '@/api/vocab'
import { fetchTTS, getSpeechStatus } from '@/api/speech'
import { useAppSettingsStore } from '@/store/appSettings'
import WordModules from './WordModules.vue'
import MCStep from './MCStep.vue'
import AskTeacherPanel from '@/components/digital-teacher/AskTeacherPanel.vue'

type StepKey = 'learn' | 'read' | 'choose' | 'spell' | 'write'

const route = useRoute()
const router = useRouter()
const appSettings = useAppSettingsStore()

const loading = ref(false)
const ttsAvailable = ref(true)
const asrAvailable = ref(false)

const seriesKey = ref((route.query.series as string) || 'powerup')
const chapterId = ref((route.query.chapter as string) || '')
const unitFilter = ref((route.query.unit as string) || '')
const todayMode = ref(route.query.today === '1')
const advancing = ref(false)
const words = ref<SeriesWord[]>([])
const currentIndex = ref(0)
const details = ref<Map<string, WordDetail>>(new Map())
const detail = ref<WordDetail | null>(null)
const activeStep = ref<StepKey>('learn')
const cardBack = ref(false)
function flipDetailCard(event: MouseEvent) {
  const target = event.target as HTMLElement
  if (target.closest('button, a, input, textarea, select, summary, .mod-header')) return
  cardBack.value = false
}

const chipsRef = ref<HTMLElement>()

const allSteps: { key: StepKey; label: string; icon: string }[] = [
  { key: 'learn', label: '学', icon: '📖' },
  { key: 'read', label: '读', icon: '🔊' },
  { key: 'choose', label: '选', icon: '🎯' },
  { key: 'spell', label: '拼', icon: '🧩' },
  { key: 'write', label: '写', icon: '✏️' },
]

const current = computed(() => words.value[currentIndex.value] || null)

// 今日批次的逐词完成度（有学习记录 = 做过选/拼/写任一环节或手动标记掌握）
const learnedInBatch = computed(() => words.value.filter(w => w.status !== 'new').length)
const todayBtnLabel = computed(() => {
  const total = words.value.length
  if (!total || learnedInBatch.value >= total) return '完成今日任务'
  return `完成今日任务（已学 ${learnedInBatch.value}/${total}）`
})

const emptyHint = computed(() => {
  if (todayMode.value) return '今日批次没有可学的词条（可能已学到本尾，或这本词书还没内容）'
  return chapterId.value ? '这一册还没有词条（内容待确认入库）' : '没有可学习的单词，请先回书架选一本词书'
})

// 场景词书里混排了短语和句子，这两类不进入拼写/默写
const visibleSteps = computed(() => {
  const t = current.value?.type || 'word'
  return t === 'word' ? allSteps : allSteps.filter(s => s.key !== 'spell' && s.key !== 'write')
})

// 词书接口只给基础字段，拼读/词性/词族这些扩展模块要额外拉 word-detail；
// 拉到空壳时不该展示「正在生成中」的死胡同，改由词表自带字段兜底
const hasRichModules = computed(() => {
  const d = detail.value
  if (!d) return false
  return !!(
    d.phonics || d.pos_info?.length || d.phrases?.length || d.sentences?.length ||
    d.word_family || d.confusion_pairs?.length || d.word_parts || d.memory_tip
  )
})

// 拼 / 写 状态
const spellInput = ref('')
const spellChecked = ref(false)
const spellOk = ref(false)
const writeInput = ref('')
const writeChecked = ref(false)
const writeOk = ref(false)

// 契约允许多写法合成一条（word: mom/mum、grandfather/grandpa，斜杠两侧不带空格）：
// 拼写/默写按任一种写法判对，格子按第一种写法铺，提示语把两种写法都列出来。
const wordVariants = computed(() => (current.value?.word || '').split('/').map(s => s.trim()).filter(Boolean))
const spellTarget = computed(() => (wordVariants.value[0] || '').toLowerCase())
const wordDisplay = computed(() => wordVariants.value.join(' / '))

function matchVariant(input: string) {
  const v = input.trim().toLowerCase()
  return !!v && wordVariants.value.some(w => w.toLowerCase() === v)
}

const spellResult = computed(() => {
  const target = spellTarget.value
  return target.split('').map((_, i) => spellInput.value[i]?.toLowerCase() === target[i])
})

// 数字人面板复用的卡片对象
const askCard = computed(() => {
  if (!current.value) return null
  return {
    word: current.value.word,
    meaning: current.value.meaning,
    example: current.value.example,
    knowledge_point_id: current.value.knowledge_point_id,
  } as any
})

const askVisible = ref(false)

function resetInputs() {
  spellInput.value = ''
  spellChecked.value = false
  spellOk.value = false
  writeInput.value = ''
  writeChecked.value = false
  writeOk.value = false
}

// 同一词可能跨册、跨单元重名：新词书用稳定的 entry_id，legacy 回到册 + 下标拼接
function locateKey(w: SeriesWord) {
  return w.entry_id || `${w.chapter_id}#${w.item_index ?? w.word_index ?? 0}#${w.word}`
}

async function loadDetail() {
  cardBack.value = false
  const w = current.value
  if (!w) { detail.value = null; return }
  const key = locateKey(w)
  if (details.value.has(key)) {
    detail.value = details.value.get(key)!
    return
  }
  detail.value = null
  try {
    const d = await getWordDetail(w.word, w.source_id, w.source_type, w.entry_id)
    // 拼读拆分只对单个单词成立：短语/句子条目库里的 phonics 多为误生成（把整句按音节切），
    // 入口就剔掉，「学」的模块卡与「读」的拆音卡都不会再冒自然拼读
    if ((w.type || 'word') !== 'word') d.phonics = null
    details.value.set(key, d)
    detail.value = d
  } catch (e) {
    console.warn('word detail load failed:', e)
    detail.value = null
  }
}

function switchWord(index: number) {
  if (index < 0 || index >= words.value.length) return
  currentIndex.value = index
  activeStep.value = 'learn'
  resetInputs()
  loadDetail()
  // 同步当前词到 URL，支持刷新/分享定位
  const w = words.value[index]
  if (w) {
    router.replace({
      path: '/student/english/word-study',
      query: todayMode.value
        ? { series: seriesKey.value, today: '1', word: w.word }
        : { series: seriesKey.value, chapter: w.chapter_id, unit: w.unit || unitFilter.value, word: w.word },
    })
  }
  nextTick(() => {
    const chips = chipsRef.value?.querySelectorAll('.ws-chip')
    if (chips?.[index]) (chips[index] as HTMLElement).scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' })
  })
}
function prevWord() { switchWord(currentIndex.value - 1) }
function nextWord() { switchWord(currentIndex.value + 1) }

function goBack() {
  router.push({
    path: todayMode.value ? '/student/english/word-learn' : '/student/english/vocab-book',
    query: todayMode.value ? {} : { series: seriesKey.value, chapter: chapterId.value },
  })
}

// 接管全局顶栏/物理返回键：退回书内词表页
function handleBack(): boolean {
  goBack()
  return true
}

onMounted(() => registerPageBack(handleBack))
onUnmounted(() => unregisterPageBack(handleBack))

async function playWord(word: string, rate = 1.0) {
  if (!ttsAvailable.value) return
  // 多写法词条只读第一种（斜杠本身不发音，直接丢给 TTS 会念成 slash）
  const speech = (word || '').split('/').map(s => s.trim()).filter(Boolean)[0] || word
  try {
    const url = await fetchTTS(speech, 'en_word', appSettings.settings.enVoice, rate)
    const audio = new Audio(url)
    audio.addEventListener('ended', () => URL.revokeObjectURL(url))
    await audio.play().catch(() => {})
  } catch (e) { console.warn('TTS failed:', e) }
}

async function speakZh(text: string) {
  if (!ttsAvailable.value) return
  try {
    const url = await fetchTTS(text, 'zh_child', appSettings.settings.zhVoice)
    const audio = new Audio(url)
    audio.addEventListener('ended', () => URL.revokeObjectURL(url))
    await audio.play().catch(() => {})
  } catch (e) { console.warn('TTS failed:', e) }
}

function checkSpell() {
  if (!current.value) return
  spellChecked.value = true
  spellOk.value = matchVariant(spellInput.value)
  submitResult(spellOk.value)
}
function resetSpell() { spellInput.value = ''; spellChecked.value = false; spellOk.value = false }

function checkWrite() {
  if (!current.value) return
  writeChecked.value = true
  writeOk.value = matchVariant(writeInput.value)
  submitResult(writeOk.value)
}
function resetWrite() { writeInput.value = ''; writeChecked.value = false; writeOk.value = false }

function onChooseDone(correct: boolean) {
  // MCStep 已经把结果提交入库，这里同步本地逐词状态（今日打卡按它统计已学个数）
  const w = current.value
  if (w && w.status === 'new') w.status = 'learning'
  if (correct && visibleSteps.value.some(s => s.key === 'spell')) activeStep.value = 'spell'
}

async function submitResult(correct: boolean) {
  const w = current.value
  if (!w) return
  try {
    // 服务端返回入库后的真实状态：做过一次就算“有学习记录”（答错也是 learning），
    // 今日打卡的逐词完成度按它算，不能只认答对
    const res = await seriesSubmitAnswer({ series: seriesKey.value, word: w, correct })
    w.status = res.status
  } catch (e) { /* 静默失败，不阻断学习流 */ }
}

async function toggleKnow() {
  const w = current.value
  if (!w) return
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
    ElMessage.success(toMastered ? '已标记掌握' : '已取消掌握')
  } catch (e: any) {
    ElMessage.error(seriesError(e, '操作失败'))
  }
}

// 今日任务收尾：由服务端按逐词实际学习记录推进排期（未学的词不算已学，审计 F05）
async function finishToday() {
  const total = words.value.length
  const learned = learnedInBatch.value
  let skip = false
  if (learned < total) {
    const detail = learned
      ? `本批 ${total} 个词里只做过 ${learned} 个的练习。按已学的打卡只推进 ${learned} 个，剩下 ${total - learned} 个明天仍排在最前。`
      : `本批 ${total} 个词都还没有练习记录（选/拼/写任一环节）。现在打卡不会推进排期，明天仍从第 1 个开始。`
    try {
      await ElMessageBox.confirm(detail, '今天还没学完', {
        confirmButtonText: learned ? '按已学的打卡' : '继续学',
        cancelButtonText: '跳过本批（不记为已学）',
        type: 'warning',
        distinguishCancelAndClose: true,
        closeOnClickModal: false,
      })
    } catch (action) {
      if (action !== 'cancel') return   // 关掉弹窗或 ESC：留在页面继续学
      skip = true                        // 明确选了“跳过本批”
    }
    if (!learned && !skip) return        // 点了“继续学”
  }

  advancing.value = true
  try {
    const res = await advanceSeriesToday(seriesKey.value, skip)
    if (skip) {
      ElMessage.info(`已跳过本批 ${res.advanced} 个词（不记为已学），排期推进到 ${res.completed_words}/${res.total_words}`)
    } else if (res.advanced === 0) {
      ElMessage.warning('这批还没有学习记录，排期未推进')
      return
    } else {
      ElMessage.success(
        `今日打卡：按已学的 ${res.advanced} 个词推进到 ${res.completed_words}/${res.total_words}` +
        (res.unlearned_count ? `，剩下 ${res.unlearned_count} 个明天继续` : ''),
      )
    }
    router.push({ path: '/student/english/word-learn' })
  } catch (e: any) {
    ElMessage.error(seriesError(e, '推进失败'))
  } finally {
    advancing.value = false
  }
}

async function loadWords() {
  loading.value = true
  try {
    let list: SeriesWord[] = []
    if (todayMode.value) {
      const data = await getSeriesToday(seriesKey.value)
      list = data.words
      if (list.length) chapterId.value = list[0].chapter_id
    } else {
      if (!chapterId.value) {
        // 外部链接进来没指定册：回退到第一册
        const chs = await getSeriesChapters(seriesKey.value)
        chapterId.value = chs.chapters[0]?.id || ''
      }
      const data = await getSeriesWords(seriesKey.value, chapterId.value, 'all')
      list = data.words
      if (unitFilter.value) {
        const filtered = list.filter(w => w.unit === unitFilter.value)
        if (filtered.length) list = filtered
      }
    }
    words.value = list
    // 定位到目标词
    const target = (route.query.word as string || '').toLowerCase()
    const idx = list.findIndex(w => w.word.toLowerCase() === target)
    currentIndex.value = idx >= 0 ? idx : 0
    await loadDetail()
    nextTick(() => {
      const chips = chipsRef.value?.querySelectorAll('.ws-chip')
      if (chips?.[currentIndex.value]) {
        (chips[currentIndex.value] as HTMLElement).scrollIntoView({ inline: 'center', block: 'nearest' })
      }
    })
  } catch (e: any) {
    console.error('Failed to load words:', e)
    ElMessage.error(seriesError(e, '加载单词失败'))
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  try {
    const status = await getSpeechStatus()
    ttsAvailable.value = status.tts
    asrAvailable.value = status.asr
  } catch { /* ignore */ }
  await loadWords()
})
</script>

<style scoped>
.word-study { max-width: 1120px; margin: 0 auto; padding: 12px 16px 84px; min-height: 80vh; }

.ws-header { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
.ws-counter { margin-left: auto; font-size: 13px; color: var(--text-tertiary); }

/* chips */
.ws-chips { display: flex; gap: 8px; overflow-x: auto; padding: 4px 0 12px; scrollbar-width: none; }
.ws-chips::-webkit-scrollbar { display: none; }
.ws-chip {
  flex-shrink: 0; min-height: var(--touch-target); padding: 0 12px; border-radius: 18px;
  border: 1.5px solid #e5e7eb; background: white; font-size: 13px;
  color: var(--text-secondary); cursor: pointer; transition: all 0.2s;
}
.ws-chip.active { background: var(--color-primary); color: white; border-color: var(--color-primary); font-weight: 600; }
.ws-chip.known { border-color: #b7e3c6; }
.ws-chip.known::after { content: '✓'; margin-left: 4px; color: #67c23a; font-size: 11px; }
.ws-chip.active.known::after { color: white; }

/* 步进条 */
.ws-stepper {
  display: flex; gap: 6px; background: var(--color-primary);
  border-radius: 14px; padding: 8px; margin-bottom: 16px;
}
.step-tab {
  flex: 1; border: none; background: transparent; cursor: pointer;
  display: flex; flex-direction: column; align-items: center; gap: 2px;
  padding: 6px 0; border-radius: 10px; transition: all 0.2s;
}
.step-ico { font-size: 18px; filter: grayscale(1) brightness(2); opacity: 0.7; }
.step-label { font-size: 13px; color: rgba(255, 255, 255, 0.8); }
.step-tab.active { background: rgba(255, 255, 255, 0.92); }
.step-tab.active .step-ico { filter: none; opacity: 1; }
.step-tab.active .step-label { color: var(--color-primary); font-weight: 700; }

/* 主卡片 */
.ws-hero { text-align: center; padding: 16px 12px; background: #fffaf0; border-radius: 16px; position: relative; margin-bottom: 14px; }
.ws-word { font-size: 40px; font-weight: 800; color: #e08a00; letter-spacing: 1px; }
.ws-phonetic { font-size: 16px; color: var(--text-tertiary); margin-top: 2px; }
.ws-play { position: absolute; top: 12px; right: 12px; width: var(--touch-target); height: var(--touch-target); color: #e08a00 !important; }
.ws-meaning { font-size: 20px; color: var(--text-primary); text-align: center; margin-bottom: 14px; line-height: 1.5; }
.ws-loading-mods { text-align: center; color: var(--text-tertiary); padding: 24px; }
.ws-lite-mods { background: var(--bg-secondary); border-radius: 12px; padding: 14px 16px; }
.lm-row { display: flex; align-items: baseline; gap: 8px; font-size: 16px; color: var(--text-primary); line-height: 1.7; }
.lm-row + .lm-row { margin-top: 8px; }
.lm-tag { flex: none; font-size: 12px; color: #e08a00; border: 1px solid currentColor; border-radius: 6px; padding: 1px 6px; }
.lm-play { border: none; background: transparent; font-size: 16px; cursor: pointer; }
.lm-tip { margin: 10px 0 0; font-size: 13px; color: var(--text-tertiary); }
.ask-entry {
  display: flex; align-items: center; justify-content: center; gap: 6px;
  margin-top: 14px; color: #b5651d; font-size: 14px; cursor: pointer;
}

/* 读 */
.ws-read { text-align: center; }
.read-btns { display: flex; gap: 12px; justify-content: center; margin-bottom: 20px; }
.read-play { height: 52px; font-size: 17px; }
.read-play.slow { color: #e08a00; }
.decode-cards { margin-top: 8px; }
.dc-syllable { font-size: 26px; font-weight: 700; color: var(--color-primary); letter-spacing: 2px; margin-bottom: 14px; }
.dc-row { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; }
.decode-card {
  border: 1.5px solid #d1e7dd; background: #f6fcef; border-radius: 12px;
  padding: 8px 12px; cursor: pointer; min-width: 56px; transition: transform 0.1s;
}
.decode-card:active { transform: scale(0.95); }
.dc-letters { font-size: 22px; font-weight: 800; color: #2c7a3f; }
.dc-sound { font-size: 14px; color: var(--text-secondary); margin-top: 2px; }
.read-tip { color: var(--text-tertiary); font-size: 14px; margin-top: 16px; }

/* 拼 / 写 */
.ws-spell, .ws-write { text-align: center; }
.spell-hint { font-size: 24px; font-weight: 700; color: var(--color-primary); letter-spacing: 2px; margin-bottom: 18px; }
.write-prompt { margin-bottom: 18px; }
.write-meaning { font-size: 22px; color: var(--text-primary); font-weight: 600; }
.write-play { color: #e08a00 !important; margin-top: 6px; }
.spell-slots { display: flex; flex-wrap: wrap; gap: 6px; justify-content: center; margin-bottom: 16px; }
.slot {
  width: 34px; height: 42px; line-height: 42px; border-radius: 8px;
  border: 1.5px dashed #cbd5e1; font-size: 22px; font-weight: 700; color: var(--text-primary);
}
.slot.filled { border-style: solid; border-color: var(--color-primary); background: #f0f7ff; }
.slot.ok { border-color: #67c23a; background: #f0f9eb; color: #529b2e; }
.spell-input, .write-input {
  width: 100%; max-width: 320px; padding: 12px 14px; font-size: 20px; text-align: center;
  border: 1.5px solid #e5e7eb; border-radius: 12px; outline: none; letter-spacing: 2px;
}
.spell-input:focus, .write-input:focus { border-color: var(--color-primary); }
.spell-actions { margin-top: 16px; }
.spell-result { margin-top: 14px; font-size: 17px; font-weight: 600; }
.spell-result.ok { color: #67c23a; }
.spell-result.no { color: #f56c6c; }

/* 底部导航 */
.ws-nav {
  position: fixed; bottom: 0; left: 0; right: 0;
  display: flex; justify-content: center; align-items: center; gap: 12px;
  padding: 12px 16px; background: white; box-shadow: 0 -2px 8px rgba(0, 0, 0, 0.06);
}
.ws-know.on { background: var(--color-primary); color: white; border-color: var(--color-primary); }

@media (max-width: 480px) {
  .ws-word { font-size: 34px; }
  .step-label { font-size: 12px; }
}
</style>

<style scoped>
.ws-flip-toolbar { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 16px; color: var(--text-secondary); }
.ws-flip-toolbar button { min-height: 48px; padding: 10px 16px; border: 1px solid var(--color-primary); border-radius: 12px; color: var(--color-primary); background: var(--bg-primary); font-size: 16px; cursor: pointer; }
</style>

<style scoped>
.ws-language-content { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); align-items: start; gap: 14px; margin: 14px 0; }
.ws-language-section { min-width: 0; padding: 16px 18px; border: 1px solid var(--border-color, #e5e7eb); border-radius: 16px; background: var(--bg-primary); }
.ws-language-section h3 { margin: 0 0 10px; font-size: 14px; color: var(--text-secondary); font-weight: 600; }
.ws-language-row { padding: 8px 0; font-size: 18px; line-height: 1.65; color: var(--text-primary); overflow-wrap: anywhere; border-top: 1px solid var(--border-color, #edf0f2); }
.ws-language-row p { margin: 6px 0 0; font-size: 16px; color: var(--text-secondary); }
.ws-language-row small { color: var(--text-tertiary); margin-right: 10px; }
.ws-pos { font-size: 14px; color: var(--color-primary); margin-right: 8px; }
.ws-audio { display: inline-flex; align-items: center; justify-content: center; min-width: 44px; min-height: 44px; border: 0; border-radius: 12px; background: transparent; cursor: pointer; vertical-align: middle; }
.ws-extra { margin: 20px 0; }
.ws-extra summary { padding: 16px; cursor: pointer; color: var(--text-secondary); font-size: 14px; }
@media (max-width: 600px) { .ws-language-section { padding: 16px; } .ws-language-row { font-size: 17px; } }
</style>

<style scoped>
.ws-language-section:last-child:nth-child(odd) { grid-column: 1 / -1; }
@media (max-width: 600px) { .ws-language-content { grid-template-columns: minmax(0, 1fr); } }
</style>

<style scoped>
.study-card { box-sizing: border-box; border: 1px solid #dfd0bb; border-radius: 24px; background: #fffcf5; box-shadow: 0 8px 26px #5c40200d; overflow: hidden; }
.study-card-front { min-height: 330px; padding: 22px 28px 30px; cursor: pointer; text-align: center; }
.study-card-front:focus-visible { outline: 3px solid var(--color-primary); outline-offset: 3px; }
.study-card-label { display: flex; justify-content: space-between; gap: 12px; font-size: 13px; color: #8a7357; }
.study-card-label span { font-size: 12px; }
.study-card-word { margin-top: 30px; font-size: clamp(40px, 6vw, 64px); font-weight: 800; color: #a35c2b; overflow-wrap: anywhere; }
.study-card-sound { display: flex; align-items: center; justify-content: center; color: var(--text-secondary); font-size: 18px; }
.study-card-phrases { display: flex; justify-content: center; flex-wrap: wrap; gap: 4px 28px; margin-top: 22px; padding-top: 18px; border-top: 1px solid #e8dece; font-size: 20px; color: var(--text-primary); }
.study-card-back { padding: 18px; background: var(--bg-primary); }
.study-detail-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.study-detail-head strong { font-size: 28px; color: #a35c2b; margin-right: 12px; }
.study-detail-head span { font-size: 15px; color: var(--text-secondary); }
.study-card-return { min-height: 44px; padding: 6px 14px; border: 1px solid #dfd0bb; border-radius: 10px; background: #fffcf5; color: #965a32; cursor: pointer; }
.study-detail-meaning { margin: 4px 0 14px; font-size: 18px; color: var(--text-primary); }
.study-ask { border: 0; background: transparent; color: var(--color-primary); min-height: 44px; cursor: pointer; }
.word-flip-enter-active, .word-flip-leave-active { transition: opacity .12s, transform .12s; }
.word-flip-enter-from, .word-flip-leave-to { opacity: 0; transform: perspective(1000px) rotateY(12deg); }
@media (prefers-reduced-motion: reduce) { .word-flip-enter-active, .word-flip-leave-active { transition: none; } }
@media(max-width:600px) { .study-card-front { padding: 18px; } .study-card-back { padding: 12px; } }
</style>

<style scoped>
.study-card-back { padding: 14px 18px; cursor: pointer; }
.study-detail-head strong { font-size: 26px; }
.study-detail-meaning { margin: 0 0 8px; font-size: 17px; }
.study-card-back:focus-visible { outline: 3px solid var(--color-primary); outline-offset: 3px; }
@media(max-width:600px) { .study-card-back { padding: 12px; } }
</style>

<style scoped>
.study-card-back { padding: 20px 26px; }
.study-detail-head { padding-bottom: 4px; }
.study-detail-meaning { padding-bottom: 14px; margin: 0; border-bottom: 1px solid var(--border-color, #e9e5df); }
.study-detail-head strong { color: var(--text-primary); }
@media(max-width:600px) { .study-card-back { padding: 16px; } }
</style>
