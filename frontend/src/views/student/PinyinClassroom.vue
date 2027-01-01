<template>
  <div class="pinyin-classroom" data-subject="literacy">
    <template v-if="view === 'hub'">
      <section class="paper-hero">
        <div class="hero-copy">
          <span class="eyebrow">识字乐园 · 拼音小课堂</span>
          <h1>先听会，再读准，<br><em>最后拼出来。</em></h1>
          <p>每天一小课，把声母、韵母和声调练成好习惯。</p>
          <button class="hero-action" type="button" @click="openLesson(recommendedLesson)">
            {{ completedLessonIds.length ? '继续学习' : '开始第一课' }}
            <el-icon><Right /></el-icon>
          </button>
        </div>
        <div class="tone-orbit" aria-hidden="true">
          <span class="orbit-mark mark-one">ā</span>
          <span class="orbit-mark mark-two">á</span>
          <span class="orbit-mark mark-three">ǎ</span>
          <span class="orbit-mark mark-four">à</span>
          <span class="orbit-center">拼</span>
        </div>
      </section>

      <section class="progress-ribbon" aria-label="拼音学习进度">
        <div class="progress-seal">{{ progressPercent }}<small>%</small></div>
        <div class="progress-copy">
          <strong>{{ progressHeading }}</strong>
          <span>已完成 {{ completedLessonIds.length }}/{{ lessons.length }} 课</span>
          <div class="ink-track"><i :style="{ width: `${progressPercent}%` }"></i></div>
        </div>
        <div class="progress-best">
          <span>{{ pendingMistakes ? `待巩固 ${pendingMistakes} 题` : '最好成绩' }}</span>
          <strong>{{ pendingMistakes ? '错题' : (bestScore ? `${bestScore}%` : '—') }}</strong>
        </div>
      </section>

      <section v-if="growth" class="daily-board" aria-label="今日拼音任务">
        <div class="daily-head">
          <div>
            <span class="section-number">今日笺</span>
            <h2>每天一点，记得更牢</h2>
          </div>
          <div class="streak-flame"><span>🔥</span><strong>{{ growth.streak_days }}</strong><small>连续天数</small></div>
        </div>
        <div class="task-list">
          <div v-for="task in growth.tasks" :key="task.id" class="task-row" :class="{ done: task.current >= task.target }">
            <span class="task-check"><el-icon v-if="task.current >= task.target"><Check /></el-icon></span>
            <strong>{{ task.label }}</strong>
            <span>{{ Math.min(task.current, task.target) }}/{{ task.target }}</span>
          </div>
        </div>
        <div class="growth-foot">
          <span>今日获得 <strong>{{ growth.today_points }}</strong> 枚墨点</span>
          <div v-if="growth.badges.length" class="badge-row">
            <span v-for="badge in growth.badges" :key="badge.id" :title="badge.name">{{ badge.icon }} {{ badge.name }}</span>
          </div>
          <span v-else>累计 {{ growth.total_points }} 墨点，100 点可获得新徽章</span>
        </div>
        <p v-if="weakAreaHint" class="weak-hint"><strong>今日建议</strong>{{ weakAreaHint }}</p>
      </section>

      <section class="lesson-section">
        <div class="section-heading">
          <div>
            <span class="section-number">01</span>
            <h2>循序学拼音</h2>
          </div>
          <p>每课约 3 分钟，学完马上练</p>
        </div>

        <div class="lesson-grid">
          <button
            v-for="(lesson, index) in visibleLessons"
            :key="lesson.id"
            type="button"
            class="lesson-card"
            :class="{ completed: completedLessonIds.includes(lesson.id), recommended: lesson.id === recommendedLesson.id }"
            :style="{ '--lesson-color': lesson.color, animationDelay: `${index * 55}ms` }"
            @click="openLesson(lesson)"
          >
            <span class="lesson-topline">
              <span class="lesson-index">第 {{ lessonNo(lesson) }} 课</span>
              <span v-if="completedLessonIds.includes(lesson.id)" class="lesson-status"><el-icon><Check /></el-icon> 已学</span>
              <span v-else-if="lesson.id === recommendedLesson.id" class="lesson-status next">接着学</span>
            </span>
            <span class="lesson-glyphs">{{ lesson.preview }}</span>
            <strong>{{ lesson.title }}</strong>
            <span class="lesson-desc">{{ lesson.description }}</span>
            <span class="lesson-meta">{{ lesson.items.length }} 个知识点 · 学后小测</span>
          </button>
        </div>
        <button
          v-if="lessons.length > 1"
          type="button"
          class="lesson-more"
          :aria-expanded="showAllLessons"
          @click="showAllLessons = !showAllLessons"
        >{{ showAllLessons ? '收起课程列表' : `查看全部 ${lessons.length} 课` }}</button>
      </section>

      <router-link class="poster-entry" to="/student/pinyin/posters">
        <span class="poster-entry-mark">考</span>
        <span class="poster-entry-copy">
          <small>新增 · 20 张高密度知识海报</small>
          <strong>拼音考试规则图鉴</strong>
          <span>标调、省写、整体认读、易混音与高频失分点，一套查清。</span>
        </span>
        <span class="poster-entry-action">打开图鉴 <el-icon><Right /></el-icon></span>
      </router-link>

      <section class="confusion-section">
        <div class="section-heading">
          <div><span class="section-number">02</span><h2>易混音对对碰</h2></div>
          <p>听一听、比一比，专攻容易混淆的发音</p>
        </div>
        <div class="confusion-strip">
          <button v-for="group in confusionGroups" :key="group.id" type="button" @click="startConfusionPractice(group.id)">
            <span>{{ group.symbols.join(' / ') }}</span>
            <strong>{{ group.title }}</strong>
            <small>{{ group.tip }}</small>
          </button>
        </div>
      </section>

      <section class="practice-banner">
        <div class="practice-stamp">练</div>
        <div class="practice-copy">
          <span class="section-number">03</span>
          <h2>综合练习场</h2>
          <p>从已认识的汉字里出题，练习“看字选拼音”。题库不足时会自动使用课堂练习。</p>
        </div>
        <button type="button" class="practice-action" :disabled="loading" @click="startPractice">
          <el-icon><Trophy /></el-icon>
          {{ loading ? '准备题目…' : '开始 10 题' }}
        </button>
        <button v-if="pendingMistakes" type="button" class="mistake-action" :disabled="loading" @click="startMistakePractice">
          专练 {{ pendingMistakes }} 道错题
        </button>
      </section>
    </template>

    <template v-else-if="view === 'learn' && activeLesson">
      <header class="study-header">
        <button type="button" class="round-back" aria-label="返回课程列表" @click="goHub"><el-icon><ArrowLeft /></el-icon></button>
        <div class="study-heading">
          <span>{{ activeLesson.kicker }}</span>
          <strong>{{ activeLesson.title }}</strong>
        </div>
        <span class="step-count">{{ learnIndex + 1 }}/{{ activeLesson.items.length }}</span>
      </header>
      <div class="step-track"><i :style="{ width: `${learnProgress}%` }"></i></div>

      <main class="sound-stage" :style="{ '--lesson-color': activeLesson.color }">
        <div class="sound-card">
          <span class="sound-label">跟我读</span>
          <div class="sound-symbol">{{ currentItem.symbol }}</div>
          <div class="sound-example">
            <ruby>{{ currentItem.example }}<rt>{{ currentItem.examplePinyin }}</rt></ruby>
          </div>
          <div class="voice-actions">
            <button type="button" class="listen-button" :disabled="playing || recording" @click="playCurrent">
              <el-icon><VideoPlay /></el-icon>
              {{ playing ? '正在播放' : '听标准发音' }}
            </button>
            <button
              v-if="asrAvailable"
              type="button"
              class="record-button"
              :class="{ recording }"
              :disabled="playing || evaluating"
              @click="toggleReadingRecord"
            >
              <span class="record-dot"></span>
              {{ recording ? '读完了' : evaluating ? '评测中…' : '我来读' }}
            </button>
            <span v-else class="asr-offline" title="管理员配置语音识别服务后可使用">跟读评测暂未开启</span>
          </div>
          <div v-if="readingResult" class="reading-result" :class="readingResult.passed ? 'passed' : 'retry'">
            <div class="reading-scoreline"><strong>{{ readingResult.score }} 分</strong><small>历史最好 {{ readingResult.best_score }} 分</small></div>
            <span class="score-caption">{{ readingResult.score_label || '目标内容识别匹配度' }}</span>
            <span>{{ readingResult.feedback }}</span>
            <small v-if="readingResult.recognized_text">听到：{{ readingResult.recognized_text }}</small>
            <div v-if="readingResult.check_items?.length" class="check-list">
              <p v-for="entry in readingResult.check_items" :key="entry.key"><b>{{ entry.label }}</b>{{ entry.tip }}</p>
            </div>
            <div class="read-actions">
              <button type="button" class="result-action" :disabled="playing" @click="playCurrent">
                <el-icon><VideoPlay /></el-icon> 再听示范
              </button>
              <button v-if="recordingPlaybackUrl" type="button" class="result-action" @click="playRecording">
                <el-icon><VideoPlay /></el-icon> 听听我的发音
              </button>
            </div>
            <small class="scoring-note">{{ readingResult.scoring_note }}</small>
          </div>
        </div>

        <aside class="memory-note">
          <span class="pin" aria-hidden="true"></span>
          <small>发音小提示</small>
          <strong>{{ currentItem.cue }}</strong>
          <p>{{ currentItem.tip }}</p>
          <div class="mouth-line" aria-hidden="true"><span></span><i></i></div>
        </aside>
      </main>

      <footer class="study-actions">
        <button type="button" class="secondary-action" :disabled="learnIndex === 0" @click="prevLearningStep">上一个</button>
        <button type="button" class="primary-action" @click="nextLearningStep">
          {{ learnIndex === activeLesson.items.length - 1 ? '开始课后小测' : '学下一个' }}
          <el-icon><Right /></el-icon>
        </button>
      </footer>
    </template>

    <template v-else-if="view === 'quiz' || view === 'practice'">
      <header class="quiz-header">
        <button type="button" class="round-back" aria-label="退出练习" @click="goHub"><el-icon><Close /></el-icon></button>
        <div class="quiz-title">
          <span>{{ view === 'quiz' ? `${activeLesson?.title} · 小测` : practiceMode === 'mistakes' ? '错题专项练习' : practiceMode === 'confusion' ? '易混音对对碰' : '综合练习场' }}</span>
          <div class="quiz-track"><i :style="{ width: `${quizProgress}%` }"></i></div>
        </div>
        <span class="step-count">{{ questionIndex + 1 }}/{{ questions.length }}</span>
      </header>

      <main v-if="currentQuestion" class="quiz-sheet">
        <div class="score-pills">
          <span class="right-pill"><el-icon><Check /></el-icon> {{ correctCount }}</span>
          <span class="wrong-pill"><el-icon><Close /></el-icon> {{ wrongCount }}</span>
        </div>
        <span class="question-label">选择正确的拼音</span>
        <div class="question-character">{{ currentQuestion.character }}</div>
        <button type="button" class="tiny-listen" @click="playQuestion"><el-icon><VideoPlay /></el-icon> 听一听</button>

        <div class="answer-grid">
          <button
            v-for="(option, index) in currentQuestion.options"
            :key="`${option}-${index}`"
            type="button"
            class="answer-option"
            :class="answerClass(index)"
            :disabled="answered"
            @click="answerQuestion(index)"
          >
            <span>{{ String.fromCharCode(65 + index) }}</span>
            <strong>{{ option }}</strong>
          </button>
        </div>

        <div v-if="answered" class="answer-feedback" :class="isCurrentCorrect ? 'is-correct' : 'is-wrong'">
          <span class="feedback-icon"><el-icon><component :is="isCurrentCorrect ? Check : Close" /></el-icon></span>
          <div>
            <strong>{{ isCurrentCorrect ? '读对啦！' : `正确答案是 ${currentQuestion.correct_pinyin}` }}</strong>
            <p v-if="currentQuestion.words?.length">还能组词：{{ currentQuestion.words.join('、') }}</p>
            <p v-else>再读一遍，把声音和字形记在一起。</p>
          </div>
          <button type="button" @click="nextQuestion">{{ isLastQuestion ? '查看结果' : '下一题' }}</button>
        </div>
      </main>
    </template>

    <template v-else-if="view === 'result'">
      <main class="result-sheet">
        <div class="result-rays" aria-hidden="true"></div>
        <span class="result-seal">{{ resultAccuracy >= 80 ? '优' : resultAccuracy >= 60 ? '良' : '加油' }}</span>
        <span class="result-kicker">本次练习完成</span>
        <h2>{{ resultAccuracy >= 80 ? '拼音读得真响亮！' : '再练一次，会更熟练。' }}</h2>
        <div class="result-score"><strong>{{ resultAccuracy }}</strong><span>分</span></div>
        <div class="result-stats">
          <div><strong>{{ correctCount }}</strong><span>答对</span></div>
          <div><strong>{{ wrongCount }}</strong><span>再练</span></div>
          <div><strong>{{ questions.length }}</strong><span>共计</span></div>
        </div>
        <p v-if="finishedLessonId" class="lesson-complete-note"><el-icon><Check /></el-icon> “{{ activeLesson?.title }}”已完成，学习进度已保存</p>
        <div class="result-actions">
          <button type="button" class="secondary-action" @click="repeatQuiz">再练一次</button>
          <button type="button" class="primary-action" @click="goHub">回到拼音课堂</button>
        </div>
      </main>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { ArrowLeft, Check, Close, Right, Trophy, VideoPlay } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { pinyinQuizApi, type PinyinQuizQuestion, type QuizAnswer } from '@/api/pinyinQuiz'
import { fetchASR, fetchTTS, getSpeechStatus } from '@/api/speech'
import { pinyinLearningApi, type ConfusionGroup, type PinyinGrowth, type PinyinOverview, type ReadingEvaluation } from '@/api/pinyinLearning'
import { useAppSettingsStore } from '@/store/appSettings'
import { WavRecorder } from '@/utils/wavRecorder'

interface LessonItem {
  symbol: string
  example: string
  examplePinyin: string
  cue: string
  tip: string
}

interface PinyinLesson {
  id: string
  title: string
  kicker: string
  description: string
  preview: string
  color: string
  items: LessonItem[]
}

type View = 'hub' | 'learn' | 'quiz' | 'practice' | 'result'

const fallbackLessons: PinyinLesson[] = [
  {
    id: 'simple-finals', title: '单韵母', kicker: '张开嘴巴读韵母', description: '认识 a、o、e、i、u、ü', preview: 'a o e', color: '#d04a3a',
    items: [
      { symbol: 'a', example: '啊', examplePinyin: 'ā', cue: '嘴巴张大 a a a', tip: '发音响亮，舌头自然放平。' },
      { symbol: 'o', example: '喔', examplePinyin: 'ō', cue: '嘴巴圆圆 o o o', tip: '嘴唇拢圆，声音从口中送出。' },
      { symbol: 'e', example: '鹅', examplePinyin: 'é', cue: '嘴巴扁扁 e e e', tip: '嘴角向两边展开，舌根稍微抬起。' },
      { symbol: 'i', example: '衣', examplePinyin: 'yī', cue: '牙齿对齐 i i i', tip: '嘴角微微展开，声音细而长。' },
      { symbol: 'u', example: '乌', examplePinyin: 'wū', cue: '嘴巴突出 u u u', tip: '嘴唇拢成小圆孔，向前突出。' },
      { symbol: 'ü', example: '鱼', examplePinyin: 'yú', cue: '小鱼吐泡 ü ü ü', tip: '先发 i，保持舌位，再把嘴唇拢圆。' },
    ],
  },
  {
    id: 'initials-one', title: '声母入门', kicker: '轻轻短短读声母', description: '练习 b、p、m、f、d、t、n、l', preview: 'b p m', color: '#d9852b',
    items: [
      { symbol: 'b', example: '爸', examplePinyin: 'bà', cue: '双唇闭紧，再轻轻放开', tip: '声音轻而短，不要读成“波”。' },
      { symbol: 'p', example: '坡', examplePinyin: 'pō', cue: '双唇送出一股气', tip: '把手放在嘴前，能感觉到气流。' },
      { symbol: 'm', example: '妈', examplePinyin: 'mā', cue: '双唇闭紧，声音从鼻子出', tip: '摸摸鼻子，发音时能感觉到振动。' },
      { symbol: 'f', example: '佛', examplePinyin: 'fó', cue: '上牙轻碰下嘴唇', tip: '让气流从唇齿之间慢慢出来。' },
      { symbol: 'd', example: '大', examplePinyin: 'dà', cue: '舌尖抵住上牙床', tip: '舌尖快速放开，声音轻短。' },
      { symbol: 't', example: '他', examplePinyin: 'tā', cue: '舌尖放开时要送气', tip: '与 d 比一比，t 的气流更明显。' },
      { symbol: 'n', example: '你', examplePinyin: 'nǐ', cue: '舌尖顶住，声音走鼻子', tip: '先让鼻子振动，再放开舌尖。' },
      { symbol: 'l', example: '乐', examplePinyin: 'lè', cue: '舌尖顶住，气从两边走', tip: '声音从舌头两侧流出来。' },
    ],
  },
  {
    id: 'tones', title: '四个声调', kicker: '让声音坐上小滑梯', description: '读准一声、二声、三声、四声', preview: 'ā á ǎ à', color: '#4d8179',
    items: [
      { symbol: 'ˉ 一声', example: '妈', examplePinyin: 'mā', cue: '一声平平高高', tip: '声音保持平稳，像走在平直的路上。' },
      { symbol: 'ˊ 二声', example: '麻', examplePinyin: 'má', cue: '二声就像上山坡', tip: '声音从中间向上扬，像在问“啊？”' },
      { symbol: 'ˇ 三声', example: '马', examplePinyin: 'mǎ', cue: '三声下坡又上坡', tip: '声音先降再升，拐一个弯。' },
      { symbol: 'ˋ 四声', example: '骂', examplePinyin: 'mà', cue: '四声就像下山坡', tip: '声音从高处快速降下来，要干脆。' },
    ],
  },
  {
    id: 'compound-finals', title: '复韵母', kicker: '两个韵母手拉手', description: '练习 ai、ei、ui、ao、ou、iu', preview: 'ai ei ui', color: '#576ca8',
    items: [
      { symbol: 'ai', example: '爱', examplePinyin: 'ài', cue: '先读 a，再快速滑向 i', tip: '两个音连起来读，中间不要停顿。' },
      { symbol: 'ei', example: '黑', examplePinyin: 'hēi', cue: '先读 e，再滑向 i', tip: '嘴形从半开慢慢变扁。' },
      { symbol: 'ui', example: '水', examplePinyin: 'shuǐ', cue: '先圆嘴，再快速展平', tip: '实际发音又快又连贯。' },
      { symbol: 'ao', example: '袄', examplePinyin: 'ǎo', cue: '先张嘴，再把嘴拢圆', tip: 'a 的声音响亮，o 的声音轻短。' },
      { symbol: 'ou', example: '藕', examplePinyin: 'ǒu', cue: '圆嘴开始，最后嘴角展开', tip: '声音由 o 自然滑向 u。' },
      { symbol: 'iu', example: '六', examplePinyin: 'liù', cue: '先扁嘴，再快速拢圆', tip: '有声调时，声调帽子戴在 u 上。' },
    ],
  },
  {
    id: 'nasal-finals', title: '鼻韵母', kicker: '让声音穿过小鼻子', description: '分清前鼻音和后鼻音', preview: 'an ang', color: '#8a5b82',
    items: [
      { symbol: 'an', example: '安', examplePinyin: 'ān', cue: '舌尖最后抵住上牙床', tip: '收音位置靠前，是前鼻音。' },
      { symbol: 'en', example: '恩', examplePinyin: 'ēn', cue: '嘴巴自然，舌尖向前收音', tip: '声音短一些，不要拖成长音。' },
      { symbol: 'in', example: '音', examplePinyin: 'yīn', cue: '先读 i，再用鼻音收尾', tip: '嘴角保持展开，舌尖向前。' },
      { symbol: 'ang', example: '昂', examplePinyin: 'áng', cue: '嘴巴张大，舌根抬起', tip: '收音位置靠后，是后鼻音。' },
      { symbol: 'eng', example: '灯', examplePinyin: 'dēng', cue: '舌根抬起，鼻音收尾', tip: '和 en 比一比，eng 的声音更靠后。' },
      { symbol: 'ing', example: '鹰', examplePinyin: 'yīng', cue: '先读 i，再从后鼻腔收音', tip: '保持嘴角展开，舌根慢慢抬起。' },
    ],
  },
  {
    id: 'whole-syllables', title: '整体认读', kicker: '看到它们直接读', description: '认识常用整体认读音节', preview: 'zhi chi shi', color: '#35758a',
    items: [
      { symbol: 'zhi', example: '知', examplePinyin: 'zhī', cue: '翘舌，整体读出来', tip: '不要把 zh 和 i 分开拼读。' },
      { symbol: 'chi', example: '吃', examplePinyin: 'chī', cue: '翘舌，还要送气', tip: '把手放在嘴前，感受气流。' },
      { symbol: 'shi', example: '狮', examplePinyin: 'shī', cue: '翘舌，气流慢慢送出', tip: '声音比 chi 更柔和。' },
      { symbol: 'ri', example: '日', examplePinyin: 'rì', cue: '翘舌，声带要振动', tip: '和 shi 比一比，ri 的喉咙会振动。' },
      { symbol: 'yi', example: '衣', examplePinyin: 'yī', cue: '整体认读，不用拼', tip: '韵母 i 自成音节时写成 yi。' },
      { symbol: 'wu', example: '屋', examplePinyin: 'wū', cue: '整体认读，不用拼', tip: '韵母 u 自成音节时写成 wu。' },
      { symbol: 'yu', example: '鱼', examplePinyin: 'yú', cue: '小 ü 见 y 擦掉两点', tip: '写成 yu，读音仍然是 ü。' },
    ],
  },
]

const appSettings = useAppSettingsStore()
const recorder = new WavRecorder()
const lessons = ref<PinyinLesson[]>(fallbackLessons)
const confusionGroups = ref<ConfusionGroup[]>([])
const view = ref<View>('hub')
const activeLesson = ref<PinyinLesson | null>(null)
const learnIndex = ref(0)
const questions = ref<PinyinQuizQuestion[]>([])
const questionIndex = ref(0)
const selectedAnswer = ref<number | null>(null)
const answered = ref(false)
const correctCount = ref(0)
const wrongCount = ref(0)
const answers = ref<QuizAnswer[]>([])
const completedLessonIds = ref<string[]>([])
/* 审计 F13：默认只露出「下一课」，其余课程折叠，页面不再一进来就是三屏 */
const showAllLessons = ref(false)
const bestScore = ref(0)
const finishedLessonId = ref<string | null>(null)
const loading = ref(false)
const playing = ref(false)
const practiceFromServer = ref(false)
const practiceMode = ref<'practice' | 'mistakes' | 'confusion'>('practice')
const pendingMistakes = ref(0)
const serverOverview = ref<PinyinOverview | null>(null)
const asrAvailable = ref(false)
const recording = ref(false)
const evaluating = ref(false)
const readingResult = ref<ReadingEvaluation | null>(null)
const recordingPlaybackUrl = ref('')

const storageKey = 'pinyin-classroom-progress-v1'
const recommendedLesson = computed(() => lessons.value.find((lesson) => !completedLessonIds.value.includes(lesson.id)) || lessons.value[0])
const visibleLessons = computed(() =>
  showAllLessons.value ? lessons.value : [recommendedLesson.value].filter(Boolean),
)

function lessonNo(lesson: PinyinLesson) {
  return lessons.value.findIndex(item => item.id === lesson.id) + 1
}

const progressPercent = computed(() => Math.round(completedLessonIds.value.length / lessons.value.length * 100))
const progressHeading = computed(() => completedLessonIds.value.length === lessons.value.length ? '基础课程全部完成' : `下一课：${recommendedLesson.value.title}`)
const growth = computed<PinyinGrowth | null>(() => serverOverview.value?.growth || null)
const weakAreaHint = computed(() => {
  const weak = serverOverview.value?.weak_areas?.[0]
  if (!weak) return ''
  const lesson = lessons.value.find((item) => item.id === weak.lesson_id)
  return lesson ? `先复习“${lesson.title}”，这里还有 ${weak.mistakes} 次易错记录。` : '先完成今日错题复习，再开始新课程。'
})
const currentItem = computed(() => activeLesson.value!.items[learnIndex.value])
const learnProgress = computed(() => activeLesson.value ? Math.round((learnIndex.value + 1) / activeLesson.value.items.length * 100) : 0)
const currentQuestion = computed(() => questions.value[questionIndex.value])
const isCurrentCorrect = computed(() => selectedAnswer.value === currentQuestion.value?.answer_index)
const isLastQuestion = computed(() => questionIndex.value === questions.value.length - 1)
const quizProgress = computed(() => questions.value.length ? Math.round((questionIndex.value + (answered.value ? 1 : 0)) / questions.value.length * 100) : 0)
const resultAccuracy = computed(() => questions.value.length ? Math.round(correctCount.value / questions.value.length * 100) : 0)

function loadProgress() {
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey) || '{}')
    completedLessonIds.value = Array.isArray(saved.completed) ? saved.completed : []
    bestScore.value = Number(saved.bestScore) || 0
  } catch {
    completedLessonIds.value = []
  }
}

async function loadServerOverview() {
  try {
    const overview = await pinyinLearningApi.getOverview()
    serverOverview.value = overview
    completedLessonIds.value = Array.from(new Set([...completedLessonIds.value, ...overview.completed_lesson_ids]))
    bestScore.value = Math.max(bestScore.value, overview.best_score)
    pendingMistakes.value = overview.pending_mistakes
    saveProgress()
  } catch {
    // 离线时继续使用本地进度，恢复网络后自动合并。
  }
}

async function loadCatalog() {
  try {
    const catalog = await pinyinLearningApi.getCatalog()
    if (catalog.lessons.length) lessons.value = catalog.lessons
    confusionGroups.value = catalog.confusion_groups
  } catch {
    // 断网时保留内置基础课程，恢复连接后会自动使用后台最新版本。
  }
}

function saveProgress() {
  localStorage.setItem(storageKey, JSON.stringify({ completed: completedLessonIds.value, bestScore: bestScore.value }))
}

function openLesson(lesson: PinyinLesson) {
  activeLesson.value = lesson
  const savedItem = serverOverview.value?.lessons[lesson.id]?.current_item || 0
  learnIndex.value = Math.min(savedItem, lesson.items.length - 1)
  finishedLessonId.value = null
  readingResult.value = null
  view.value = 'learn'
}

function goHub() {
  view.value = 'hub'
  activeLesson.value = null
  finishedLessonId.value = null
  stopSpeech()
  recorder.cancel()
  recording.value = false
}

function nextLearningStep() {
  if (!activeLesson.value) return
  if (learnIndex.value < activeLesson.value.items.length - 1) {
    learnIndex.value++
    readingResult.value = null
    pinyinLearningApi.updateProgress(activeLesson.value.id, {
      current_item: learnIndex.value,
      completed: false,
    }).catch(() => {})
    return
  }
  questions.value = buildLessonQuestions(activeLesson.value)
  resetQuizState()
  view.value = 'quiz'
}

function prevLearningStep() {
  if (learnIndex.value > 0) learnIndex.value--
  readingResult.value = null
}

function shuffle<T>(input: T[]): T[] {
  return [...input].sort(() => Math.random() - 0.5)
}

function buildLessonQuestions(lesson: PinyinLesson): PinyinQuizQuestion[] {
  const allPinyin = Array.from(new Set(lessons.value.flatMap((entry) => entry.items.map((item) => item.examplePinyin))))
  return shuffle(lesson.items).slice(0, Math.min(6, lesson.items.length)).map((item) => {
    const distractors = shuffle(allPinyin.filter((pinyin) => pinyin !== item.examplePinyin)).slice(0, 3)
    const options = shuffle([item.examplePinyin, ...distractors])
    return {
      character: item.example,
      correct_pinyin: item.examplePinyin,
      options,
      answer_index: options.indexOf(item.examplePinyin),
    }
  })
}

function buildFallbackPractice(): PinyinQuizQuestion[] {
  const items = lessons.value.flatMap((lesson) => lesson.items)
  const pool = Array.from(new Set(items.map((item) => item.examplePinyin)))
  return shuffle(items).slice(0, 10).map((item) => {
    const options = shuffle([item.examplePinyin, ...shuffle(pool.filter((pinyin) => pinyin !== item.examplePinyin)).slice(0, 3)])
    return { character: item.example, correct_pinyin: item.examplePinyin, options, answer_index: options.indexOf(item.examplePinyin) }
  })
}

async function startPractice() {
  loading.value = true
  activeLesson.value = null
  finishedLessonId.value = null
  practiceFromServer.value = false
  practiceMode.value = 'practice'
  try {
    const data = await pinyinQuizApi.getQuestions({ count: 10 })
    if (!data.questions.length) throw new Error('empty')
    questions.value = data.questions
    practiceFromServer.value = true
  } catch {
    questions.value = buildFallbackPractice()
    ElMessage.info('识字本题量不足，已切换为课堂练习')
  } finally {
    resetQuizState()
    view.value = 'practice'
    loading.value = false
  }
}

async function startMistakePractice() {
  loading.value = true
  activeLesson.value = null
  finishedLessonId.value = null
  practiceFromServer.value = false
  practiceMode.value = 'mistakes'
  try {
    const data = await pinyinLearningApi.getMistakes(10)
    if (!data.questions.length) {
      pendingMistakes.value = 0
      ElMessage.success('错题已经全部掌握啦')
      return
    }
    questions.value = data.questions
    resetQuizState()
    view.value = 'practice'
  } catch {
    ElMessage.error('错题加载失败，请稍后再试')
  } finally {
    loading.value = false
  }
}

async function startConfusionPractice(groupId: string) {
  loading.value = true
  activeLesson.value = null
  finishedLessonId.value = null
  practiceFromServer.value = false
  practiceMode.value = 'confusion'
  try {
    const data = await pinyinLearningApi.getConfusionPractice(groupId)
    questions.value = data.questions
    resetQuizState()
    view.value = 'practice'
  } catch {
    ElMessage.error('专项练习加载失败，请稍后再试')
  } finally {
    loading.value = false
  }
}

function resetQuizState() {
  questionIndex.value = 0
  selectedAnswer.value = null
  answered.value = false
  correctCount.value = 0
  wrongCount.value = 0
  answers.value = []
}

function answerQuestion(index: number) {
  if (answered.value || !currentQuestion.value) return
  selectedAnswer.value = index
  answered.value = true
  const correct = index === currentQuestion.value.answer_index
  if (correct) correctCount.value++
  else wrongCount.value++
  answers.value.push({ character: currentQuestion.value.character, selected_index: index, correct })
}

function answerClass(index: number) {
  if (!answered.value) return { selected: selectedAnswer.value === index }
  return {
    correct: index === currentQuestion.value.answer_index,
    wrong: selectedAnswer.value === index && index !== currentQuestion.value.answer_index,
    muted: index !== currentQuestion.value.answer_index && selectedAnswer.value !== index,
  }
}

function nextQuestion() {
  if (!isLastQuestion.value) {
    questionIndex.value++
    selectedAnswer.value = null
    answered.value = false
    return
  }
  finishQuiz()
}

async function finishQuiz() {
  const finishedView = view.value
  const attemptAnswers = answers.value.map((answer, index) => ({
    character: answer.character,
    correct_pinyin: questions.value[index]?.correct_pinyin || '',
    selected_pinyin: questions.value[index]?.options[answer.selected_index],
    correct: answer.correct,
  })).filter((answer) => answer.correct_pinyin)

  if (view.value === 'quiz' && activeLesson.value) {
    finishedLessonId.value = activeLesson.value.id
    if (!completedLessonIds.value.includes(activeLesson.value.id)) completedLessonIds.value.push(activeLesson.value.id)
  }
  if (view.value === 'practice' && practiceFromServer.value) {
    try { await pinyinQuizApi.submitAnswers(answers.value) } catch { /* 本地成绩仍然有效 */ }
  }
  bestScore.value = Math.max(bestScore.value, resultAccuracy.value)
  saveProgress()
  view.value = 'result'
  try {
    await pinyinLearningApi.submitQuiz({
      lesson_id: activeLesson.value?.id,
      mode: finishedView === 'quiz' ? 'lesson' : practiceMode.value,
      answers: attemptAnswers,
    })
    if (finishedView === 'quiz' && activeLesson.value) {
      await pinyinLearningApi.updateProgress(activeLesson.value.id, {
        current_item: activeLesson.value.items.length - 1,
        completed: true,
        best_score: resultAccuracy.value,
      })
    }
    await loadServerOverview()
  } catch {
    // 成绩已保存到本地；服务恢复后仍可继续学习。
  }
}

function repeatQuiz() {
  if (finishedLessonId.value && activeLesson.value) {
    questions.value = buildLessonQuestions(activeLesson.value)
    resetQuizState()
    view.value = 'quiz'
  } else {
    if (practiceMode.value === 'mistakes') {
      startMistakePractice()
      return
    }
    if (practiceMode.value === 'confusion') {
      const group = confusionGroups.value[0]
      if (group) startConfusionPractice(group.id)
      return
    }
    questions.value = buildFallbackPractice()
    practiceFromServer.value = false
    resetQuizState()
    view.value = 'practice'
  }
}

async function playText(text: string) {
  if (!text || playing.value) return
  playing.value = true
  try {
    const url = await fetchTTS(text, 'zh_child', appSettings.settings.zhVoice)
    const audio = new Audio(url)
    audio.addEventListener('ended', () => { URL.revokeObjectURL(url); playing.value = false }, { once: true })
    audio.addEventListener('error', () => { URL.revokeObjectURL(url); playing.value = false }, { once: true })
    await audio.play()
  } catch {
    if ('speechSynthesis' in window) {
      const utterance = new SpeechSynthesisUtterance(text)
      utterance.lang = 'zh-CN'
      utterance.rate = 0.82
      utterance.onend = () => { playing.value = false }
      utterance.onerror = () => { playing.value = false }
      window.speechSynthesis.speak(utterance)
    } else {
      playing.value = false
      ElMessage.warning('语音暂时不可用')
    }
  }
}

function playCurrent() {
  playText(currentItem.value.example)
}

async function toggleReadingRecord() {
  if (!activeLesson.value || evaluating.value) return
  if (!recording.value) {
    try {
      readingResult.value = null
      if (recordingPlaybackUrl.value) URL.revokeObjectURL(recordingPlaybackUrl.value)
      recordingPlaybackUrl.value = ''
      await recorder.start()
      recording.value = true
    } catch (error: any) {
      ElMessage.warning(error?.message || '麦克风暂不可用')
    }
    return
  }

  recording.value = false
  evaluating.value = true
  try {
    const wav = await recorder.stop()
    if (recordingPlaybackUrl.value) URL.revokeObjectURL(recordingPlaybackUrl.value)
    recordingPlaybackUrl.value = URL.createObjectURL(wav)
    const asr = await fetchASR(wav, 'zh-cn')
    readingResult.value = await pinyinLearningApi.submitReading({
      lesson_id: activeLesson.value.id,
      item_symbol: currentItem.value.symbol,
      target_text: currentItem.value.example,
      recognized_text: asr.text || '',
    })
  } catch {
    ElMessage.error('没有完成语音评测，请再试一次')
  } finally {
    evaluating.value = false
  }
}

function playRecording() {
  if (recordingPlaybackUrl.value) new Audio(recordingPlaybackUrl.value).play().catch(() => ElMessage.warning('录音播放失败'))
}

function playQuestion() {
  if (currentQuestion.value) playText(currentQuestion.value.character)
}

function stopSpeech() {
  if ('speechSynthesis' in window) window.speechSynthesis.cancel()
  playing.value = false
}

onMounted(async () => {
  loadProgress()
  await loadCatalog()
  await Promise.all([
    loadServerOverview(),
    getSpeechStatus().then((status) => { asrAvailable.value = status.asr }).catch(() => { asrAvailable.value = false }),
  ])
})

onUnmounted(() => {
  recorder.cancel()
  if (recordingPlaybackUrl.value) URL.revokeObjectURL(recordingPlaybackUrl.value)
  stopSpeech()
})
</script>

<style scoped>
.pinyin-classroom {
  --ink: #352b28;
  --paper: #fffdf8;
  --vermilion: #c94a39;
  width: min(100%, 820px);
  min-height: 76vh;
  margin: 0 auto;
  color: var(--ink);
}

button { font: inherit; }

.paper-hero {
  position: relative;
  min-height: 300px;
  padding: 42px 44px;
  overflow: hidden;
  border: 1px solid rgba(168, 115, 80, 0.2);
  border-radius: 28px 28px 72px 28px;
  background:
    linear-gradient(rgba(181, 118, 79, 0.05) 1px, transparent 1px),
    linear-gradient(90deg, rgba(181, 118, 79, 0.05) 1px, transparent 1px),
    radial-gradient(circle at 84% 14%, rgba(211, 153, 63, 0.18), transparent 29%),
    var(--paper);
  background-size: 28px 28px, 28px 28px, auto, auto;
  box-shadow: 0 16px 40px rgba(74, 46, 32, 0.08);
}

.paper-hero::before {
  content: '';
  position: absolute;
  width: 7px;
  height: 180px;
  top: 52px;
  left: 18px;
  border-radius: 99px;
  background: var(--vermilion);
}

.hero-copy { position: relative; z-index: 2; max-width: 500px; }
.eyebrow, .section-number, .result-kicker {
  display: block;
  margin-bottom: 12px;
  color: var(--vermilion);
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.18em;
}
.hero-copy h1 { font-family: 'STKaiti', 'KaiTi', serif; font-size: clamp(34px, 7vw, 52px); line-height: 1.15; letter-spacing: 0.03em; }
.hero-copy h1 em { color: var(--vermilion); font-style: normal; }
.hero-copy p { margin: 15px 0 22px; color: #786a65; font-size: 15px; }
.hero-action, .primary-action, .practice-action {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  border: 0;
  border-radius: 14px;
  background: var(--vermilion);
  color: #fff;
  cursor: pointer;
  font-weight: 800;
  box-shadow: 0 8px 20px rgba(201, 74, 57, 0.22);
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}
.hero-action { padding: 13px 20px; }
.hero-action:hover, .primary-action:hover, .practice-action:hover { transform: translateY(-2px); box-shadow: 0 12px 24px rgba(201, 74, 57, 0.28); }
.tone-orbit { position: absolute; right: 42px; top: 37px; width: 220px; height: 220px; border: 1px dashed rgba(201, 74, 57, 0.3); border-radius: 50%; }
.tone-orbit::before, .tone-orbit::after { content: ''; position: absolute; inset: 25px; border: 1px solid rgba(201, 74, 57, 0.12); border-radius: 50%; }
.tone-orbit::after { inset: 54px; }
.orbit-center { position: absolute; inset: 65px; display: grid; place-items: center; border-radius: 50%; background: var(--vermilion); color: #fff; font-family: 'STKaiti', 'KaiTi', serif; font-size: 50px; box-shadow: 0 10px 30px rgba(201, 74, 57, 0.28); }
.orbit-mark { position: absolute; width: 42px; height: 42px; display: grid; place-items: center; border-radius: 50%; background: #fff; color: var(--vermilion); font: 800 21px Georgia, serif; box-shadow: 0 5px 14px rgba(60, 42, 32, 0.12); }
.mark-one { left: 89px; top: -18px; }.mark-two { right: -12px; top: 83px; }.mark-three { left: 90px; bottom: -19px; }.mark-four { left: -13px; top: 83px; }

.progress-ribbon { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 16px; margin: -18px 22px 30px; padding: 14px 18px; position: relative; z-index: 3; border-radius: 18px; background: #3f5d55; color: #fff; box-shadow: 0 12px 30px rgba(38, 70, 62, 0.2); }
.progress-seal { width: 58px; height: 58px; display: grid; place-items: center; border: 1px solid rgba(255,255,255,.45); border-radius: 50%; font: 800 22px Georgia, serif; }
.progress-seal small { font-size: 10px; margin-left: -12px; transform: translate(19px, -23px); }
.progress-copy { display: flex; flex-direction: column; gap: 2px; }
.progress-copy strong { font-size: 15px; }.progress-copy span, .progress-best span { color: rgba(255,255,255,.67); font-size: 12px; }
.ink-track { height: 4px; margin-top: 6px; overflow: hidden; border-radius: 99px; background: rgba(255,255,255,.15); }.ink-track i, .step-track i, .quiz-track i { display: block; height: 100%; border-radius: inherit; background: #f0cc7a; transition: width .35s ease; }
.progress-best { padding-left: 18px; border-left: 1px solid rgba(255,255,255,.2); text-align: right; }.progress-best strong { display: block; font: 800 22px Georgia, serif; }

.daily-board { margin: 0 4px 30px; padding: 20px 22px; border: 1px solid rgba(76,55,47,.1); border-radius: 22px; background: linear-gradient(135deg, rgba(255,253,248,.96), rgba(244,234,211,.82)); box-shadow: 0 10px 28px rgba(74,46,32,.06); }
.daily-head { display: flex; align-items: center; justify-content: space-between; gap: 18px; }.daily-head .section-number { margin-bottom: 3px; }.daily-head h2 { font: 800 21px 'STKaiti','KaiTi',serif; }
.streak-flame { display: grid; grid-template-columns: auto auto; align-items: center; gap: 0 6px; padding: 8px 12px; border-radius: 14px; background: #fff4d8; color: #9a5c1a; }.streak-flame > span { grid-row: 1 / 3; font-size: 25px; }.streak-flame strong { font: 800 21px Georgia,serif; line-height: 1; }.streak-flame small { font-size: 9px; }
.task-list { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 15px; }.task-row { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 8px; padding: 9px 10px; border-radius: 11px; background: rgba(255,255,255,.72); color: #73635d; font-size: 11px; }.task-row.done { color: #3e7459; }.task-check { width: 19px; height: 19px; display: grid; place-items: center; border: 1px solid #d7c9bd; border-radius: 50%; }.task-row.done .task-check { border-color: #69a47f; background: #69a47f; color: #fff; }.task-row > span:last-child { font-family: Georgia,serif; }
.growth-foot { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 12px; color: #8b7569; font-size: 11px; }.growth-foot strong { color: var(--vermilion); }.badge-row { display: flex; flex-wrap: wrap; gap: 5px; }.badge-row span { padding: 4px 7px; border-radius: 99px; background: #fff1c9; color: #835d18; font-weight: 700; }
.weak-hint { margin: 11px 0 0; padding-top: 10px; border-top: 1px dashed rgba(107,79,62,.18); color: #715e54; font-size: 11px; }.weak-hint strong { margin-right: 8px; color: var(--vermilion); }

.lesson-section { margin-top: 10px; }
.poster-entry { position: relative; display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 18px; margin: 28px 0; padding: 22px 24px; overflow: hidden; border: 1px solid rgba(130, 70, 50, .13); border-radius: 22px; background: radial-gradient(circle at 82% 10%, rgba(205, 161, 78, .22), transparent 26%), linear-gradient(135deg, #fff8e9, #f1dfc3); color: var(--ink); text-decoration: none; box-shadow: 0 12px 28px rgba(78, 51, 38, .07); transition: transform .18s ease, box-shadow .18s ease; }
.poster-entry::after { content: '规则'; position: absolute; right: 130px; top: -20px; color: rgba(126, 70, 49, .055); font: 900 72px 'STKaiti', 'KaiTi', serif; transform: rotate(-8deg); }
.poster-entry:hover { transform: translateY(-2px); box-shadow: 0 17px 34px rgba(78, 51, 38, .11); }
.poster-entry-mark { position: relative; z-index: 1; display: grid; width: 64px; height: 64px; place-items: center; border: 4px double #b54535; border-radius: 16px; color: #b54535; font: 900 32px 'STKaiti', 'KaiTi', serif; transform: rotate(-3deg); }
.poster-entry-copy { position: relative; z-index: 1; display: flex; min-width: 0; flex-direction: column; gap: 3px; }.poster-entry-copy small { color: #b54535; font-size: 10px; font-weight: 800; letter-spacing: .08em; }.poster-entry-copy strong { font: 900 24px 'STKaiti', 'KaiTi', serif; }.poster-entry-copy > span { color: #7d6b61; font-size: 12px; }
.poster-entry-action { position: relative; z-index: 1; display: inline-flex; align-items: center; gap: 4px; padding: 10px 14px; border-radius: 11px; background: #b54535; color: white; font-size: 12px; font-weight: 800; }
.section-heading { display: flex; justify-content: space-between; align-items: end; margin-bottom: 14px; padding: 0 4px; }.section-heading > div { display: flex; align-items: baseline; gap: 10px; }.section-heading .section-number { margin: 0; }.section-heading h2, .practice-copy h2 { font: 800 24px 'STKaiti', 'KaiTi', serif; }.section-heading p { margin: 0; color: #887872; font-size: 13px; }
.lesson-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
/* 审计 F13：课程列表默认折叠，展开/收起按钮本身也是达标触摸目标 */
.lesson-more { display: block; width: 100%; min-height: var(--touch-target); margin-top: 12px; border: 1px dashed var(--border-light); border-radius: var(--radius-md); background: transparent; color: var(--text-secondary); font: inherit; font-size: 13px; cursor: pointer; }
.lesson-card { position: relative; min-height: 196px; padding: 18px; overflow: hidden; border: 1px solid rgba(76, 55, 47, 0.11); border-radius: 20px; background: var(--paper); color: inherit; cursor: pointer; text-align: left; opacity: 0; animation: card-in .4s ease forwards; transition: transform .2s ease, border-color .2s ease, box-shadow .2s ease; }
@keyframes card-in { to { opacity: 1; } }
.lesson-card::after { content: ''; position: absolute; right: -24px; bottom: -35px; width: 118px; height: 118px; border: 20px solid color-mix(in srgb, var(--lesson-color) 9%, transparent); border-radius: 50%; }
.lesson-card:hover { transform: translateY(-3px); border-color: color-mix(in srgb, var(--lesson-color) 45%, transparent); box-shadow: 0 12px 28px color-mix(in srgb, var(--lesson-color) 12%, transparent); }
.lesson-card.recommended { outline: 2px solid color-mix(in srgb, var(--lesson-color) 45%, transparent); outline-offset: -2px; }
.lesson-topline { display: flex; justify-content: space-between; min-height: 23px; }.lesson-index { color: #8c7d77; font-size: 11px; font-weight: 700; letter-spacing: .1em; }.lesson-status { display: inline-flex; align-items: center; gap: 3px; padding: 3px 7px; border-radius: 99px; background: #e7f2ec; color: #357257; font-size: 10px; font-weight: 800; }.lesson-status.next { background: #fff1cf; color: #8a6313; }
.lesson-glyphs { display: block; margin: 8px 0 4px; color: var(--lesson-color); font: 800 33px Georgia, 'Times New Roman', serif; letter-spacing: .08em; }.lesson-card > strong { display: block; font-size: 17px; }.lesson-desc, .lesson-meta { display: block; }.lesson-desc { margin-top: 4px; color: #766963; font-size: 13px; }.lesson-meta { margin-top: 15px; color: #a3958f; font-size: 11px; }

.confusion-section { margin-top: 28px; }.confusion-strip { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(210px, 1fr); gap: 10px; overflow-x: auto; padding: 2px 2px 10px; scrollbar-width: thin; }.confusion-strip button { min-height: 128px; padding: 16px; border: 1px solid rgba(76,55,47,.11); border-radius: 18px; background: #eef3ea; color: var(--ink); cursor: pointer; text-align: left; transition: transform .18s ease, box-shadow .18s ease; }.confusion-strip button:nth-child(even) { background: #f6eadf; }.confusion-strip button:hover { transform: translateY(-2px) rotate(-.4deg); box-shadow: 0 9px 20px rgba(74,46,32,.08); }.confusion-strip button > span { display: block; color: var(--vermilion); font: 800 25px Georgia,serif; }.confusion-strip button strong { display: block; margin-top: 7px; font-size: 14px; }.confusion-strip button small { display: block; margin-top: 5px; color: #7e6d65; line-height: 1.5; }

.practice-banner { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 12px 18px; margin-top: 28px; padding: 24px; border-radius: 24px; background: linear-gradient(135deg, #f3e4c3, #ead1a6); box-shadow: inset 0 0 0 1px rgba(127, 86, 42, .12); }
.practice-stamp { width: 76px; height: 76px; display: grid; place-items: center; border: 3px double rgba(148, 62, 46, .55); border-radius: 17px; color: #9b4032; font: 800 42px 'STKaiti', 'KaiTi', serif; transform: rotate(-4deg); }.practice-copy .section-number { margin-bottom: 2px; }.practice-copy p { margin: 5px 0 0; color: #735f50; font-size: 13px; }.practice-action { padding: 14px 18px; white-space: nowrap; }.practice-action:disabled { opacity: .65; cursor: wait; }
.mistake-action { grid-column: 3; padding: 7px 12px; border: 1px solid rgba(141, 60, 44, .3); border-radius: 10px; background: rgba(255,255,255,.45); color: #8d3c30; cursor: pointer; font-size: 12px; font-weight: 800; }

.study-header, .quiz-header { display: grid; grid-template-columns: 44px 1fr auto; align-items: center; gap: 13px; padding: 8px 2px 16px; }.round-back { width: 42px; height: 42px; display: grid; place-items: center; border: 1px solid #e1d9d3; border-radius: 50%; background: var(--paper); color: var(--ink); cursor: pointer; }.study-heading, .quiz-title { display: flex; flex-direction: column; }.study-heading span { color: #917d73; font-size: 11px; }.study-heading strong { font-size: 17px; }.step-count { color: #8b7b75; font: 700 14px Georgia, serif; }.step-track { height: 5px; overflow: hidden; border-radius: 99px; background: #ede6e1; }.step-track i { background: var(--vermilion); }
.sound-stage { display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(220px, .65fr); gap: 20px; align-items: center; min-height: 470px; padding: 38px 20px; }
.sound-card { position: relative; display: flex; flex-direction: column; align-items: center; min-height: 390px; padding: 30px; border: 1px solid color-mix(in srgb, var(--lesson-color) 24%, transparent); border-radius: 32px 32px 90px 32px; background: radial-gradient(circle at 50% 42%, color-mix(in srgb, var(--lesson-color) 10%, transparent), transparent 42%), var(--paper); box-shadow: 0 18px 44px color-mix(in srgb, var(--lesson-color) 10%, transparent); }
.sound-label { padding: 5px 12px; border-radius: 99px; background: color-mix(in srgb, var(--lesson-color) 11%, transparent); color: var(--lesson-color); font-size: 12px; font-weight: 800; }.sound-symbol { margin: 26px 0 10px; color: var(--lesson-color); font: 800 clamp(64px, 15vw, 106px) Georgia, serif; line-height: 1; }.sound-example { margin-bottom: 24px; font: 600 35px 'STKaiti', 'KaiTi', serif; }.sound-example ruby { ruby-position: over; }.sound-example rt { color: var(--lesson-color); font: 600 13px Georgia, serif; }.listen-button, .tiny-listen { display: inline-flex; align-items: center; gap: 7px; border: 0; border-radius: 99px; background: var(--lesson-color); color: white; cursor: pointer; font-weight: 800; }.listen-button { padding: 12px 18px; }.listen-button:disabled { opacity: .65; }
.voice-actions { display: flex; justify-content: center; gap: 9px; }
.record-button { display: inline-flex; align-items: center; gap: 7px; padding: 11px 16px; border: 1px solid color-mix(in srgb, var(--lesson-color) 45%, transparent); border-radius: 99px; background: #fff; color: var(--lesson-color); cursor: pointer; font-weight: 800; }
.record-button:disabled { opacity: .55; cursor: wait; }.record-button.recording { background: #fae8e4; color: #a83f31; animation: record-pulse 1.2s ease-in-out infinite; }
.asr-offline { align-self: center; color: #95857d; font-size: 10px; }
.record-dot { width: 9px; height: 9px; border-radius: 50%; background: currentColor; }
@keyframes record-pulse { 50% { box-shadow: 0 0 0 6px rgba(201, 74, 57, .12); } }
.reading-result { display: flex; flex-direction: column; gap: 5px; width: min(100%, 370px); margin-top: 15px; padding: 12px 14px; border-radius: 13px; text-align: left; }.reading-result.passed { background: #e4f2e9; color: #347052; }.reading-result.retry { background: #fff0dc; color: #8d5d20; }.reading-scoreline { display: flex; align-items: baseline; justify-content: space-between; }.reading-result strong { font: 800 20px Georgia, serif; }.reading-result span { font-size: 12px; font-weight: 700; }.reading-result small { opacity: .72; }.reading-result .score-caption { font-size: 10px; font-weight: 700; opacity: .78; }.check-list { display: flex; flex-direction: column; gap: 4px; margin-top: 5px; }.check-list p { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; margin: 0; font-size: 11px; line-height: 1.45; }.check-list b { padding: 2px 6px; border-radius: 6px; background: rgba(255,255,255,.62); font-size: 10px; font-weight: 800; }.read-actions { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 7px; }.result-action { display: inline-flex; align-items: center; gap: 4px; min-height: 40px; padding: 6px 12px; border: 1px solid currentColor; border-radius: 9px; background: rgba(255,255,255,.5); color: inherit; cursor: pointer; font-size: 12px; font-weight: 800; }.result-action:disabled { opacity: .55; cursor: not-allowed; }.scoring-note { font-size: 10px; line-height: 1.5; }
.memory-note { position: relative; padding: 30px 24px 22px; transform: rotate(1.2deg); background: #fff1bd; box-shadow: 3px 7px 0 rgba(106, 77, 39, .09); }.pin { position: absolute; left: 50%; top: -8px; width: 15px; height: 15px; border-radius: 50%; background: var(--lesson-color); box-shadow: 0 2px 4px rgba(0,0,0,.18); }.memory-note small { color: #a06c20; font-weight: 800; }.memory-note strong { display: block; margin: 12px 0 8px; font: 800 20px 'STKaiti', 'KaiTi', serif; }.memory-note p { margin: 0; color: #6d5c41; font-size: 13px; }.mouth-line { position: relative; height: 36px; margin-top: 20px; border-top: 1px dashed rgba(110, 77, 35, .28); }.mouth-line span, .mouth-line i { position: absolute; left: calc(50% - 28px); top: 15px; width: 56px; height: 13px; border: 2px solid #b77663; border-radius: 50%; }.mouth-line i { top: 19px; height: 4px; border-width: 0 0 2px; }
.study-actions, .result-actions { display: flex; justify-content: flex-end; gap: 10px; padding-top: 10px; }.secondary-action, .primary-action { min-width: 130px; padding: 13px 20px; }.secondary-action { border: 1px solid #ddd2cc; border-radius: 14px; background: var(--paper); color: #695b55; cursor: pointer; font-weight: 700; }.secondary-action:disabled { opacity: .4; cursor: not-allowed; }

.quiz-header { padding-bottom: 14px; }.quiz-title { gap: 9px; font-weight: 800; }.quiz-track { width: 100%; height: 5px; overflow: hidden; border-radius: 99px; background: #ece4df; }.quiz-track i { background: var(--vermilion); }
.quiz-sheet { position: relative; min-height: 570px; padding: 44px 40px 34px; overflow: hidden; border: 1px solid rgba(100, 70, 53, .12); border-radius: 28px; background: linear-gradient(rgba(175, 116, 82, .045) 1px, transparent 1px), var(--paper); background-size: 100% 32px; text-align: center; box-shadow: 0 16px 42px rgba(67, 48, 39, .07); }
.score-pills { position: absolute; top: 20px; right: 22px; display: flex; gap: 6px; }.score-pills span { display: inline-flex; align-items: center; gap: 3px; padding: 4px 8px; border-radius: 99px; font-size: 11px; font-weight: 800; }.right-pill { background: #e3f2e8; color: #317050; }.wrong-pill { background: #f8e6e2; color: #a34738; }.question-label { display: block; margin-top: 8px; color: #8d7e77; font-size: 13px; }.question-character { margin: 28px 0 14px; color: var(--ink); font: 800 104px 'STKaiti', 'KaiTi', serif; line-height: 1; }.tiny-listen { padding: 7px 12px; background: #eae0d9; color: #68574f; }
.answer-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; max-width: 560px; margin: 35px auto 0; }.answer-option { display: flex; align-items: center; gap: 15px; padding: 16px; border: 1px solid #e3d9d3; border-radius: 16px; background: rgba(255,255,255,.82); color: var(--ink); cursor: pointer; text-align: left; transition: transform .16s ease, border-color .16s ease, background .16s ease; }.answer-option:hover:not(:disabled) { transform: translateY(-2px); border-color: var(--vermilion); }.answer-option > span { width: 28px; height: 28px; display: grid; place-items: center; flex: 0 0 auto; border-radius: 50%; background: #f0e8e2; color: #8a746a; font: 700 12px Georgia, serif; }.answer-option strong { font: 700 21px Georgia, 'Times New Roman', serif; }.answer-option.correct { border-color: #4c936e; background: #e7f5ec; }.answer-option.wrong { border-color: #c84d3b; background: #fae8e4; }.answer-option.muted { opacity: .45; }
.answer-feedback { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 13px; max-width: 560px; margin: 18px auto 0; padding: 13px 15px; border-radius: 16px; text-align: left; }.answer-feedback.is-correct { background: #e4f2e9; color: #326c50; }.answer-feedback.is-wrong { background: #f8e6e2; color: #9b4134; }.feedback-icon { width: 34px; height: 34px; display: grid; place-items: center; border-radius: 50%; background: rgba(255,255,255,.7); }.answer-feedback strong { font-size: 14px; }.answer-feedback p { margin: 2px 0 0; color: currentColor; opacity: .75; font-size: 11px; }.answer-feedback button { padding: 9px 13px; border: 0; border-radius: 10px; color: white; cursor: pointer; font-weight: 800; }.answer-feedback.is-correct button { background: #326c50; }.answer-feedback.is-wrong button { background: #9b4134; }

.result-sheet { position: relative; min-height: 600px; padding: 70px 30px 40px; overflow: hidden; border-radius: 30px; background: var(--paper); text-align: center; box-shadow: 0 18px 50px rgba(69, 47, 37, .1); }.result-rays { position: absolute; left: 50%; top: 95px; width: 370px; height: 370px; transform: translateX(-50%); background: repeating-conic-gradient(from 0deg, rgba(224,176,82,.12) 0 7deg, transparent 7deg 17deg); border-radius: 50%; }.result-seal { position: relative; display: grid; place-items: center; width: 76px; height: 76px; margin: 0 auto 22px; border: 4px double var(--vermilion); border-radius: 18px; color: var(--vermilion); font: 800 35px 'STKaiti', 'KaiTi', serif; transform: rotate(-3deg); }.result-kicker { position: relative; margin-bottom: 8px; }.result-sheet h2 { position: relative; font: 800 28px 'STKaiti', 'KaiTi', serif; }.result-score { position: relative; margin: 20px 0 24px; color: var(--vermilion); }.result-score strong { font: 800 88px Georgia, serif; line-height: 1; }.result-score span { font-weight: 800; }.result-stats { position: relative; display: grid; grid-template-columns: repeat(3, 1fr); max-width: 450px; margin: 0 auto; padding: 17px; border-radius: 18px; background: #f5eee8; }.result-stats div + div { border-left: 1px solid #ded1c8; }.result-stats strong, .result-stats span { display: block; }.result-stats strong { font: 800 22px Georgia, serif; }.result-stats span { color: #8c7b73; font-size: 11px; }.lesson-complete-note { position: relative; display: inline-flex; align-items: center; gap: 6px; margin: 22px 0 0; padding: 8px 13px; border-radius: 99px; background: #e4f2e9; color: #397354; font-size: 12px; font-weight: 700; }.result-actions { position: relative; justify-content: center; margin-top: 28px; }

@media (max-width: 680px) {
  .daily-board { margin-inline: 2px; padding: 16px; }.task-list { grid-template-columns: 1fr; }.growth-foot { align-items: flex-start; flex-direction: column; }
  .paper-hero { min-height: 330px; padding: 32px 25px; border-radius: 24px 24px 54px 24px; }.paper-hero::before { display: none; }.hero-copy { max-width: 72%; }.hero-copy h1 { font-size: 34px; }.hero-copy p { font-size: 13px; }.tone-orbit { right: -53px; top: 75px; transform: scale(.72); }.progress-ribbon { margin-inline: 10px; grid-template-columns: auto 1fr; }.progress-best { display: none; }.lesson-grid { grid-template-columns: 1fr 1fr; }.lesson-card { min-height: 188px; padding: 14px; }.lesson-glyphs { font-size: 26px; }.poster-entry { grid-template-columns: auto 1fr; padding: 18px; }.poster-entry-mark { width: 52px; height: 52px; font-size: 26px; }.poster-entry-action { grid-column: 1 / -1; justify-content: center; }.poster-entry::after { display: none; }.practice-banner { grid-template-columns: auto 1fr; padding: 18px; }.practice-stamp { width: 58px; height: 58px; font-size: 32px; }.practice-action, .mistake-action { grid-column: 1 / -1; width: 100%; }.sound-stage { grid-template-columns: 1fr; min-height: auto; padding: 24px 0; }.sound-card { min-height: 330px; }.memory-note { margin: 0 16px; }.study-actions { padding-bottom: 8px; }.study-actions > button { flex: 1; min-width: 0; }.quiz-sheet { min-height: 560px; padding: 50px 16px 24px; }.question-character { font-size: 84px; }.answer-option { padding: 13px 11px; gap: 9px; }.answer-option strong { font-size: 17px; }.answer-feedback { grid-template-columns: auto 1fr; }.answer-feedback button { grid-column: 1 / -1; width: 100%; }.result-sheet { min-height: 570px; padding-inline: 18px; }.result-actions > button { flex: 1; min-width: 0; }
}

@media (max-width: 430px) {
  .hero-copy { max-width: 82%; }.tone-orbit { right: -87px; opacity: .8; }.lesson-grid { grid-template-columns: 1fr; }.lesson-card { min-height: 170px; }.section-heading p { display: none; }.answer-grid { gap: 9px; }.answer-option > span { display: none; }.answer-option { justify-content: center; text-align: center; }.progress-ribbon { padding: 12px; }.progress-seal { width: 50px; height: 50px; }.sound-symbol { font-size: 72px; }
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
  .lesson-card { opacity: 1; }
}
</style>
