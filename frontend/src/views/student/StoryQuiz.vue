<template>
  <div class="story-quiz" v-loading="loading">
    <template v-if="!loading && questions.length">
      <!-- 答题中 -->
      <template v-if="!finished">
        <div class="quiz-head">
          <div class="quiz-progress-text">第 {{ currentIndex + 1 }} / {{ questions.length }} 题</div>
          <el-progress
            :percentage="Math.round(((currentIndex + 1) / questions.length) * 100)"
            :stroke-width="6"
            :show-text="false"
            color="var(--color-primary)"
          />
        </div>

        <div class="quiz-card">
          <div class="question-hint">{{ currentQuestion.hint }}</div>
          <div class="question-stem" :class="{ 'stem-char': currentQuestion.type !== 'pinyin2char' }">
            {{ currentQuestion.stem }}
          </div>

          <div class="option-list">
            <div
              v-for="(option, index) in currentQuestion.options"
              :key="index"
              class="option-item"
              :class="optionClass(option)"
              @click="choose(option, $event)"
            >
              <span class="option-index">{{ 'ABCD'[index] }}</span>
              <span class="option-text">{{ option }}</span>
              <el-icon v-if="answered && option === currentQuestion.answer" class="option-mark correct">
                <CircleCheck />
              </el-icon>
              <el-icon v-else-if="answered && option === selected" class="option-mark wrong">
                <CircleClose />
              </el-icon>
            </div>
          </div>

          <div v-if="answered" class="feedback">
            <div class="feedback-title" :class="lastCorrect ? 'ok' : 'no'">
              {{ lastCorrect ? '答对了！' : `正确答案：${currentQuestion.answer}` }}
            </div>
            <div v-if="currentQuestion.detail.meaning" class="feedback-detail">
              {{ currentQuestion.detail.character }}：{{ currentQuestion.detail.meaning }}
            </div>
            <el-button type="primary" round class="next-btn" @click="goNext">
              {{ currentIndex === questions.length - 1 ? '看结果' : '下一题' }}
            </el-button>
          </div>
        </div>
      </template>

      <!-- 结果页 -->
      <div v-else class="quiz-result">
        <div class="result-hero">
          <div class="result-score">{{ correctCount }}<span class="result-total">/{{ questions.length }}</span></div>
          <div class="result-text">
            这篇故事你掌握了 {{ masteredChars.length }}/{{ uniqueChars.length }} 个字
          </div>
        </div>

        <div v-if="wrongChars.length" class="result-block">
          <div class="block-title">需要再练练这些字</div>
          <div class="wrong-list">
            <div v-for="char in wrongChars" :key="char.id" class="wrong-item">
              <div class="wrong-char">{{ char.character }}</div>
              <div class="wrong-info">
                <div class="wrong-pinyin">{{ char.pinyin }}</div>
                <div class="wrong-meaning">{{ char.meaning }}</div>
              </div>
            </div>
          </div>
        </div>

        <div v-else class="result-block all-good">
          <el-icon :size="28"><CircleCheck /></el-icon>
          <span>全部答对，太棒了！</span>
        </div>

        <div class="result-actions">
          <el-button round @click="router.push('/student/character-book')">去识字本复习</el-button>
          <el-button type="primary" round @click="router.push('/student/literacy')">回识字乐园</el-button>
        </div>
      </div>
    </template>

    <el-empty
      v-else-if="!loading"
      description="这篇故事没有可用于出题的生字"
    >
      <el-button type="primary" @click="router.push('/student/stories')">返回</el-button>
    </el-empty>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { CircleCheck, CircleClose } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { getStoryDetail, submitStoryQuiz } from '@/api/characters'
import type { DistractorChar, QuizResultItem, StoryCharacterDetail } from '@/api/characters'
import { useAnswerFeedback } from '@/composables/useAnswerFeedback'

type QuestionType = 'char2pinyin' | 'pinyin2char' | 'word'

interface QuizQuestion {
  type: QuestionType
  hint: string
  stem: string
  options: string[]
  answer: string
  detail: StoryCharacterDetail
}

const MAX_QUESTIONS = 8
const OPTION_COUNT = 4

const route = useRoute()
const router = useRouter()

const loading = ref(false)
const questions = ref<QuizQuestion[]>([])
const uniqueChars = ref<StoryCharacterDetail[]>([])

const currentIndex = ref(0)
const selected = ref<string | null>(null)
const answered = ref(false)
const finished = ref(false)
const results = ref<QuizResultItem[]>([])
const fb = useAnswerFeedback()

const currentQuestion = computed(() => questions.value[currentIndex.value])
const lastCorrect = computed(() => selected.value === currentQuestion.value?.answer)
const correctCount = computed(() => results.value.filter((r) => r.is_correct).length)

/** 按字聚合：同一个字答错任一题即视为需复习 */
const wrongCharIds = computed(() => {
  const ids = new Set<string>()
  for (const item of results.value) {
    if (!item.is_correct) ids.add(item.character_id)
  }
  return ids
})

const wrongChars = computed(() => uniqueChars.value.filter((c) => wrongCharIds.value.has(c.id)))
const masteredChars = computed(() => uniqueChars.value.filter((c) => !wrongCharIds.value.has(c.id)))

function shuffle<T>(list: T[]): T[] {
  const arr = [...list]
  for (let i = arr.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[arr[i], arr[j]] = [arr[j], arr[i]]
  }
  return arr
}

/** 取声母，用于挑选更像的干扰项 */
function initial(pinyin?: string | null): string {
  return (pinyin || '').replace(/[^a-zA-Zü]/g, '').slice(0, 2)
}

/**
 * 挑干扰项：优先声母相同（更有区分度），不足时用随机项补齐
 */
function pickDistractors(
  correct: string,
  pool: string[],
  targetPinyin?: string | null,
  poolPinyins?: Map<string, string | null>
): string[] {
  const candidates = pool.filter((value) => value && value !== correct)
  const unique = Array.from(new Set(candidates))

  if (poolPinyins && targetPinyin) {
    const sameInitial = shuffle(
      unique.filter((value) => initial(poolPinyins.get(value)) === initial(targetPinyin))
    )
    const others = shuffle(unique.filter((value) => initial(poolPinyins.get(value)) !== initial(targetPinyin)))
    return [...sameInitial, ...others].slice(0, OPTION_COUNT - 1)
  }

  return shuffle(unique).slice(0, OPTION_COUNT - 1)
}

/**
 * 本地生成题目：三种题型轮换，全部为 4 选 1
 * 干扰项来自同年级同学期的其他生字（后端已随详情一并返回）
 */
function buildQuestions(chars: StoryCharacterDetail[], pool: DistractorChar[]): QuizQuestion[] {
  const pinyinPool = pool.map((c) => c.pinyin).filter(Boolean) as string[]
  const charPool = pool.map((c) => c.character)
  const wordPool = pool.flatMap((c) => c.words || [])

  const charPinyinMap = new Map<string, string | null>(pool.map((c) => [c.character, c.pinyin]))
  const pinyinSelfMap = new Map<string, string | null>(pinyinPool.map((p) => [p, p]))

  const types: QuestionType[] = ['char2pinyin', 'pinyin2char', 'word']
  const built: QuizQuestion[] = []

  chars.slice(0, MAX_QUESTIONS).forEach((char, index) => {
    let type = types[index % types.length]

    // 数据不足时退化到可用题型；无拼音也无组词则跳过该字
    if ((type === 'char2pinyin' || type === 'pinyin2char') && !char.pinyin) type = 'word'
    if (type === 'word' && !char.words?.length) {
      if (!char.pinyin) return
      type = 'char2pinyin'
    }

    if (type === 'char2pinyin' && char.pinyin) {
      const distractors = pickDistractors(char.pinyin, pinyinPool, char.pinyin, pinyinSelfMap)
      if (distractors.length < OPTION_COUNT - 1) return
      built.push({
        type,
        hint: '这个字的拼音是？',
        stem: char.character,
        options: shuffle([char.pinyin, ...distractors]),
        answer: char.pinyin,
        detail: char,
      })
      return
    }

    if (type === 'pinyin2char' && char.pinyin) {
      const distractors = pickDistractors(char.character, charPool, char.pinyin, charPinyinMap)
      if (distractors.length < OPTION_COUNT - 1) return
      built.push({
        type,
        hint: '哪个字读这个音？',
        stem: char.pinyin,
        options: shuffle([char.character, ...distractors]),
        answer: char.character,
        detail: char,
      })
      return
    }

    // 组词题：选出含该字的正确组词
    if (char.words?.length) {
      const correct = char.words[0]
      const distractors = pickDistractors(
        correct,
        wordPool.filter((word) => !word.includes(char.character)),
      )
      if (distractors.length < OPTION_COUNT - 1) return
      built.push({
        type: 'word',
        hint: `哪个词里有「${char.character}」？`,
        stem: char.character,
        options: shuffle([correct, ...distractors]),
        answer: correct,
        detail: char,
      })
    }
  })

  return built
}

function optionClass(option: string) {
  if (!answered.value) return {}
  return {
    correct: option === currentQuestion.value.answer,
    wrong: option === selected.value && option !== currentQuestion.value.answer,
    disabled: true,
  }
}

function choose(option: string, e?: MouseEvent) {
  if (answered.value) return
  selected.value = option
  answered.value = true

  const question = currentQuestion.value
  const isCorrect = option === question.answer
  fb.judge(isCorrect, { anchor: (e?.currentTarget as HTMLElement) || null })

  results.value.push({
    character_id: question.detail.id,
    character: question.detail.character,
    question_type: question.type,
    is_correct: isCorrect,
  })
}

async function goNext() {
  if (currentIndex.value < questions.value.length - 1) {
    currentIndex.value++
    selected.value = null
    answered.value = false
    return
  }
  await submit()
}

async function submit() {
  try {
    await submitStoryQuiz(route.params.id as string, results.value)
    finished.value = true
    // 全对才放全屏彩纸
    fb.finish(correctCount.value === questions.value.length)
  } catch (error) {
    console.error('Failed to submit quiz:', error)
    ElMessage.error('提交失败，请重试')
  }
}

async function load() {
  loading.value = true
  try {
    const detail = await getStoryDetail(route.params.id as string)

    // 同一个字可能在故事里重复出现，按字去重后出题
    const seen = new Set<string>()
    uniqueChars.value = detail.character_details.filter((c) => {
      if (seen.has(c.character)) return false
      seen.add(c.character)
      return true
    })

    questions.value = buildQuestions(shuffle(uniqueChars.value), detail.distractor_pool)
  } catch (error) {
    console.error('Failed to load story for quiz:', error)
    ElMessage.error('加载小测失败')
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.story-quiz {
  max-width: 640px;
  margin: 0 auto;
  min-height: 60vh;
}

/* 顶部进度 */
.quiz-head {
  padding: 8px 0 16px;
}

.quiz-progress-text {
  font-size: 13px;
  color: #6b7280;
  margin-bottom: 8px;
}

/* 题卡 */
.quiz-card {
  background: var(--bg-primary);
  border-radius: 14px;
  padding: 24px 20px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.05);
}

.question-hint {
  font-size: 14px;
  color: #6b7280;
  text-align: center;
  margin-bottom: 12px;
}

.question-stem {
  font-size: 28px;
  font-weight: 600;
  color: #1f2937;
  text-align: center;
  margin-bottom: 24px;
}

.question-stem.stem-char {
  font-size: 60px;
  line-height: 1.2;
}

/* 选项 */
.option-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.option-item {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 52px;
  padding: 10px 14px;
  border: 2px solid #e5e7eb;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.15s ease;
  -webkit-tap-highlight-color: transparent;
}

.option-item:not(.disabled):active {
  border-color: var(--color-primary);
  background: #f5f7ff;
}

.option-item.correct {
  border-color: #67c23a;
  background: #f0f9eb;
}

.option-item.wrong {
  border-color: #f56c6c;
  background: #fef0f0;
}

.option-item.disabled {
  cursor: default;
}

.option-index {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: #f3f4f6;
  color: #6b7280;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  flex-shrink: 0;
}

.option-text {
  flex: 1;
  font-size: 18px;
  color: #1f2937;
}

.option-mark.correct {
  color: #67c23a;
}

.option-mark.wrong {
  color: #f56c6c;
}

/* 反馈 */
.feedback {
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px dashed #e5e7eb;
  text-align: center;
}

.feedback-title {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 6px;
}

.feedback-title.ok {
  color: #67c23a;
}

.feedback-title.no {
  color: #f56c6c;
}

.feedback-detail {
  font-size: 14px;
  color: #6b7280;
  margin-bottom: 14px;
}

.next-btn {
  min-width: 140px;
  min-height: 44px;
}

/* 结果页 */
.quiz-result {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.result-hero {
  background: var(--color-primary);
  color: white;
  border-radius: 14px;
  padding: 28px 20px;
  text-align: center;
}

.result-score {
  font-size: 44px;
  font-weight: 700;
  line-height: 1;
}

.result-total {
  font-size: 22px;
  opacity: 0.8;
}

.result-text {
  margin-top: 10px;
  font-size: 15px;
  opacity: 0.95;
}

.result-block {
  background: var(--bg-primary);
  border-radius: 14px;
  padding: 16px;
}

.result-block.all-good {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  color: #67c23a;
  font-size: 15px;
  padding: 24px 16px;
}

.block-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 12px;
}

.wrong-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.wrong-item {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 10px;
  background: #fef7f7;
  border-radius: 10px;
}

.wrong-char {
  width: 48px;
  height: 48px;
  border-radius: 8px;
  background: var(--bg-primary);
  border: 1px solid #fde2e2;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28px;
  font-weight: 600;
  color: #f56c6c;
  flex-shrink: 0;
}

.wrong-pinyin {
  font-size: 13px;
  color: var(--color-primary);
}

.wrong-meaning {
  font-size: 13px;
  color: #6b7280;
  margin-top: 2px;
}

.result-actions {
  display: flex;
  gap: 12px;
}

.result-actions .el-button {
  flex: 1;
  min-height: 44px;
}

@media (max-width: 768px) {
  .quiz-card {
    padding: 20px 16px;
  }

  .question-stem.stem-char {
    font-size: 52px;
  }

  .result-actions {
    padding-bottom: calc(8px + env(safe-area-inset-bottom));
  }
}
</style>
