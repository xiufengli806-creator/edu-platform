<template>
  <main class="power-up" :class="{ 'is-answering': question && !result }" v-loading="busy">
    <LearnHubHeader v-if="!question || result" :title="mistakeSessionId ? '英语错题练习' : 'Power Up 专项练习'" />
    <el-alert v-if="error" :title="error" type="error" :closable="false" show-icon />

    <template v-if="result">
      <section class="practice-card result-summary">
        <div>
          <h2>本轮成绩 <strong>{{ result.correct_count }} / {{ result.total_count }}</strong></h2>
          <p>答对 {{ result.correct_count }} 题 · 答错 {{ result.total_count - result.correct_count }} 题</p>
        </div>
        <div class="result-actions">
          <el-button v-if="!mistakeSessionId" @click="backToUnit">返回单元</el-button>
          <el-button v-if="mistakeSessionId || result.correct_count < result.total_count" @click="goToMistakes">
            {{ mistakeSessionId ? '返回英语错题本' : '查看英语错题本' }}
          </el-button>
        </div>
      </section>
      <nav class="words" aria-label="复盘题号">
        <el-button v-for="(item, index) in result.items" :key="index"
          :type="item.is_correct ? 'success' : 'danger'" :plain="reviewIndex !== index"
          :aria-current="reviewIndex === index ? 'step' : undefined" @click="reviewIndex = index"
        >{{ index + 1 }}</el-button>
      </nav>
      <section v-if="reviewItem" class="practice-card" :class="reviewItem.is_correct ? 'correct' : 'incorrect'">
        <div class="review-heading">
          <h3>{{ reviewIndex + 1 }}. {{ reviewItem.text }}</h3>
          <el-tag :type="reviewItem.is_correct ? 'success' : 'danger'">
            {{ reviewItem.is_correct ? '答对' : '答错' }}
          </el-tag>
        </div>
        <audio v-if="reviewItem.audio_id" :key="reviewItem.audio_id" :src="audioUrl(reviewItem.audio_id)"
          controls preload="none" aria-label="Replay the recording" />
        <dl class="detail-rows">
          <div v-if="reviewItem.transcript"><dt>录音原文</dt><dd>{{ reviewItem.transcript }}</dd></div>
          <div><dt>你的答案</dt><dd>{{ formatAnswer(reviewItem.student_answer) }}</dd></div>
          <div><dt>正确答案</dt><dd>{{ formatAnswer(reviewItem.correct_answer) }}</dd></div>
          <div><dt>解析</dt><dd>{{ reviewItem.explanation }}</dd></div>
        </dl>
      </section>
    </template>

    <template v-else-if="question">
      <header v-if="mistakeSessionId" class="practice-context"><strong>英语错题练习</strong></header>
      <header v-else-if="selectedUnit" class="practice-context">
        <strong>{{ selectedUnit.level }} · {{ selectedUnit.number ? `Unit ${selectedUnit.number}` : selectedUnit.title }}</strong>
        <span v-if="selectedUnit.number">{{ selectedUnit.title }}</span>
      </header>
      <div class="answer-layout">
        <section class="practice-card question-card" aria-labelledby="power-up-question">
          <header class="question-heading">
            <strong>第 {{ page + 1 }} 题</strong>
            <el-tag effect="plain">{{ question.type === 'choice' ? '单选题' : '组句' }}</el-tag>
          </header>
          <div :key="page" class="question-body" role="region" aria-label="题干与选项" tabindex="0">
            <h2 id="power-up-question">{{ question.text }}</h2>
            <audio v-if="question.audio_id" :key="question.audio_id" :src="audioUrl(question.audio_id)"
              controls preload="none" aria-label="Listen to the recording" />
            <el-radio-group v-if="question.type === 'choice'" v-model="selectedChoice" class="choices" aria-labelledby="power-up-question">
              <el-radio v-for="(option, index) in question.options" :key="option" :value="option">
                <span class="choice-letter" aria-hidden="true">{{ String.fromCharCode(65 + index) }}</span>
                <span>{{ option }}</span>
              </el-radio>
            </el-radio-group>
            <template v-else>
              <p>Choose the words in order. Click a word again to remove it.</p>
              <div class="words selected-words" aria-label="已选词组">
                <el-button v-for="word in orderedWords" :key="word" type="primary" plain @click="removeWord(word)">
                  {{ word }}
                </el-button>
                <span v-for="slot in question.options.length - orderedWords.length" :key="slot" class="word-slot" aria-hidden="true" />
                <span aria-hidden="true">?</span>
              </div>
              <div class="words word-bank" aria-label="待选词组">
                <el-button v-for="word in availableWords" :key="word" @click="addWord(word)">
                  {{ word }}
                </el-button>
              </div>
            </template>
          </div>
          <div class="actions">
            <el-button :disabled="page === 0 || busy" @click="page--">上一题</el-button>
            <el-button v-if="page < questions.length - 1" type="primary" :disabled="busy" @click="page++">
              下一题
            </el-button>
            <el-button v-else type="primary" :disabled="answeredCount !== questions.length || busy" @click="submit">
              交卷
            </el-button>
          </div>
        </section>
        <aside class="practice-card answer-sheet">
          <header class="sheet-heading">
            <h2>答题卡</h2>
            <span>已答 {{ answeredCount }} / {{ questions.length }}</span>
          </header>
          <el-progress :percentage="100 * answeredCount / questions.length" />
          <nav class="question-grid" aria-label="跳转题目">
            <el-button v-for="(_, index) in questions" :key="index"
              :class="{ 'current-question': page === index, 'answered-question': isAnswered(index) }"
              :aria-current="page === index ? 'step' : undefined"
              :title="isAnswered(index) ? '已答' : '未答'" @click="page = index"
            >{{ index + 1 }}</el-button>
          </nav>
          <div class="sheet-legend">
            <span><i class="current-question" />当前题</span>
            <span><i class="answered-question" />已答</span>
            <span><i />未答</span>
          </div>
          <p class="sheet-note">答完 {{ questions.length }} 题后可交卷</p>
        </aside>
      </div>
    </template>

    <template v-else-if="!mistakeSessionId">
      <section v-if="units.length" class="practice-card">
        <div class="unit-filters">
          <div>
            <label for="power-up-level">级别</label>
            <el-select id="power-up-level" v-model="level" @change="chooseFirstUnit">
              <el-option v-for="option in levels" :key="option" :label="option" :value="option" />
            </el-select>
          </div>
          <div>
            <label for="power-up-unit">单元</label>
            <el-select id="power-up-unit" v-model="unitId" @change="loadStats">
              <el-option v-for="unit in levelUnits" :key="unit.id" :value="unit.id" :label="unit.number ? `Unit ${unit.number}` : unit.title" />
            </el-select>
          </div>
        </div>
        <div v-if="selectedUnit" class="unit-hero">
          <div>
            <h2>{{ selectedUnit.title }}</h2>
            <p v-if="unitIntro">{{ unitIntro.summary }}</p>
            <el-button type="primary" :disabled="busy" @click="start">{{ stats?.has_pending_round ? '继续练习' : '开始练习' }}</el-button>
            <p v-if="unitIntro" class="round-format">每轮 10 题 · 9 道单选 · 1 道组句 · 含听力和阅读</p>
          </div>
          <el-icon v-if="unitIntro" class="unit-icon" aria-hidden="true"><Notebook /></el-icon>
        </div>
      </section>

      <section v-if="unitIntro" class="practice-card">
        <h2>本单元练什么</h2>
        <dl class="detail-rows unit-topics">
          <div v-for="topic in unitIntro.topics" :key="topic[0]"><dt>{{ topic[0] }}</dt><dd>{{ topic[1] }}</dd></div>
        </dl>
      </section>

      <section v-if="stats" class="practice-card">
        <h2>单元统计</h2>
        <div class="unit-stats">
          <div><span>已交卷</span><strong>{{ stats.rounds }} 轮</strong></div>
          <div><span>累计正确率</span><strong>{{ stats.accuracy === null ? '暂无' : `${stats.accuracy}%` }}</strong></div>
        </div>
        <h3 class="history-heading">历史答卷</h3>
        <p v-if="!stats.recent.length">交卷后可在这里回看答卷。</p>
        <div v-for="attempt in stats.recent" :key="attempt.id" class="attempt">
          <span>{{ new Date(attempt.submitted_at + 'Z').toLocaleString() }}</span>
          <el-button text type="primary" @click="openResult(attempt.id)">
            查看成绩 {{ attempt.correct_count }} / {{ attempt.total_count }}
          </el-button>
        </div>
      </section>
    </template>
  </main>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Notebook } from '@element-plus/icons-vue'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'
import request from '@/utils/request'

type Answer = string | string[]
type Unit = { id: string; level: string; number: number; title: string }
type Question = { text: string; type: 'choice' | 'ordering'; options: string[]; audio_id?: string }
type Score = { total_count: number; correct_count: number }
interface Result extends Score {
  items: {
    text: string
    student_answer: Answer
    correct_answer: Answer
    is_correct: boolean
    explanation: string
    audio_id?: string
    transcript?: string
  }[]
}
type PracticeRound = { session_id: string; questions: Question[] }
interface Stats {
  rounds: number
  has_pending_round?: boolean
  accuracy: number | null
  recent: (Score & { id: string; submitted_at: string })[]
}

const recordings = import.meta.glob<string>('../../../../docs/power-up/pu0-listening/*.m4a', {
  eager: true,
  query: '?url',
  import: 'default',
})
function audioUrl(id: string) {
  if (/^pu[01]-(?:u[1-9]|hello)-\d{2}$/.test(id)) {
    return new URL(`/uploads/power-up/${id}.m4a`, request.defaults.baseURL || window.location.origin).href
  }
  return recordings[`../../../../docs/power-up/pu0-listening/${id}.m4a`]
}

const route = useRoute()
const router = useRouter()
const mistakeSessionId = computed(() => typeof route.query.mistakeSession === 'string' ? route.query.mistakeSession : '')
const units = ref<Unit[]>([])
const level = ref('')
const unitId = ref('')
const stats = ref<Stats>()
const questions = ref<Question[]>([])
const answers = ref<Answer[]>([])
const sessionId = ref('')
const page = ref(0)
const result = ref<Result>()
const reviewIndex = ref(0)
const reviewItem = computed(() => result.value?.items[reviewIndex.value])
const busy = ref(false)
const error = ref('')

const levels = computed(() => [...new Set(units.value.map(unit => unit.level))])
const levelUnits = computed(() => units.value.filter(unit => unit.level === level.value))
const selectedUnit = computed(() => levelUnits.value.find(unit => unit.id === unitId.value))
const unitIntros: Record<string, { summary: string; topics: [string, string][] }> = {
  'PU1-HELLO': {
    summary: '练习问候、数数和辨认颜色',
    topics: [['数字', 'one to ten'], ['颜色', 'pink · purple · grey · brown'], ['问候', 'Hello! · I’m …']],
  },
  'PU1-U1': {
    summary: '认识教室物品，练习问答位置',
    topics: [['教室物品', 'pencil · rubber · ruler'], ['位置表达', 'in · on · under'], ['课堂问答', 'Where is …? · Open your book.']],
  },
  'PU1-U2': {
    summary: '练习介绍家人并描述外貌',
    topics: [['家人', 'grandmother · brother · sister'], ['人物问答', 'Who is she? · He is …'], ['外貌', 'Have you got …? · brown hair']],
  },
  'PU1-U3': {
    summary: '练习描述农场动物和身体特征',
    topics: [['农场动物', 'cow · donkey · goat · duck'], ['特征', 'long ears · short tail · small feet'], ['有或没有', 'Has it got …? · It hasn’t got …']],
  },
  'PU1-U4': {
    summary: '练习说饮食喜好、礼貌索要和提供食物',
    topics: [['食物和饮品', 'chocolate · salad · lemonade'], ['喜好', 'I like … · Do you like …?'], ['礼貌问答', 'Can I have …? · Would you like …?']],
  },
  'PU1-U5': {
    summary: '练习询问玩具归属和想要的生日礼物',
    topics: [['玩具', 'kite · robot · teddy · board game'], ['归属', 'Whose …? · his · her · their'], ['想要什么', 'What does he want?']],
  },
  'PU1-U6': {
    summary: '练习介绍出游时看到的交通工具、场所和动物',
    topics: [['交通和地点', 'lorry · train · bus stop · zoo'], ['动物', 'giraffe · elephant · zebra'], ['介绍和提议', 'There is … · Are there …? · Let’s …']],
  },
  'PU1-U7': {
    summary: '练习描述正在做的活动，并询问能否参加',
    topics: [['运动和爱好', 'play tennis · ride a bike · play the guitar'], ['正在做什么', 'What are you doing?'], ['请求许可', 'Can we …? · Yes, you can.']],
  },
  'PU1-U8': {
    summary: '练习描述家里的房间、物品和自己会做的事',
    topics: [['房间与物品', 'dining room · mirror · lamp'], ['位置', 'on the wall · next to the door'], ['能力', 'Can you …? · I can …']],
  },
  'PU1-U9': {
    summary: '练习说衣物、听懂指令，并谈论喜欢的度假活动',
    topics: [['衣物', 'hat · boots · sunglasses'], ['指令', 'Pick up … · Put … away'], ['度假活动', 'enjoy taking photos · So do I.']],
  },
  'PU0-HELLO': {
    summary: '练习见面打招呼、认颜色和数到六',
    topics: [['数字', 'one · two · three · four · five · six'], ['颜色', 'blue · red · green · yellow · orange · purple'], ['见面问候', 'Hello! · I’m …']],
  },
  'PU0-U1': {
    summary: '练习介绍家人和朋友，询问姓名与年龄',
    topics: [['家人和朋友', 'mum · dad · brother · sister'], ['自我介绍', 'My name is … · I’m …'], ['年龄问答', 'How old are you? · How old is she?']],
  },
  'PU0-U2': {
    summary: '练习描述学校用品，询问物品在哪里',
    topics: [['学校用品', 'book · pencil · crayon · bag'], ['物品问答', 'What are they? · Are they books?'], ['方位', 'in the bag · on the table · under the chair']],
  },
  'PU0-U3': {
    summary: '练习在买食物的场景中说名称、数量和位置',
    topics: [['食物', 'apple · carrot · egg · rice'], ['有多少', 'There is … · There are …'], ['数量问答', 'How many … are there?']],
  },
  'PU0-U4': {
    summary: '练习介绍家里的房间、物品和有什么食物',
    topics: [['房间', 'bedroom · kitchen · living room'], ['有或没有', 'have got some … · haven’t got any …'], ['形状', 'circle · triangle · square · rectangle']],
  },
  'PU0-U5': {
    summary: '练习描述身体部位和外貌，并说出日常清洁动作',
    topics: [['身体部位', 'eyes · ears · legs · mouth'], ['外貌问答', 'Have you got …? · Has she got …?'], ['日常清洁', 'wash my hands · brush my teeth']],
  },
  'PU0-U6': {
    summary: '练习问答玩具喜好、位置和制作材料',
    topics: [['玩具', 'teddy · doll · train · board game'], ['喜好问答', 'Do you like …? · My favourite toy'], ['制作材料', 'made of paper · made of metal']],
  },
  'PU0-U7': {
    summary: '练习描述运动能力和正在进行的活动',
    topics: [['运动', 'swim · climb · jump · play football'], ['能力问答', 'Can you …? · Yes, I can.'], ['正在做什么', 'What are you doing? · I’m playing the piano.']],
  },
  'PU0-U8': {
    summary: '描述正在做的活动，练习问答天气',
    topics: [['活动短语', 'catch a ball · take a photo'], ['天气', 'sunny · cloudy · windy'], ['正在做什么', 'What are they doing?']],
  },
  'PU0-U9': {
    summary: '认识衣物和农场动物，练习表达想要的物品',
    topics: [['衣物', 'jacket · jeans · socks'], ['农场和位置', 'goat · duck · under the tree'], ['日常问答', 'Do you want …? · Have you got …?']],
  },
}
const unitIntro = computed(() => unitIntros[unitId.value])
const unitPath = computed(() => `/api/v1/power-up/units/${mistakeSessionId.value ? 'mistakes' : unitId.value}`)
const question = computed(() => questions.value[page.value])
const selectedChoice = computed({
  get() {
    const answer = answers.value[page.value]
    return typeof answer === 'string' ? answer : ''
  },
  set(answer: string) {
    answers.value[page.value] = answer
  },
})
const orderedWords = computed(() => {
  const answer = answers.value[page.value]
  return Array.isArray(answer) ? answer : []
})
const availableWords = computed(() => question.value?.options.filter(word => !orderedWords.value.includes(word)))
const answeredCount = computed(() => questions.value.filter((_, index) => isAnswered(index)).length)

function isAnswered(index: number) {
  const answer = answers.value[index]
  return Array.isArray(answer) ? answer.length === questions.value[index].options.length : Boolean(answer)
}

function addWord(word: string) {
  answers.value[page.value] = [...orderedWords.value, word]
}

function removeWord(word: string) {
  answers.value[page.value] = orderedWords.value.filter(item => item !== word)
}

function formatAnswer(answer: Answer) {
  return Array.isArray(answer) ? `${answer.join(' ')}?` : answer
}

async function run(action: () => Promise<void>, message: string) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await action()
  } catch {
    error.value = message
  } finally {
    busy.value = false
  }
}

async function refreshStats() {
  if (!unitId.value) return
  stats.value = (await request.get<Stats>(`${unitPath.value}/stats`, { silentErrors: true })).data
}

function loadStats() {
  stats.value = undefined
  return run(refreshStats, '单元统计加载失败。')
}

function chooseFirstUnit() {
  unitId.value = levelUnits.value[0]?.id ?? ''
  return loadStats()
}

const draftKey = computed(() => `powerup-draft:${sessionId.value}`)
watch([answers, page], () => {
  if (!sessionId.value || !questions.value.length || result.value) return
  try {
    localStorage.setItem(draftKey.value, JSON.stringify({ answers: answers.value, page: page.value }))
  } catch {
    // The open round remains available if browser storage is unavailable.
  }
}, { deep: true })

function loadRound(round: PracticeRound) {
  sessionId.value = round.session_id
  questions.value = round.questions
  answers.value = round.questions.map(item => item.type === 'choice' ? '' : [])
  page.value = 0
  try {
    const stored = localStorage.getItem(draftKey.value)
    if (!stored) return
    const draft = JSON.parse(stored)
    if (Array.isArray(draft.answers) && draft.answers.length === round.questions.length) {
      answers.value = draft.answers
    }
    if (Number.isInteger(draft.page) && draft.page >= 0 && draft.page < round.questions.length) {
      page.value = draft.page
    }
  } catch {
    // Restart the draft on this device if the stored copy is unavailable.
  }
}

function goToMistakes() {
  return router.push({ path: '/student/mistakes', query: { subject: 'EN' } })
}

function start() {
  return run(async () => {
    const { data } = await request.post<PracticeRound>(
      `${unitPath.value}/sessions?version=2`, {}, { silentErrors: true },
    )
    loadRound(data)
  }, '练习加载失败，请重试。')
}

function submit() {
  if (answeredCount.value !== questions.value.length) return
  return run(async () => {
    reviewIndex.value = 0
    result.value = (await request.post<Result>(`${unitPath.value}/submit`, {
      session_id: sessionId.value,
      answers: answers.value,
    }, { silentErrors: true })).data
    try {
      localStorage.removeItem(draftKey.value)
    } catch {
      // Submission is already saved on the server.
    }
  }, '交卷请求未完成，请重试。')
}

function openResult(id: string) {
  return run(async () => {
    reviewIndex.value = 0
    result.value = (await request.get<Result>(`${unitPath.value}/sessions/${id}`, { silentErrors: true })).data
  }, '成绩加载失败，请重试。')
}

function backToUnit() {
  result.value = undefined
  questions.value = []
  return loadStats()
}

onMounted(() => run(async () => {
  if (mistakeSessionId.value) {
    const { data } = await request.get<PracticeRound | { result: Result }>(
      `/api/v1/power-up/mistake-sessions/${mistakeSessionId.value}`, { silentErrors: true },
    )
    if ('result' in data) result.value = data.result
    else loadRound(data)
    return
  }
  units.value = (await request.get<Unit[]>('/api/v1/power-up/units', { silentErrors: true })).data
  level.value = levels.value[0] ?? ''
  unitId.value = levelUnits.value[0]?.id ?? ''
  await refreshStats()
}, mistakeSessionId.value ? '错题练习加载失败，请重试。' : 'Power Up 单元或统计加载失败。'))
</script>

<style scoped>
.power-up {
  max-width: 780px;
  margin: 0 auto;
  padding: 0 16px 24px;
}
.practice-card {
  margin-top: 16px;
  padding: 20px;
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-light);
  border-radius: 12px;
}
.practice-card h2, .practice-card h3 {
  margin: 0 0 12px;
  white-space: pre-line;
}
.unit-filters, .unit-stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}
.unit-filters label {
  display: block;
  margin-bottom: 6px;
  font-weight: 600;
}
.unit-hero, .result-summary, .review-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.unit-hero {
  margin-top: 16px;
  padding: 20px;
  border-radius: 12px;
  background: linear-gradient(115deg, var(--el-color-primary-light-9), var(--el-color-success-light-9));
}
.unit-hero p, .result-summary p {
  margin: 0 0 12px;
}
.unit-hero .round-format {
  margin: 12px 0 0;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.unit-icon {
  font-size: clamp(34px, 9vw, 82px);
  color: var(--el-color-primary);
  flex-shrink: 0;
}
.unit-stats > div {
  display: grid;
  gap: 4px;
  padding: 12px;
  border-radius: 8px;
  background: var(--el-color-primary-light-9);
}
.unit-stats > div:nth-child(2) {
  background: var(--el-color-success-light-9);
}
.unit-stats strong, .result-summary strong {
  font-size: 1.4em;
  color: var(--el-color-primary);
}
.practice-card .history-heading {
  margin-top: 18px;
}
.detail-rows {
  margin: 0;
}
.detail-rows > div {
  display: grid;
  grid-template-columns: 5em minmax(0, 1fr);
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid var(--el-border-color-lighter);
}
.detail-rows > div:last-child {
  border-bottom: 0;
}
.detail-rows dt {
  font-weight: 600;
}
.detail-rows dd {
  margin: 0;
  overflow-wrap: anywhere;
}
.result-actions { display: flex; flex-wrap: wrap; gap: 8px; }
.result-actions .el-button { margin: 0; }
.result-summary {
  background: var(--el-color-primary-light-9);
}
.review-heading {
  align-items: flex-start;
}
.correct {
  border-color: var(--el-color-success-light-5);
}
.incorrect {
  border-color: var(--el-color-danger-light-5);
}
.question-heading {
  margin-top: 16px;
}
.question-heading h2 {
  margin-top: 8px;
}
.word-bank {
  min-height: 56px;
  padding: 8px;
  border-radius: 8px;
  background: var(--el-fill-color-light);
}
.word-slot {
  width: 64px;
  height: 32px;
  border: 1px dashed var(--el-border-color-darker);
  border-radius: 6px;
}
.actions {
  justify-content: space-between;
}
.choices {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
}
.choices :deep(.el-radio) {
  white-space: normal;
  height: auto;
  min-height: 36px;
}
.words, .actions, .attempt {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 12px;
}
.words .el-button, .actions .el-button {
  margin-left: 0;
}

.is-answering { max-width: 1350px; }
.practice-context {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 14px;
  padding: 14px 0;
  border-bottom: 1px solid var(--el-border-color);
}
.practice-context strong {
  padding-inline-start: 10px;
  border-inline-start: 4px solid var(--el-color-primary);
}
.answer-layout {
  display: grid;
  grid-template-columns: minmax(0, 2.2fr) minmax(240px, 1fr);
  align-items: start;
  gap: 16px;
}
.question-card {
  box-sizing: border-box;
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto;
  block-size: clamp(350px, calc(100vh - 195px), 550px);
  block-size: clamp(350px, calc(100svh - 195px), 550px);
}
.question-body {
  overflow-y: auto;
  overscroll-behavior-y: contain;
  scrollbar-gutter: stable;
}
.question-body:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: -2px;
}
audio { width: 100%; max-width: 360px; margin-bottom: 12px; }
.question-card h2 { margin: 20px 0; }
.question-card .question-heading, .sheet-heading {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 12px;
  margin: 0;
}
.question-card .question-heading { padding-bottom: 14px; border-bottom: 1px solid var(--el-border-color-light); }
.sheet-heading { justify-content: space-between; margin-bottom: 12px; }
.sheet-heading h2 { margin: 0; }
.choices { gap: 10px; }
.choices :deep(.el-radio) {
  width: 100%;
  justify-content: space-between;
  flex-direction: row-reverse;
  gap: 14px;
  padding: 12px;
  margin: 0;
  min-height: 52px;
  box-sizing: border-box;
  border: 1px solid var(--el-border-color);
  border-radius: 8px;
}
.choices :deep(.el-radio.is-checked) {
  border-color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
}
.choices :deep(.el-radio__label) {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0;
  font-size: 16px;
}
.choice-letter {
  min-width: 28px;
  padding: 3px;
  text-align: center;
  border: 1px solid var(--el-border-color);
  border-radius: 5px;
}
.question-card .actions {
  margin-top: 12px;
  padding-top: 14px;
  border-top: 1px solid var(--el-border-color-light);
}
.question-card .actions .el-button { min-inline-size: 84px; }
.question-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 8px;
  margin: 18px 0;
}
.question-grid .el-button { margin: 0; padding: 0; min-height: 40px; }
.sheet-legend { display: flex; flex-wrap: wrap; gap: 8px 14px; font-size: 13px; }
.sheet-legend span { display: inline-flex; align-items: center; gap: 5px; }
.sheet-legend i { width: 14px; height: 14px; border: 1px solid var(--el-border-color); border-radius: 4px; }
.answer-sheet .answered-question { background: var(--el-fill-color-dark); }
.answer-sheet .current-question {
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border-color: var(--el-color-primary);
}
.sheet-note {
  margin: 18px 0 0;
  padding-top: 12px;
  border-top: 1px solid var(--el-border-color-light);
  color: var(--el-text-color-secondary);
}
@media (max-width: 760px) {
  .answer-layout { grid-template-columns: minmax(0, 1fr); gap: 0; }
  .question-card {
    block-size: clamp(320px, 58vh, 510px);
    block-size: clamp(320px, 58svh, 510px);
  }
}
</style>
