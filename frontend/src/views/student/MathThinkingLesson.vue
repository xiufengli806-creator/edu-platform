<template>
  <div v-if="lesson" class="thinking-lesson" data-subject="math">
    <header class="thinking-lesson__header">
      <button type="button" aria-label="退出关卡" @click="exitLesson"><el-icon><Close /></el-icon></button>
      <div class="thinking-lesson__progress"><i :style="{ width: `${lesson.order / 3 * 100}%` }"></i></div>
      <strong>{{ lesson.order }}<small>/3</small></strong>
      <button type="button" aria-label="播放题目" @click="speakQuestion"><el-icon><Headset /></el-icon></button>
    </header>

    <main class="thinking-lesson__main">
      <section class="thinking-question">
        <span>动手试一试</span>
        <h1>{{ lesson.question }}</h1>
        <p>{{ lesson.instruction }}</p>
      </section>

      <section v-if="lesson.kind === 'matching'" class="thinking-board" aria-label="胡萝卜配对操作区">
        <div class="thinking-board__grid" aria-hidden="true"></div>
        <div class="thinking-rabbits">
          <div
            v-for="index in rabbitCount"
            :key="index"
            class="thinking-rabbit-slot"
            :class="{ 'is-matched': matchedSlots.includes(index - 1), 'is-over': hoverSlot === index - 1 }"
            :data-slot="index - 1"
          >
            <span aria-hidden="true">🐰</span>
            <i aria-hidden="true">🥕</i>
          </div>
        </div>
        <div class="thinking-board__divider"><span>一个对一个</span></div>
        <div class="thinking-carrots">
          <button
            v-for="(_, index) in carrotCount"
            :key="index"
            type="button"
            class="thinking-carrot"
            :class="{ 'is-placed': placedTokens.includes(index), 'is-dragging': drag?.token === index, 'is-hinted': hintedTokens.includes(index) }"
            :style="drag?.token === index ? { transform: `translate(${drag.x}px, ${drag.y}px) scale(1.08) rotate(-7deg)` } : undefined"
            :aria-label="`胡萝卜 ${index + 1}`"
            @pointerdown="startDrag($event, index)"
            @pointermove="moveDrag"
            @pointerup="finishDrag($event, index)"
            @pointercancel="cancelDrag"
            @click="quickPlace(index)"
          >🥕</button>
        </div>
        <button v-if="placedTokens.length" type="button" class="thinking-reset" @click="resetBoard">重新摆一摆</button>
      </section>

      <section v-else-if="lesson.kind === 'composition'" class="thinking-compose-board" aria-label="数的组成操作区">
        <div class="thinking-compose-board__grid" aria-hidden="true"></div>
        <div class="thinking-total-badge">
          <small>总数</small>
          <strong>{{ lesson.totalCount }}</strong>
          <span>一直不变</span>
        </div>

        <div class="thinking-split-workbench">
          <article class="thinking-number-box thinking-number-box--left" :class="{ 'is-target': splitLeft === currentTargetLeft }">
            <span>左边</span>
            <strong>{{ splitLeft }}</strong>
            <div class="thinking-counter-field">
              <i v-for="index in splitLeft" :key="`left-${index}`"></i>
            </div>
          </article>

          <div class="thinking-transfer-controls">
            <button type="button" aria-label="向左移动一颗圆片" :disabled="splitRight <= 1" @click="moveCounter('left')">←</button>
            <span>合起来</span>
            <strong>{{ splitLeft }} + {{ splitRight }}</strong>
            <button type="button" aria-label="向右移动一颗圆片" :disabled="splitLeft <= 1" @click="moveCounter('right')">→</button>
          </div>

          <article class="thinking-number-box thinking-number-box--right">
            <span>右边</span>
            <strong>{{ splitRight }}</strong>
            <div class="thinking-counter-field">
              <i v-for="index in splitRight" :key="`right-${index}`"></i>
            </div>
          </article>
        </div>

        <div v-if="isSequenceLesson" class="thinking-compose-records">
          <div>
            <span v-for="left in recordedLeftCounts" :key="left">{{ left }} 和 {{ totalCount - left }} <b>✓</b></span>
          </div>
          <button type="button" :disabled="splitLeft !== currentTargetLeft || sequenceComplete" @click="recordComposition">
            {{ sequenceComplete ? '分法找齐了' : `记录 ${currentTargetLeft} 和 ${totalCount - currentTargetLeft}` }}
          </button>
        </div>
        <p v-else class="thinking-compose-target" :class="{ 'is-ready': boardReady }">
          {{ boardReady ? '摆好了，读一读下面的分合式' : `目标：让左边有 ${currentTargetLeft} 颗` }}
        </p>
      </section>

      <section v-else-if="lesson.kind === 'number-line'" class="thinking-line-board" aria-label="数字轨道操作区">
        <div class="thinking-line-board__sky" aria-hidden="true"><i></i><i></i><i></i></div>
        <div class="thinking-line-summary">
          <span>从 <strong>{{ lesson.startPosition }}</strong> 出发</span>
          <b>走了 {{ stepCount }} 格</b>
          <span>目的地 <strong>{{ lesson.targetPosition }}</strong></span>
        </div>

        <div class="thinking-number-track">
          <div
            v-for="number in lineNumbers"
            :key="number"
            class="thinking-track-stop"
            :class="{ 'is-current': number === currentPosition, 'is-target': number === targetPosition, 'is-travelled': hasTravelled(number) }"
          >
            <div class="thinking-track-marker" aria-hidden="true">
              <span v-if="number === currentPosition">◆</span>
              <i v-if="number === targetPosition">⚑</i>
            </div>
            <button type="button" tabindex="-1" :aria-label="`数字 ${number}`">{{ number }}</button>
          </div>
        </div>

        <div class="thinking-line-controls">
          <button type="button" aria-label="向后走一格" :disabled="currentPosition <= lineStart" @click="moveOnLine(-1)"><span>←</span>向后一步</button>
          <div :class="{ 'is-arrived': boardReady }">
            <small>{{ boardReady ? '到达啦' : directionPrompt }}</small>
            <strong>{{ currentPosition }}</strong>
          </div>
          <button type="button" aria-label="向前走一格" :disabled="currentPosition >= lineEnd" @click="moveOnLine(1)">向前一步<span>→</span></button>
        </div>

        <p class="thinking-line-route">
          <span v-for="(number, index) in travelledRoute" :key="`${number}-${index}`">{{ number }}</span>
        </p>
      </section>

      <section v-else-if="lesson.kind === 'whole-part'" class="thinking-whole-board" aria-label="整体与部分操作区">
        <div class="thinking-whole-board__pattern" aria-hidden="true"></div>
        <div class="thinking-whole-diagram">
          <article class="thinking-whole-total" :class="{ 'is-revealed': lesson.wholePartMode !== 'combine' || wholePartDone }">
            <span>{{ lesson.wholePartMode === 'remove' ? '原来的整体' : '整体' }}</span>
            <strong>{{ lesson.wholePartMode === 'combine' && !wholePartDone ? '?' : wholeCount }}</strong>
            <small>{{ lesson.wholePartMode === 'combine' && !wholePartDone ? '等你来发现' : '一共这么多' }}</small>
          </article>

          <div class="thinking-whole-branches" aria-hidden="true"><i></i><i></i></div>

          <div class="thinking-whole-parts">
            <article class="thinking-part-card thinking-part-card--known">
              <span>{{ lesson.wholePartMode === 'remove' ? '剩下' : '已知部分' }}</span>
              <strong>{{ leftPartValue }}</strong>
              <div><i v-for="index in leftPartValue" :key="`whole-left-${index}`"></i></div>
            </article>
            <article class="thinking-part-card thinking-part-card--action" :class="{ 'is-target': boardReady }">
              <span>{{ lesson.wholePartMode === 'remove' ? '拿走' : lesson.wholePartMode === 'missing' ? '补上的部分' : '另一部分' }}</span>
              <strong>{{ rightPartValue }}</strong>
              <div><i v-for="index in rightPartValue" :key="`whole-right-${index}`"></i></div>
            </article>
          </div>
        </div>

        <div v-if="lesson.wholePartMode === 'combine'" class="thinking-whole-controls thinking-whole-controls--single">
          <button type="button" :disabled="wholePartDone" @click="combineWholeParts">
            <span aria-hidden="true">↗ ↖</span>{{ wholePartDone ? '已经合到一起了' : '合到一起' }}
          </button>
        </div>
        <div v-else class="thinking-whole-controls">
          <button type="button" aria-label="减少一颗圆片" :disabled="partValue <= 0" @click="adjustPart(-1)">−</button>
          <p :class="{ 'is-ready': boardReady }">
            <strong>{{ partValue }}</strong>
            <span>{{ lesson.wholePartMode === 'remove' ? '已经拿走' : '已经补上' }}</span>
          </p>
          <button type="button" :aria-label="lesson.wholePartMode === 'remove' ? '拿走一颗' : '增加一颗圆片'" :disabled="partValue >= maxPartValue" @click="adjustPart(1)">＋</button>
        </div>
        <p class="thinking-whole-check" :class="{ 'is-ready': boardReady }">{{ wholePartStatus }}</p>
      </section>

      <section v-else-if="lesson.kind === 'balance'" class="thinking-balance-board" aria-label="等量关系操作区">
        <div class="thinking-balance-board__grid" aria-hidden="true"></div>
        <div v-if="lesson.balanceMode === 'substitute'" class="thinking-balance-clue">
          <span>线索</span><b>□</b><i>=</i>
          <em v-for="index in lesson.boxValue" :key="`clue-${index}`"></em>
        </div>
        <div class="thinking-scale" :class="balanceClass">
          <div class="thinking-scale__beam">
            <i></i>
            <article class="thinking-scale-pan thinking-scale-pan--left">
              <span>{{ lesson.balanceMode === 'unknown' ? '2 + 盒子' : lesson.balanceMode === 'substitute' ? '盒子 + 2' : '左边' }}</span>
              <div class="thinking-scale-items">
                <b v-if="lesson.balanceMode === 'unknown'" class="thinking-mystery-box"><small>?</small><em>{{ balanceValue }}</em></b>
                <template v-if="lesson.balanceMode === 'substitute'">
                  <b v-if="!substitutionDone" class="thinking-mystery-box"><small>?</small></b>
                  <em v-for="index in substitutionDone ? (lesson.boxValue ?? 0) : 0" :key="`sub-${index}`"></em>
                </template>
                <em v-for="index in lesson.balanceLeftFixed" :key="`balance-left-${index}`"></em>
              </div>
              <strong>{{ balanceLeftLabel }}</strong>
            </article>
            <article class="thinking-scale-pan thinking-scale-pan--right">
              <span>右边</span>
              <div class="thinking-scale-items"><em v-for="index in balanceDisplayedRight" :key="`balance-right-${index}`"></em></div>
              <strong>{{ balanceDisplayedRight }}</strong>
            </article>
          </div>
          <div class="thinking-scale__stand"><span>=</span></div>
        </div>

        <div v-if="lesson.balanceMode === 'substitute'" class="thinking-balance-controls thinking-balance-controls--single">
          <button type="button" :disabled="substitutionDone" @click="substituteBox">
            {{ substitutionDone ? '已经换好了' : `把盒子换成 ${lesson.boxValue} 颗` }}
          </button>
        </div>
        <div v-else class="thinking-balance-controls">
          <button type="button" aria-label="从操作区拿走一颗" :disabled="balanceValue <= 0" @click="adjustBalance(-1)">−</button>
          <p :class="{ 'is-ready': boardReady }"><strong>{{ balanceValue }}</strong><span>{{ lesson.balanceMode === 'unknown' ? '盒子里面' : '右边托盘' }}</span></p>
          <button type="button" :aria-label="lesson.balanceMode === 'unknown' ? '往盒子里增加一颗' : '往右边增加一颗'" :disabled="balanceValue >= balanceMaxValue" @click="adjustBalance(1)">＋</button>
        </div>
        <p class="thinking-balance-status" :class="{ 'is-ready': boardReady }">{{ balanceStatus }}</p>
      </section>

      <section v-else-if="lesson.kind === 'classification'" class="thinking-sort-board" aria-label="分类与记录操作区">
        <div class="thinking-sort-board__paper" aria-hidden="true"></div>

        <template v-if="lesson.sortMode !== 'record'">
          <div class="thinking-sort-tray">
            <span>待整理 · 先选一块</span>
            <div>
              <button
                v-for="item in unplacedSortItems"
                :key="item.id"
                type="button"
                :aria-label="item.label"
                :class="[`is-${item.color}`, { 'is-selected': selectedSortItem === item.id }]"
                @click="selectSortItem(item.id)"
              ><i>{{ sortGlyph(item.shape) }}</i></button>
              <b v-if="!unplacedSortItems.length">整理完成 ✓</b>
            </div>
          </div>

          <div class="thinking-sort-bins" :class="{ 'has-three': sortCategories.length === 3 }">
            <button
              v-for="category in sortCategories"
              :key="category.id"
              type="button"
              :aria-label="`放进${category.label}`"
              :class="{ 'is-ready': Boolean(selectedSortItem) }"
              @click="placeSortItem(category.id)"
            >
              <strong>{{ category.label }}</strong>
              <span>
                <i v-for="item in itemsInCategory(category.id)" :key="item.id" :class="`is-${item.color}`">{{ sortGlyph(item.shape) }}</i>
              </span>
              <small>{{ itemsInCategory(category.id).length }} 件</small>
            </button>
          </div>
          <p class="thinking-sort-status" :class="{ 'is-ready': boardReady }">{{ boardReady ? '每件物品都找到了符合标签的位置' : selectedSortItem ? '现在点一个分类盒' : '点一块积木，再看看盒子标签' }}</p>
        </template>

        <template v-else>
          <div class="thinking-toy-shelf">
            <span>玩具架 · 一共 {{ sortItems.length }} 件</span>
            <div>
              <article v-for="item in sortItems" :key="item.id" :class="`is-${item.color}`">
                <i>{{ sortGlyph(item.shape) }}</i><small>{{ item.label }}</small>
              </article>
            </div>
          </div>

          <div class="thinking-record-chart">
            <article v-for="category in sortCategories" :key="category.id">
              <div class="thinking-record-stack">
                <i v-for="index in recordCounts[category.id] ?? 0" :key="index"></i>
              </div>
              <strong>{{ recordCounts[category.id] ?? 0 }}</strong>
              <span>{{ category.label }}</span>
              <div>
                <button type="button" :aria-label="`给${category.label}减少一格`" :disabled="(recordCounts[category.id] ?? 0) <= 0" @click="adjustRecord(category.id, -1)">−</button>
                <button type="button" :aria-label="`给${category.label}增加一格`" :disabled="(recordCounts[category.id] ?? 0) >= categoryTarget(category.id)" @click="adjustRecord(category.id, 1)">＋</button>
              </div>
            </article>
          </div>
          <p class="thinking-sort-status" :class="{ 'is-ready': boardReady }">{{ boardReady ? '记录好了：一个玩具对应一个小格' : '数一类，记录一类' }}</p>
        </template>
      </section>

      <section class="thinking-discovery" :class="{ 'is-ready': boardReady }">
        <span class="thinking-eyebrow">你发现了什么？</span>
        <div>
          <button v-for="answer in answers" :key="answer.value" type="button" :disabled="!boardReady" :class="{ 'is-selected': selectedAnswer === answer.value, 'is-wrong': wrongAnswer === answer.value }" @click="selectAnswer(answer.value)">
            {{ answer.label }}
          </button>
        </div>
      </section>
    </main>

    <footer class="thinking-lesson__actions">
      <button type="button" class="thinking-hint-button" @click="showHint"><span>✦</span> 给我一点提示</button>
      <button type="button" class="thinking-check-button" :disabled="!canCheck" @click="checkAnswer">检查发现</button>
    </footer>

    <Transition name="thinking-fade">
      <div v-if="hintOpen || successOpen" class="thinking-scrim" @click.self="closeSheets"></div>
    </Transition>

    <Transition name="thinking-sheet">
      <section v-if="hintOpen" class="thinking-sheet thinking-hint-sheet" role="dialog" aria-modal="true" aria-label="提示">
        <div class="thinking-sheet__handle"></div>
        <div class="thinking-hint-level"><span>提示 {{ hintLevel }}</span><i v-for="index in 3" :key="index" :class="{ active: index <= hintLevel }"></i></div>
        <h2>{{ hintTitle }}</h2>
        <p>{{ lesson.hints[hintLevel - 1] }}</p>
        <button type="button" @click="hintOpen = false">我再试试</button>
      </section>
    </Transition>

    <Transition name="thinking-sheet">
      <section v-if="successOpen" class="thinking-sheet thinking-success-sheet" role="dialog" aria-modal="true" aria-label="答题正确">
        <div class="thinking-confetti" aria-hidden="true"><i v-for="index in 7" :key="index"></i></div>
        <div class="thinking-success-mark">✓</div>
        <span class="thinking-eyebrow">发现正确</span>
        <h2>{{ lesson.answerLabel }}</h2>
        <p>{{ lesson.discovery }}</p>
        <div class="thinking-method-card">
          <span>今日方法卡</span>
          <strong>{{ lesson.method }}</strong>
          <small>{{ lesson.methodNote || '不一定要计算，配一配也能比较多少。' }}</small>
        </div>
        <button type="button" @click="finishLesson">{{ nextLesson ? `收下方法卡，进入第 ${nextLesson.order} 关` : '收下方法卡，完成主题' }}</button>
      </section>
    </Transition>

    <Transition name="thinking-toast">
      <div v-if="toast" class="thinking-toast" role="status">{{ toast }}</div>
    </Transition>
  </div>

  <el-empty v-else description="没有找到这个关卡">
    <el-button type="primary" @click="router.push('/student/math/thinking/map')">返回课程地图</el-button>
  </el-empty>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Close, Headset } from '@element-plus/icons-vue'
import { getThinkingLesson, thinkingLessons } from '@/config/mathThinking'
import { useMathThinkingProgress } from '@/composables/useMathThinkingProgress'

const route = useRoute()
const router = useRouter()
const { completeLesson, recordAttempt, recordHint } = useMathThinkingProgress()
const lesson = computed(() => getThinkingLesson(String(route.params.lessonId)))
const matchedSlots = ref<number[]>([])
const placedTokens = ref<number[]>([])
const selectedAnswer = ref<string | null>(null)
const wrongAnswer = ref<string | null>(null)
const hintOpen = ref(false)
const successOpen = ref(false)
const hintLevel = ref(0)
const hintedTokens = ref<number[]>([])
const hoverSlot = ref<number | null>(null)
const toast = ref('')
const splitLeft = ref(1)
const recordedLeftCounts = ref<number[]>([])
const currentPosition = ref(0)
const partValue = ref(0)
const wholePartDone = ref(false)
const balanceValue = ref(0)
const substitutionDone = ref(false)
const sortPlacements = ref<Record<string, string>>({})
const selectedSortItem = ref<string | null>(null)
const recordCounts = ref<Record<string, number>>({})
let toastTimer: number | undefined
let skipClickToken: number | null = null

interface DragState { token: number; startX: number; startY: number; x: number; y: number; moved: boolean }
const drag = ref<DragState | null>(null)

const matchingAnswers: Array<{ value: string; label: string }> = [
  { value: 'equal', label: '正好够' },
  { value: 'more', label: '多 1 根' },
  { value: 'less', label: '少 1 根' },
]

const rabbitCount = computed(() => lesson.value?.rabbitCount ?? 0)
const carrotCount = computed(() => lesson.value?.carrotCount ?? 0)
const totalCount = computed(() => lesson.value?.totalCount ?? 0)
const splitRight = computed(() => Math.max(0, totalCount.value - splitLeft.value))
const targetLeftCounts = computed(() => lesson.value?.targetLeftCounts ?? [])
const currentTargetLeft = computed(() => (
  targetLeftCounts.value[Math.min(recordedLeftCounts.value.length, targetLeftCounts.value.length - 1)] ?? 0
))
const isSequenceLesson = computed(() => targetLeftCounts.value.length > 1)
const sequenceComplete = computed(() => (
  isSequenceLesson.value && recordedLeftCounts.value.length === targetLeftCounts.value.length
))
const answers = computed(() => lesson.value?.choices ?? matchingAnswers)
const lineStart = computed(() => lesson.value?.lineStart ?? 0)
const lineEnd = computed(() => lesson.value?.lineEnd ?? 10)
const startPosition = computed(() => lesson.value?.startPosition ?? 0)
const targetPosition = computed(() => lesson.value?.targetPosition ?? 0)
const lineNumbers = computed(() => Array.from(
  { length: lineEnd.value - lineStart.value + 1 },
  (_, index) => lineStart.value + index,
))
const stepCount = computed(() => Math.abs(currentPosition.value - startPosition.value))
const directionPrompt = computed(() => targetPosition.value >= currentPosition.value ? '向前走' : '向后走')
const travelledRoute = computed(() => {
  const direction = currentPosition.value >= startPosition.value ? 1 : -1
  return Array.from(
    { length: Math.abs(currentPosition.value - startPosition.value) + 1 },
    (_, index) => startPosition.value + index * direction,
  )
})
const wholeCount = computed(() => lesson.value?.wholeCount ?? 0)
const knownPart = computed(() => lesson.value?.knownPart ?? 0)
const targetPart = computed(() => lesson.value?.targetPart ?? 0)
const leftPartValue = computed(() => (
  lesson.value?.wholePartMode === 'remove'
    ? Math.max(0, wholeCount.value - partValue.value)
    : knownPart.value
))
const rightPartValue = computed(() => (
  lesson.value?.wholePartMode === 'combine' ? targetPart.value : partValue.value
))
const maxPartValue = computed(() => (
  lesson.value?.wholePartMode === 'missing'
    ? Math.max(0, wholeCount.value - knownPart.value)
    : wholeCount.value
))
const wholePartStatus = computed(() => {
  if (lesson.value?.wholePartMode === 'combine') {
    return wholePartDone.value ? `${knownPart.value} 和 ${targetPart.value} 合起来是 ${wholeCount.value}` : '两个部分合起来，会得到怎样的整体？'
  }
  if (lesson.value?.wholePartMode === 'remove') {
    return partValue.value === targetPart.value ? `拿走 ${partValue.value}，还剩 ${leftPartValue.value}` : `原来的 ${wholeCount.value} 正在分成两个部分`
  }
  return partValue.value === targetPart.value ? `${knownPart.value} 和 ${partValue.value} 合起来正好是 ${wholeCount.value}` : `现在合起来是 ${knownPart.value + partValue.value}`
})
const balanceRightCount = computed(() => lesson.value?.balanceRightCount ?? 0)
const balanceTargetValue = computed(() => lesson.value?.balanceTargetValue ?? 0)
const balanceLeftTotal = computed(() => {
  const fixed = lesson.value?.balanceLeftFixed ?? 0
  if (lesson.value?.balanceMode === 'unknown') return fixed + balanceValue.value
  if (lesson.value?.balanceMode === 'substitute') return fixed + (lesson.value.boxValue ?? 0)
  return fixed
})
const balanceDisplayedRight = computed(() => (
  lesson.value?.balanceMode === 'fill' ? balanceValue.value : balanceRightCount.value
))
const balanceClass = computed(() => {
  if (balanceLeftTotal.value === balanceDisplayedRight.value) return 'is-balanced'
  return balanceLeftTotal.value > balanceDisplayedRight.value ? 'is-left-heavy' : 'is-right-heavy'
})
const balanceLeftLabel = computed(() => {
  if (lesson.value?.balanceMode === 'unknown') return `${lesson.value.balanceLeftFixed} + □`
  if (lesson.value?.balanceMode === 'substitute') return substitutionDone.value ? `${lesson.value.boxValue} + ${lesson.value.balanceLeftFixed}` : `□ + ${lesson.value.balanceLeftFixed}`
  return String(lesson.value?.balanceLeftFixed ?? 0)
})
const balanceMaxValue = computed(() => Math.max(balanceTargetValue.value + 2, balanceRightCount.value))
const balanceStatus = computed(() => {
  if (lesson.value?.balanceMode === 'substitute') {
    return substitutionDone.value ? `${lesson.value.boxValue} + ${lesson.value.balanceLeftFixed} 和 ${balanceRightCount.value} 一样多` : '先用线索把盒子换成同样多的圆片'
  }
  if (balanceLeftTotal.value === balanceDisplayedRight.value) return '天平站平了：两边一样多'
  return balanceLeftTotal.value > balanceDisplayedRight.value ? '左边多一些，横杆还没有站平' : '右边多一些，横杆还没有站平'
})
const sortItems = computed(() => lesson.value?.sortItems ?? [])
const sortCategories = computed(() => lesson.value?.sortCategories ?? [])
const unplacedSortItems = computed(() => sortItems.value.filter((item) => !sortPlacements.value[item.id]))
const requiredMatches = computed(() => Math.min(rabbitCount.value, carrotCount.value))
const boardReady = computed(() => {
  if (lesson.value?.kind === 'composition') {
    return isSequenceLesson.value ? sequenceComplete.value : splitLeft.value === currentTargetLeft.value
  }
  if (lesson.value?.kind === 'number-line') return currentPosition.value === targetPosition.value
  if (lesson.value?.kind === 'whole-part') {
    return lesson.value.wholePartMode === 'combine'
      ? wholePartDone.value
      : partValue.value === targetPart.value
  }
  if (lesson.value?.kind === 'balance') {
    return lesson.value.balanceMode === 'substitute'
      ? substitutionDone.value
      : balanceValue.value === balanceTargetValue.value
  }
  if (lesson.value?.kind === 'classification') {
    if (lesson.value.sortMode === 'record') {
      return sortCategories.value.every((category) => (
        (recordCounts.value[category.id] ?? 0) === categoryTarget(category.id)
      ))
    }
    return sortItems.value.length > 0 && Object.keys(sortPlacements.value).length === sortItems.value.length
  }
  return matchedSlots.value.length === requiredMatches.value
})
const canCheck = computed(() => boardReady.value && selectedAnswer.value !== null)
const nextLesson = computed(() => {
  if (!lesson.value) return undefined
  return thinkingLessons.find((item) => (
    item.themeId === lesson.value!.themeId && item.order === lesson.value!.order + 1
  ))
})
const hintTitle = computed(() => {
  if (lesson.value?.kind === 'composition') {
    return ['先看总数', '一次移动一个', '读出两部分'][hintLevel.value - 1] ?? '分一分'
  }
  if (lesson.value?.kind === 'number-line') {
    return ['先找出发点', '看清方向', '数移动间隔'][hintLevel.value - 1] ?? '走一走'
  }
  if (lesson.value?.kind === 'whole-part') {
    return ['先看整体', '动手分一分', '合起来检查'][hintLevel.value - 1] ?? '看整体与部分'
  }
  if (lesson.value?.kind === 'balance') {
    return ['先数两边', '让横杆站平', '用相等来检查'][hintLevel.value - 1] ?? '看天平'
  }
  if (lesson.value?.kind === 'classification') {
    return ['先读分类标签', '一次只看一个标准', '数一数检查记录'][hintLevel.value - 1] ?? '分一分'
  }
  return ['先别急着数', '按顺序配一配', '看看谁没配完'][hintLevel.value - 1] ?? '配一配'
})

watch(() => route.params.lessonId, () => resetAll(), { immediate: true })

function firstEmptySlot() {
  return Array.from({ length: rabbitCount.value }, (_, index) => index).find((index) => !matchedSlots.value.includes(index))
}

function placeToken(token: number, slot?: number) {
  if (placedTokens.value.includes(token)) return
  const target = slot ?? firstEmptySlot()
  if (target === undefined || matchedSlots.value.includes(target)) return
  placedTokens.value.push(token)
  matchedSlots.value.push(target)
  hintedTokens.value = hintedTokens.value.filter((item) => item !== token)
}

function quickPlace(token: number) {
  if (skipClickToken === token) {
    skipClickToken = null
    return
  }
  placeToken(token)
}

function startDrag(event: PointerEvent, token: number) {
  if (placedTokens.value.includes(token)) return
  ;(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
  drag.value = { token, startX: event.clientX, startY: event.clientY, x: 0, y: 0, moved: false }
}

function moveDrag(event: PointerEvent) {
  if (!drag.value) return
  drag.value.x = event.clientX - drag.value.startX
  drag.value.y = event.clientY - drag.value.startY
  drag.value.moved = Math.hypot(drag.value.x, drag.value.y) > 6
  const slot = document.elementsFromPoint(event.clientX, event.clientY).find((element) => (element as HTMLElement).dataset.slot !== undefined) as HTMLElement | undefined
  hoverSlot.value = slot ? Number(slot.dataset.slot) : null
}

function finishDrag(event: PointerEvent, token: number) {
  if (!drag.value) return
  if (drag.value.moved) {
    skipClickToken = token
    if (hoverSlot.value !== null) placeToken(token, hoverSlot.value)
  }
  drag.value = null
  hoverSlot.value = null
  ;(event.currentTarget as HTMLElement).releasePointerCapture(event.pointerId)
}

function cancelDrag() {
  drag.value = null
  hoverSlot.value = null
}

function selectAnswer(answer: string) {
  if (!boardReady.value) return
  selectedAnswer.value = answer
  wrongAnswer.value = null
}

function checkAnswer() {
  if (!lesson.value || !selectedAnswer.value) return
  recordAttempt(lesson.value.id)
  if (selectedAnswer.value === lesson.value.answer) {
    completeLesson(lesson.value.id)
    successOpen.value = true
  } else {
    wrongAnswer.value = selectedAnswer.value
    showToast(lesson.value.kind === 'composition'
      ? '再读一读：两边各有几颗，合起来是多少？'
      : lesson.value.kind === 'number-line'
        ? '再看看数字轨道：从哪里出发，实际移动了几格？'
        : lesson.value.kind === 'whole-part'
          ? '再看看故事板：整体和两个部分是什么关系？'
          : lesson.value.kind === 'balance'
            ? '再看看天平：等号两边表示的数量一样多吗？'
            : lesson.value.kind === 'classification'
              ? '再看看分类标签和记录结果：这次是按什么标准整理的？'
              : '再看看：配完以后，哪一边还没有配完？')
  }
}

function showHint() {
  if (!lesson.value) return
  hintLevel.value = Math.min(3, hintLevel.value + 1)
  recordHint(lesson.value.id)
  hintedTokens.value = Array.from({ length: carrotCount.value }, (_, index) => index).filter((index) => !placedTokens.value.includes(index))
  hintOpen.value = true
}

function speakQuestion() {
  if (!lesson.value) return
  if ('speechSynthesis' in window) {
    window.speechSynthesis.cancel()
    const utterance = new SpeechSynthesisUtterance(`${lesson.value.question} ${lesson.value.instruction}`)
    utterance.lang = 'zh-CN'
    utterance.rate = .88
    window.speechSynthesis.speak(utterance)
    showToast('正在读题')
  } else showToast('当前设备暂不支持语音读题')
}

function showToast(message: string) {
  window.clearTimeout(toastTimer)
  toast.value = message
  toastTimer = window.setTimeout(() => { toast.value = '' }, 2200)
}

function resetBoard() {
  matchedSlots.value = []
  placedTokens.value = []
  selectedAnswer.value = null
  wrongAnswer.value = null
  splitLeft.value = 1
  recordedLeftCounts.value = []
  currentPosition.value = startPosition.value
  partValue.value = lesson.value?.startPartCount ?? 0
  wholePartDone.value = false
  balanceValue.value = lesson.value?.balanceStartValue ?? 0
  substitutionDone.value = false
  sortPlacements.value = {}
  selectedSortItem.value = null
  recordCounts.value = Object.fromEntries(sortCategories.value.map((category) => [category.id, 0]))
}

function moveCounter(direction: 'left' | 'right') {
  if (direction === 'left' && splitRight.value > 1) splitLeft.value += 1
  if (direction === 'right' && splitLeft.value > 1) splitLeft.value -= 1
  selectedAnswer.value = null
  wrongAnswer.value = null
}

function recordComposition() {
  if (sequenceComplete.value || splitLeft.value !== currentTargetLeft.value) return
  recordedLeftCounts.value.push(splitLeft.value)
  if (!sequenceComplete.value) splitLeft.value = currentTargetLeft.value
}

function moveOnLine(direction: -1 | 1) {
  const next = currentPosition.value + direction
  if (next < lineStart.value || next > lineEnd.value) return
  currentPosition.value = next
  selectedAnswer.value = null
  wrongAnswer.value = null
}

function combineWholeParts() {
  wholePartDone.value = true
  selectedAnswer.value = null
  wrongAnswer.value = null
}

function adjustPart(delta: -1 | 1) {
  const next = partValue.value + delta
  if (next < 0 || next > maxPartValue.value) return
  partValue.value = next
  selectedAnswer.value = null
  wrongAnswer.value = null
}

function adjustBalance(delta: -1 | 1) {
  const next = balanceValue.value + delta
  if (next < 0 || next > balanceMaxValue.value) return
  balanceValue.value = next
  selectedAnswer.value = null
  wrongAnswer.value = null
}

function substituteBox() {
  substitutionDone.value = true
  selectedAnswer.value = null
  wrongAnswer.value = null
}

function sortGlyph(shape: 'circle' | 'triangle' | 'square') {
  return shape === 'circle' ? '●' : shape === 'triangle' ? '▲' : '■'
}

function selectSortItem(itemId: string) {
  selectedSortItem.value = selectedSortItem.value === itemId ? null : itemId
}

function placeSortItem(categoryId: string) {
  if (!selectedSortItem.value) {
    showToast('先从上面选一块积木')
    return
  }
  const item = sortItems.value.find((entry) => entry.id === selectedSortItem.value)
  if (!item) return
  if (item.category !== categoryId) {
    showToast(lesson.value?.sortMode === 'color' ? '再看看这块积木的颜色' : '再看看这块积木的形状')
    return
  }
  sortPlacements.value = { ...sortPlacements.value, [item.id]: categoryId }
  selectedSortItem.value = null
  selectedAnswer.value = null
  wrongAnswer.value = null
}

function itemsInCategory(categoryId: string) {
  return sortItems.value.filter((item) => sortPlacements.value[item.id] === categoryId)
}

function categoryTarget(categoryId: string) {
  return sortItems.value.filter((item) => item.category === categoryId).length
}

function adjustRecord(categoryId: string, delta: -1 | 1) {
  const current = recordCounts.value[categoryId] ?? 0
  const next = current + delta
  if (next < 0 || next > categoryTarget(categoryId)) return
  recordCounts.value = { ...recordCounts.value, [categoryId]: next }
  selectedAnswer.value = null
  wrongAnswer.value = null
}

function hasTravelled(number: number) {
  const low = Math.min(startPosition.value, currentPosition.value)
  const high = Math.max(startPosition.value, currentPosition.value)
  return number >= low && number <= high
}

function resetAll() {
  resetBoard()
  hintOpen.value = false
  successOpen.value = false
  hintLevel.value = 0
  hintedTokens.value = []
}

function closeSheets() {
  hintOpen.value = false
}

function exitLesson() {
  router.push('/student/math/thinking/map')
}

function finishLesson() {
  if (!lesson.value) return
  // 再次幂等写入，确保用户通过方法卡按钮离开时解锁状态已经落盘。
  completeLesson(lesson.value.id)
  successOpen.value = false
  if (nextLesson.value) {
    router.push(`/student/math/thinking/lesson/${nextLesson.value.id}`)
  } else {
    router.push('/student/math/thinking/map')
  }
}

onBeforeUnmount(() => {
  window.clearTimeout(toastTimer)
  window.speechSynthesis?.cancel()
})
</script>

<style scoped>
.thinking-lesson {
  --lesson-indigo: #3846a8;
  --lesson-paper: #fbf5e9;
  position: relative;
  display: flex;
  width: min(760px, 100%);
  min-height: min(880px, calc(100dvh - 24px));
  flex-direction: column;
  overflow: hidden;
  margin: 0 auto;
  border-radius: 28px;
  color: #20243c;
  background-color: var(--lesson-paper);
  background-image: radial-gradient(rgba(37,42,71,.14) .65px, transparent .65px);
  background-size: 9px 9px;
  box-shadow: 0 18px 55px rgba(32,36,60,.13);
}
.thinking-lesson__header { display: flex; min-height: 68px; align-items: center; gap: 12px; padding: 14px 18px 8px; }
.thinking-lesson__header button { display: grid; width: 42px; height: 42px; flex: 0 0 auto; place-items: center; border: 0; border-radius: 14px; color: var(--lesson-indigo); background: rgba(255,255,255,.76); cursor: pointer; }
.thinking-lesson__header strong { color: var(--lesson-indigo); font-size: 13px; }.thinking-lesson__header small { margin-left: 3px; color: #77798a; font-size: 9px; }
.thinking-lesson__progress { height: 8px; flex: 1; overflow: hidden; border-radius: 99px; background: #e1d7c7; }
.thinking-lesson__progress i { display: block; height: 100%; border-radius: inherit; background: var(--lesson-indigo); transition: width .5s ease; }
.thinking-lesson__main { flex: 1; overflow-y: auto; padding: 8px clamp(16px, 5vw, 38px) 100px; scrollbar-width: none; }
.thinking-question { padding: 10px 4px 18px; text-align: center; }
.thinking-question > span { color: #f07855; font-size: 10px; font-weight: 800; letter-spacing: .1em; }
.thinking-question h1 { max-width: 520px; margin: 10px auto 6px; font-size: clamp(22px, 4vw, 29px); line-height: 1.45; }
.thinking-question p { margin: 0; color: #77798a; font-size: 11px; }
.thinking-board { position: relative; min-height: 330px; overflow: hidden; padding: 28px 20px 16px; border: 1px solid rgba(32,36,60,.08); border-radius: 28px 28px 28px 9px; background: rgba(255,253,250,.91); box-shadow: 0 10px 28px rgba(55,52,82,.1); }
.thinking-board__grid { position: absolute; inset: 0; opacity: .32; background-image: linear-gradient(rgba(56,70,168,.08) 1px, transparent 1px), linear-gradient(90deg, rgba(56,70,168,.08) 1px, transparent 1px); background-size: 25px 25px; }
.thinking-rabbits, .thinking-carrots { position: relative; display: flex; min-height: 78px; align-items: center; justify-content: center; gap: clamp(10px, 4vw, 22px); }
.thinking-rabbit-slot { position: relative; display: grid; width: 78px; height: 78px; place-items: center; border: 1px dashed rgba(56,70,168,.28); border-radius: 22px 22px 22px 7px; background: rgba(231,233,251,.42); transition: .18s ease; }
.thinking-rabbit-slot > span { font-size: 33px; filter: saturate(.75); }
.thinking-rabbit-slot i { position: absolute; display: none; right: -6px; bottom: -6px; width: 32px; height: 32px; place-items: center; border-radius: 50%; background: #ffca66; box-shadow: 0 4px 0 rgba(217,146,39,.18); font-style: normal; }
.thinking-rabbit-slot.is-matched i { display: grid; animation: thinking-pop .3s ease both; }
.thinking-rabbit-slot.is-over { border-color: #f07855; background: rgba(240,120,85,.09); transform: translateY(-4px); }
.thinking-board__divider { position: relative; display: flex; height: 48px; align-items: center; color: #77798a; font-size: 8px; letter-spacing: .1em; }
.thinking-board__divider::before, .thinking-board__divider::after { height: 1px; flex: 1; background: #ded5c6; content: ''; }.thinking-board__divider span { margin: 0 9px; }
.thinking-carrot { position: relative; z-index: 3; width: 56px; height: 56px; padding: 0; border: 0; border-radius: 18px 18px 18px 6px; background: #fff4dd; box-shadow: inset 0 -3px 0 rgba(217,146,39,.15), 0 5px 12px rgba(55,52,82,.08); font-size: 27px; cursor: grab; touch-action: none; transition: opacity .18s ease, transform .18s ease; }
.thinking-carrot.is-dragging { z-index: 10; cursor: grabbing; transition: none; }
.thinking-carrot.is-placed { opacity: 0; pointer-events: none; transform: scale(.3); }
.thinking-carrot.is-hinted { animation: thinking-carrot-hint .7s ease 3; }
.thinking-reset { position: relative; display: block; margin: 10px auto 0; border: 0; color: var(--lesson-indigo); background: transparent; font-size: 10px; cursor: pointer; }
.thinking-compose-board { position: relative; min-height: 340px; overflow: hidden; padding: 22px 18px 18px; border: 1px solid rgba(32,36,60,.08); border-radius: 28px 28px 28px 9px; background: rgba(255,253,250,.94); box-shadow: 0 10px 28px rgba(55,52,82,.1); }
.thinking-compose-board__grid { position: absolute; inset: 0; opacity: .35; background-image: linear-gradient(rgba(56,70,168,.07) 1px, transparent 1px), linear-gradient(90deg, rgba(56,70,168,.07) 1px, transparent 1px); background-size: 25px 25px; }
.thinking-total-badge { position: relative; display: flex; width: max-content; align-items: baseline; gap: 7px; margin: 0 auto 22px; padding: 8px 14px; border: 1px solid rgba(56,70,168,.13); border-radius: 13px 13px 13px 4px; color: var(--lesson-indigo); background: #eef0ff; transform: rotate(-1deg); }
.thinking-total-badge small { font-size: 9px; font-weight: 800; letter-spacing: .1em; }.thinking-total-badge strong { font-size: 25px; line-height: 1; }.thinking-total-badge span { color: #77798a; font-size: 9px; }
.thinking-split-workbench { position: relative; display: grid; grid-template-columns: minmax(100px, 1fr) 92px minmax(100px, 1fr); align-items: stretch; gap: 10px; }
.thinking-number-box { display: flex; min-height: 160px; flex-direction: column; align-items: center; padding: 13px 10px; border: 2px solid rgba(32,36,60,.08); border-radius: 24px 24px 24px 8px; background: #fff7e5; box-shadow: inset 0 -5px 0 rgba(217,146,39,.08); transition: .22s ease; }
.thinking-number-box--right { background: #e9f5ef; box-shadow: inset 0 -5px 0 rgba(103,168,135,.08); }.thinking-number-box.is-target { border-color: #f07855; box-shadow: 0 0 0 5px rgba(240,120,85,.08), inset 0 -5px 0 rgba(217,146,39,.08); transform: translateY(-3px); }
.thinking-number-box > span { color: #77798a; font-size: 9px; font-weight: 800; }.thinking-number-box > strong { margin: 2px 0 8px; color: #f07855; font: 800 27px var(--font-family-display); }.thinking-number-box--right > strong { color: #4e876d; }
.thinking-counter-field { display: flex; max-width: 112px; flex-wrap: wrap; justify-content: center; gap: 7px; }.thinking-counter-field i { width: 24px; height: 24px; border: 5px solid rgba(255,255,255,.7); border-radius: 50%; background: #ffb957; box-shadow: 0 3px 0 rgba(217,146,39,.2); animation: thinking-pop .3s ease both; }.thinking-number-box--right .thinking-counter-field i { background: #7fb99b; box-shadow: 0 3px 0 rgba(78,135,109,.18); }
.thinking-transfer-controls { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 5px; }.thinking-transfer-controls button { display: grid; width: 48px; height: 36px; place-items: center; border: 0; border-radius: 12px 12px 12px 4px; color: white; background: var(--lesson-indigo); box-shadow: inset 0 -3px 0 rgba(31,39,102,.25); font-size: 20px; cursor: pointer; }.thinking-transfer-controls button:disabled { color: #aaa69c; background: #e1dbd0; box-shadow: none; cursor: not-allowed; }.thinking-transfer-controls span { margin-top: 3px; color: #77798a; font-size: 8px; }.thinking-transfer-controls strong { color: var(--lesson-indigo); font-size: 13px; }
.thinking-compose-target { position: relative; margin: 17px 0 0; color: #77798a; font-size: 10px; font-weight: 700; text-align: center; }.thinking-compose-target.is-ready { color: #4e876d; }
.thinking-compose-records { position: relative; margin-top: 16px; text-align: center; }.thinking-compose-records > div { display: flex; min-height: 28px; justify-content: center; gap: 6px; }.thinking-compose-records span { padding: 5px 8px; border-radius: 9px; color: #4e876d; background: #e4f1eb; font-size: 9px; font-weight: 750; }.thinking-compose-records b { margin-left: 2px; }.thinking-compose-records > button { min-width: 170px; min-height: 36px; margin-top: 8px; border: 0; border-radius: 12px; color: white; background: #f07855; font-size: 10px; font-weight: 800; cursor: pointer; }.thinking-compose-records > button:disabled { color: #9d998f; background: #ded7ca; cursor: not-allowed; }.thinking-compose-records > button:disabled:last-child { color: #4e876d; background: #e4f1eb; }
.thinking-line-board { position: relative; min-height: 335px; overflow: hidden; padding: 24px 18px 18px; border: 1px solid rgba(32,36,60,.08); border-radius: 28px 28px 28px 9px; background: linear-gradient(180deg, #eef5f5 0 49%, #fffaf0 49%); box-shadow: 0 10px 28px rgba(55,52,82,.1); }
.thinking-line-board__sky { position: absolute; inset: 0 0 51%; overflow: hidden; opacity: .6; }.thinking-line-board__sky::after { position: absolute; right: 8%; bottom: -28px; width: 135px; height: 70px; border-radius: 50% 50% 0 0; background: #dcecdf; content: ''; }.thinking-line-board__sky i { position: absolute; width: 42px; height: 14px; border-radius: 99px; background: rgba(255,255,255,.85); }.thinking-line-board__sky i::after { position: absolute; width: 20px; height: 20px; left: 8px; top: -8px; border-radius: 50%; background: inherit; content: ''; }.thinking-line-board__sky i:first-child { left: 9%; top: 28px; }.thinking-line-board__sky i:nth-child(2) { right: 18%; top: 52px; transform: scale(.7); }.thinking-line-board__sky i:nth-child(3) { left: 43%; top: 88px; transform: scale(.48); }
.thinking-line-summary { position: relative; display: flex; align-items: center; justify-content: space-between; gap: 8px; margin: 0 auto 54px; color: #77798a; font-size: 9px; font-weight: 750; }.thinking-line-summary span { padding: 7px 9px; border-radius: 11px; background: rgba(255,255,255,.75); }.thinking-line-summary strong { color: var(--lesson-indigo); font-size: 15px; }.thinking-line-summary b { color: #f07855; font-size: 10px; }
.thinking-number-track { position: relative; display: grid; grid-template-columns: repeat(11, minmax(22px, 1fr)); align-items: center; padding: 0 2px; }.thinking-number-track::before { position: absolute; right: 12px; left: 12px; top: 14px; height: 7px; border-radius: 99px; background: repeating-linear-gradient(90deg, #596078 0 14px, #f7f0e3 14px 20px); box-shadow: 0 5px 0 rgba(32,36,60,.1); content: ''; }
.thinking-track-stop { position: relative; display: flex; min-width: 0; flex-direction: column; align-items: center; }.thinking-track-stop::before { position: relative; z-index: 2; width: 13px; height: 13px; margin: 10px 0 7px; border: 3px solid #fffaf0; border-radius: 50%; background: #9da0ad; box-shadow: 0 2px 0 rgba(32,36,60,.12); content: ''; }.thinking-track-stop b { display: grid; width: 25px; height: 27px; place-items: center; border-radius: 9px 9px 9px 3px; color: #5c5f70; background: rgba(255,255,255,.82); font-size: 10px; transition: .2s ease; }
.thinking-track-marker { position: absolute; z-index: 4; bottom: 50px; display: grid; min-height: 30px; place-items: center; }.thinking-track-marker span { display: grid; width: 30px; height: 30px; place-items: center; border-radius: 50% 50% 50% 8px; color: #ffca66; background: var(--lesson-indigo); box-shadow: 0 5px 0 rgba(56,70,168,.18); font-size: 13px; animation: thinking-hop .28s ease both; }.thinking-track-marker i { position: absolute; left: 8px; bottom: -42px; color: #f07855; font-size: 25px; font-style: normal; transform: rotate(-7deg); }
.thinking-track-stop.is-travelled::before { background: #ffca66; }.thinking-track-stop.is-travelled b { color: var(--lesson-indigo); background: #fff0c9; }.thinking-track-stop.is-current b { color: white; background: var(--lesson-indigo); transform: translateY(3px) scale(1.06); }.thinking-track-stop.is-target::before { box-shadow: 0 0 0 5px rgba(240,120,85,.14); }
.thinking-line-controls { position: relative; display: grid; grid-template-columns: 1fr 72px 1fr; align-items: center; gap: 10px; margin-top: 28px; }.thinking-line-controls > button { display: flex; min-height: 47px; align-items: center; justify-content: center; gap: 6px; border: 0; border-radius: 15px 15px 15px 5px; color: white; background: #596078; box-shadow: inset 0 -3px 0 rgba(32,36,60,.2); font-size: 10px; font-weight: 800; cursor: pointer; }.thinking-line-controls > button:last-child { background: var(--lesson-indigo); }.thinking-line-controls > button span { font-size: 18px; }.thinking-line-controls > button:disabled { color: #a7a399; background: #ddd7cc; box-shadow: none; cursor: not-allowed; }.thinking-line-controls > div { display: flex; width: 68px; height: 68px; flex-direction: column; align-items: center; justify-content: center; border: 2px solid rgba(56,70,168,.15); border-radius: 50% 50% 50% 17px; color: var(--lesson-indigo); background: white; box-shadow: 0 6px 0 rgba(56,70,168,.09); }.thinking-line-controls > div.is-arrived { border-color: #7fb99b; color: #4e876d; background: #e4f1eb; animation: thinking-pop .35s ease both; }.thinking-line-controls small { font-size: 8px; }.thinking-line-controls strong { font-size: 24px; line-height: 1; }
.thinking-line-route { position: relative; display: flex; min-height: 26px; align-items: center; justify-content: center; gap: 14px; margin: 12px 0 0; }.thinking-line-route span { position: relative; color: #77798a; font-size: 9px; font-weight: 800; }.thinking-line-route span:not(:last-child)::after { position: absolute; left: calc(100% + 4px); color: #f07855; content: '›'; }
.thinking-whole-board { position: relative; min-height: 365px; overflow: hidden; padding: 20px 18px 17px; border: 1px solid rgba(32,36,60,.08); border-radius: 28px 28px 28px 9px; background: #fffdf8; box-shadow: 0 10px 28px rgba(55,52,82,.1); }
.thinking-whole-board__pattern { position: absolute; inset: 0; opacity: .38; background-image: radial-gradient(rgba(56,70,168,.12) 1px, transparent 1px); background-size: 17px 17px; }
.thinking-whole-diagram { position: relative; max-width: 440px; margin: 0 auto; }
.thinking-whole-total { display: grid; width: 112px; height: 82px; place-items: center; margin: 0 auto; border: 2px dashed rgba(56,70,168,.24); border-radius: 28px 28px 28px 9px; color: #77798a; background: #f1f1f8; box-shadow: 0 6px 0 rgba(56,70,168,.06); transition: .28s ease; }
.thinking-whole-total.is-revealed { border-style: solid; border-color: rgba(56,70,168,.22); color: var(--lesson-indigo); background: #e8eafd; transform: translateY(-2px); }
.thinking-whole-total span { align-self: end; font-size: 8px; font-weight: 800; letter-spacing: .08em; }.thinking-whole-total strong { font: 800 28px/1 var(--font-family-display); }.thinking-whole-total small { align-self: start; color: #8a8b99; font-size: 8px; }
.thinking-whole-branches { position: relative; width: 52%; height: 34px; margin: 0 auto; border-top: 2px solid #c9c3ba; }.thinking-whole-branches::before { position: absolute; top: -18px; left: 50%; width: 2px; height: 18px; background: #c9c3ba; content: ''; }.thinking-whole-branches i { position: absolute; top: 0; width: 2px; height: 34px; background: #c9c3ba; }.thinking-whole-branches i:first-child { left: 0; }.thinking-whole-branches i:last-child { right: 0; }
.thinking-whole-parts { display: grid; grid-template-columns: 1fr 1fr; gap: 30px; }
.thinking-part-card { display: flex; min-height: 112px; flex-direction: column; align-items: center; padding: 11px 10px; border: 2px solid rgba(32,36,60,.08); border-radius: 22px 22px 22px 7px; background: #fff4da; box-shadow: inset 0 -5px 0 rgba(217,146,39,.08); transition: .25s ease; }
.thinking-part-card--action { background: #e8f4ee; box-shadow: inset 0 -5px 0 rgba(78,135,109,.07); }.thinking-part-card--action.is-target { border-color: #67a887; box-shadow: 0 0 0 5px rgba(103,168,135,.1), inset 0 -5px 0 rgba(78,135,109,.07); transform: translateY(-3px); }
.thinking-part-card > span { color: #77798a; font-size: 8px; font-weight: 800; }.thinking-part-card > strong { margin: 2px 0 6px; color: #d88427; font: 800 23px/1 var(--font-family-display); }.thinking-part-card--action > strong { color: #4e876d; }
.thinking-part-card > div { display: flex; max-width: 130px; flex-wrap: wrap; justify-content: center; gap: 5px; }.thinking-part-card i { width: 18px; height: 18px; border: 4px solid rgba(255,255,255,.7); border-radius: 50%; background: #ffb957; box-shadow: 0 2px 0 rgba(217,146,39,.18); animation: thinking-pop .25s ease both; }.thinking-part-card--action i { background: #7fb99b; box-shadow: 0 2px 0 rgba(78,135,109,.17); }
.thinking-whole-controls { position: relative; display: grid; max-width: 290px; grid-template-columns: 54px 1fr 54px; align-items: center; gap: 12px; margin: 15px auto 0; }.thinking-whole-controls > button { display: grid; width: 54px; height: 46px; place-items: center; border: 0; border-radius: 15px 15px 15px 5px; color: white; background: var(--lesson-indigo); box-shadow: inset 0 -3px 0 rgba(31,39,102,.25); font-size: 23px; font-weight: 800; cursor: pointer; }.thinking-whole-controls > button:disabled { color: #aaa69c; background: #ddd7cc; box-shadow: none; cursor: not-allowed; }
.thinking-whole-controls p { display: flex; min-height: 52px; flex-direction: column; align-items: center; justify-content: center; margin: 0; border-radius: 15px; color: var(--lesson-indigo); background: #edeefe; }.thinking-whole-controls p.is-ready { color: #4e876d; background: #e4f1eb; }.thinking-whole-controls p strong { font-size: 20px; line-height: 1; }.thinking-whole-controls p span { margin-top: 3px; font-size: 8px; font-weight: 750; }
.thinking-whole-controls--single { display: block; max-width: 220px; }.thinking-whole-controls--single > button { display: flex; width: 100%; height: 48px; align-items: center; justify-content: center; gap: 12px; font-size: 11px; }.thinking-whole-controls--single > button span { color: #ffca66; font-size: 18px; }
.thinking-whole-check { position: relative; min-height: 16px; margin: 10px 0 0; color: #77798a; font-size: 9px; font-weight: 750; text-align: center; }.thinking-whole-check.is-ready { color: #4e876d; }
.thinking-balance-board { position: relative; min-height: 385px; overflow: hidden; padding: 18px 18px 16px; border: 1px solid rgba(32,36,60,.08); border-radius: 28px 28px 28px 9px; background: linear-gradient(180deg, #eef4f0 0 66%, #fffaf0 66%); box-shadow: 0 10px 28px rgba(55,52,82,.1); }
.thinking-balance-board__grid { position: absolute; inset: 0 0 34%; opacity: .35; background-image: linear-gradient(rgba(56,70,168,.07) 1px, transparent 1px), linear-gradient(90deg, rgba(56,70,168,.07) 1px, transparent 1px); background-size: 25px 25px; }
.thinking-balance-clue { position: relative; z-index: 3; display: flex; width: max-content; min-height: 39px; align-items: center; gap: 6px; margin: 0 auto -34px; padding: 6px 12px; border: 1px dashed rgba(56,70,168,.25); border-radius: 13px 13px 13px 4px; color: var(--lesson-indigo); background: rgba(255,255,255,.82); }.thinking-balance-clue span { color: #77798a; font-size: 8px; font-weight: 800; letter-spacing: .08em; }.thinking-balance-clue b { display: grid; width: 24px; height: 24px; place-items: center; border-radius: 7px 7px 7px 2px; color: white; background: var(--lesson-indigo); }.thinking-balance-clue i { font-style: normal; font-weight: 800; }.thinking-balance-clue em, .thinking-scale-items > em { width: 16px; height: 16px; border: 3px solid rgba(255,255,255,.7); border-radius: 50%; background: #ffb957; box-shadow: 0 2px 0 rgba(217,146,39,.18); animation: thinking-pop .25s ease both; }
.thinking-scale { position: relative; height: 224px; max-width: 470px; margin: 0 auto; }
.thinking-scale__beam { position: absolute; z-index: 2; top: 82px; left: 10%; width: 80%; height: 7px; border-radius: 99px; background: #596078; box-shadow: 0 4px 0 rgba(32,36,60,.12); transform-origin: center; transition: transform .45s cubic-bezier(.22,1,.36,1); }.thinking-scale.is-left-heavy .thinking-scale__beam { transform: rotate(-4deg); }.thinking-scale.is-right-heavy .thinking-scale__beam { transform: rotate(4deg); }.thinking-scale.is-balanced .thinking-scale__beam { background: #4e876d; transform: rotate(0); }
.thinking-scale__beam > i { position: absolute; top: 2px; left: 50%; width: 12px; height: 12px; border: 3px solid #fff; border-radius: 50%; background: #ffca66; transform: translate(-50%, -50%); }
.thinking-scale-pan { position: absolute; top: 29px; display: flex; width: 148px; min-height: 108px; flex-direction: column; align-items: center; padding: 10px 9px 8px; border: 2px solid rgba(32,36,60,.09); border-radius: 21px 21px 21px 7px; background: #fff5db; box-shadow: 0 6px 0 rgba(217,146,39,.1); }.thinking-scale-pan::before { position: absolute; left: 50%; bottom: 100%; width: 1px; height: 31px; background: #8f9098; content: ''; }.thinking-scale-pan--left { left: -4%; }.thinking-scale-pan--right { right: -4%; background: #e6f2ec; box-shadow: 0 6px 0 rgba(78,135,109,.09); }.thinking-scale-pan > span { color: #77798a; font-size: 8px; font-weight: 800; }.thinking-scale-pan > strong { margin-top: auto; color: #d88427; font-size: 10px; }.thinking-scale-pan--right > strong { color: #4e876d; }
.thinking-scale-items { display: flex; min-height: 48px; max-width: 126px; flex-wrap: wrap; align-content: center; justify-content: center; gap: 5px; margin: 3px 0 2px; }.thinking-scale-pan--right .thinking-scale-items > em { background: #7fb99b; box-shadow: 0 2px 0 rgba(78,135,109,.17); }
.thinking-mystery-box { display: grid; width: 42px; min-height: 42px; place-items: center; border: 2px solid rgba(56,70,168,.2); border-radius: 11px 11px 11px 3px; color: white; background: var(--lesson-indigo); box-shadow: inset 0 -4px 0 rgba(31,39,102,.22); }.thinking-mystery-box small { grid-area: 1 / 1; font-size: 18px; }.thinking-mystery-box em { align-self: end; margin-bottom: 3px; color: #ffca66; font-size: 8px; font-style: normal; }.thinking-mystery-box em + small { opacity: .3; }
.thinking-scale__stand { position: absolute; top: 86px; left: 50%; width: 12px; height: 122px; background: #77798a; transform: translateX(-50%); }.thinking-scale__stand::after { position: absolute; width: 104px; height: 13px; left: 50%; bottom: -3px; border-radius: 99px 99px 6px 6px; background: #596078; box-shadow: 0 4px 0 rgba(32,36,60,.12); content: ''; transform: translateX(-50%); }.thinking-scale__stand span { position: absolute; z-index: 2; top: 51px; left: 50%; display: grid; width: 42px; height: 42px; place-items: center; border: 5px solid #f8f2e6; border-radius: 50%; color: white; background: var(--lesson-indigo); box-shadow: 0 4px 0 rgba(56,70,168,.15); font-size: 20px; font-weight: 800; transform: translateX(-50%); }
.thinking-balance-controls { position: relative; z-index: 3; display: grid; max-width: 290px; grid-template-columns: 54px 1fr 54px; align-items: center; gap: 12px; margin: -2px auto 0; }.thinking-balance-controls > button { display: grid; width: 54px; height: 46px; place-items: center; border: 0; border-radius: 15px 15px 15px 5px; color: white; background: var(--lesson-indigo); box-shadow: inset 0 -3px 0 rgba(31,39,102,.25); font-size: 23px; font-weight: 800; cursor: pointer; }.thinking-balance-controls > button:disabled { color: #aaa69c; background: #ddd7cc; box-shadow: none; cursor: not-allowed; }.thinking-balance-controls p { display: flex; min-height: 52px; flex-direction: column; align-items: center; justify-content: center; margin: 0; border-radius: 15px; color: var(--lesson-indigo); background: #edeefe; }.thinking-balance-controls p.is-ready { color: #4e876d; background: #e4f1eb; }.thinking-balance-controls p strong { font-size: 20px; line-height: 1; }.thinking-balance-controls p span { margin-top: 3px; font-size: 8px; font-weight: 750; }
.thinking-balance-controls--single { display: block; max-width: 220px; }.thinking-balance-controls--single > button { width: 100%; height: 48px; padding: 0 12px; font-size: 11px; }
.thinking-balance-status { position: relative; z-index: 3; min-height: 16px; margin: 9px 0 0; color: #77798a; font-size: 9px; font-weight: 750; text-align: center; }.thinking-balance-status.is-ready { color: #4e876d; }
.thinking-sort-board { position: relative; min-height: 385px; overflow: hidden; padding: 19px 17px 15px; border: 1px solid rgba(32,36,60,.08); border-radius: 28px 28px 28px 9px; background: #fffdf8; box-shadow: 0 10px 28px rgba(55,52,82,.1); }
.thinking-sort-board__paper { position: absolute; inset: 0; opacity: .42; background-image: linear-gradient(rgba(56,70,168,.07) 1px, transparent 1px); background-size: 100% 25px; }
.thinking-sort-tray, .thinking-toy-shelf { position: relative; padding: 12px 13px 13px; border: 1px dashed rgba(56,70,168,.23); border-radius: 18px 18px 18px 6px; background: rgba(241,240,247,.78); }.thinking-sort-tray > span, .thinking-toy-shelf > span { display: block; margin-bottom: 9px; color: #77798a; font-size: 8px; font-weight: 800; letter-spacing: .08em; }.thinking-sort-tray > div { display: flex; min-height: 52px; align-items: center; justify-content: center; gap: 10px; }.thinking-sort-tray button { display: grid; width: 48px; height: 48px; place-items: center; border: 2px solid transparent; border-radius: 15px 15px 15px 5px; color: #f07855; background: white; box-shadow: 0 4px 0 rgba(32,36,60,.07); cursor: pointer; transition: .18s ease; }.thinking-sort-tray button.is-green { color: #67a887; }.thinking-sort-tray button.is-indigo { color: #4b56b8; }.thinking-sort-tray button.is-selected { border-color: currentColor; box-shadow: 0 0 0 5px color-mix(in srgb, currentColor 13%, transparent); transform: translateY(-5px) rotate(-3deg); }.thinking-sort-tray button i { font-size: 24px; font-style: normal; }.thinking-sort-tray b { color: #4e876d; font-size: 11px; }
.thinking-sort-bins { position: relative; display: grid; grid-template-columns: repeat(2, 1fr); gap: 13px; margin-top: 18px; }.thinking-sort-bins.has-three { grid-template-columns: repeat(3, 1fr); gap: 8px; }.thinking-sort-bins > button { display: flex; min-height: 145px; flex-direction: column; align-items: center; padding: 11px 8px 9px; border: 2px solid rgba(32,36,60,.08); border-radius: 24px 24px 16px 16px; color: #77798a; background: #fff3d9; box-shadow: inset 0 -7px 0 rgba(217,146,39,.09); cursor: pointer; transition: .2s ease; }.thinking-sort-bins > button:nth-child(2) { background: #e7f3ed; box-shadow: inset 0 -7px 0 rgba(78,135,109,.07); }.thinking-sort-bins > button:nth-child(3) { background: #e9eafd; box-shadow: inset 0 -7px 0 rgba(56,70,168,.07); }.thinking-sort-bins > button.is-ready { border-color: rgba(56,70,168,.32); transform: translateY(-3px); }.thinking-sort-bins strong { color: #20243c; font-size: 10px; }.thinking-sort-bins > button > span { display: flex; min-height: 74px; flex-wrap: wrap; align-content: center; justify-content: center; gap: 7px; }.thinking-sort-bins > button > span i { font-size: 22px; font-style: normal; animation: thinking-pop .3s ease both; }.thinking-sort-bins i.is-orange { color: #f07855; }.thinking-sort-bins i.is-green { color: #67a887; }.thinking-sort-bins i.is-indigo { color: #4b56b8; }.thinking-sort-bins small { margin-top: auto; font-size: 8px; font-weight: 800; }
.thinking-sort-status { position: relative; min-height: 17px; margin: 12px 0 0; color: #77798a; font-size: 9px; font-weight: 750; text-align: center; }.thinking-sort-status.is-ready { color: #4e876d; }
.thinking-toy-shelf > div { display: grid; grid-template-columns: repeat(6, 1fr); gap: 7px; }.thinking-toy-shelf article { display: flex; min-width: 0; flex-direction: column; align-items: center; gap: 3px; padding: 7px 2px 5px; border-radius: 11px 11px 11px 4px; color: #f07855; background: white; }.thinking-toy-shelf article.is-green { color: #67a887; }.thinking-toy-shelf article.is-indigo { color: #4b56b8; }.thinking-toy-shelf article i { font-size: 20px; font-style: normal; }.thinking-toy-shelf article small { color: #77798a; font-size: 7px; }
.thinking-record-chart { position: relative; display: grid; height: 220px; grid-template-columns: repeat(3, 1fr); align-items: end; gap: 10px; margin-top: 12px; padding: 12px 10px 10px; border-left: 2px solid #c9c3ba; border-bottom: 2px solid #c9c3ba; }.thinking-record-chart > article { display: flex; min-width: 0; flex-direction: column; align-items: center; }.thinking-record-stack { display: flex; min-height: 94px; flex-direction: column-reverse; justify-content: flex-start; gap: 4px; }.thinking-record-stack i { width: 55px; height: 25px; border: 3px solid rgba(255,255,255,.7); border-radius: 8px 8px 8px 3px; background: #ffba58; box-shadow: 0 2px 0 rgba(217,146,39,.17); animation: thinking-pop .25s ease both; }.thinking-record-chart > article:nth-child(2) .thinking-record-stack i { background: #7fb99b; }.thinking-record-chart > article:nth-child(3) .thinking-record-stack i { background: #6974cd; }.thinking-record-chart > article > strong { color: var(--lesson-indigo); font-size: 18px; }.thinking-record-chart > article > span { color: #77798a; font-size: 9px; font-weight: 800; }.thinking-record-chart > article > div:last-child { display: flex; gap: 5px; margin-top: 6px; }.thinking-record-chart button { display: grid; width: 36px; height: 30px; place-items: center; border: 0; border-radius: 10px 10px 10px 3px; color: white; background: var(--lesson-indigo); font-size: 17px; font-weight: 800; cursor: pointer; }.thinking-record-chart button:disabled { color: #aaa69c; background: #ddd7cc; cursor: not-allowed; }
.thinking-discovery { padding: 24px 2px 6px; text-align: center; opacity: .42; transition: opacity .25s ease; }.thinking-discovery.is-ready { opacity: 1; }
.thinking-discovery > div { display: grid; grid-template-columns: repeat(3, 1fr); gap: 9px; margin-top: 11px; }
.thinking-discovery button { min-height: 46px; border: 1px solid rgba(32,36,60,.13); border-radius: 15px; color: #20243c; background: rgba(255,255,255,.76); font-weight: 750; cursor: pointer; transition: .18s ease; }
.thinking-discovery button.is-selected { border-color: var(--lesson-indigo); color: white; background: var(--lesson-indigo); box-shadow: 0 5px 0 rgba(56,70,168,.15); }
.thinking-discovery button.is-wrong { border-color: #f07855; color: #f07855; animation: thinking-shake .35s ease; }
.thinking-lesson__actions { position: absolute; z-index: 9; right: 0; bottom: 0; left: 0; display: grid; grid-template-columns: 1fr 1.25fr; gap: 10px; padding: 10px 18px max(13px, env(safe-area-inset-bottom)); border-top: 1px solid rgba(32,36,60,.07); background: rgba(248,240,223,.94); backdrop-filter: blur(16px); }
.thinking-lesson__actions button { min-height: 48px; border: 0; border-radius: 16px; font-weight: 800; cursor: pointer; }.thinking-hint-button { color: var(--lesson-indigo); background: #e7e9fb; }.thinking-hint-button span { color: #d99227; }.thinking-check-button { color: white; background: var(--lesson-indigo); box-shadow: inset 0 -3px 0 rgba(31,39,102,.28); }.thinking-check-button:disabled { color: #9d998f; background: #ded7ca; box-shadow: none; cursor: not-allowed; }
.thinking-scrim { position: absolute; z-index: 20; inset: 0; background: rgba(32,36,60,.24); backdrop-filter: blur(2px); }
.thinking-sheet { position: absolute; z-index: 30; right: 12px; bottom: 12px; left: 12px; padding: 16px 22px 24px; border-radius: 29px 29px 25px 25px; background: #fffdfa; box-shadow: 0 -18px 60px rgba(32,36,60,.24); }
.thinking-sheet__handle { width: 42px; height: 4px; margin: 0 auto 18px; border-radius: 99px; background: #ddd5c9; }
.thinking-hint-level { display: flex; align-items: center; gap: 5px; color: #f07855; font-size: 9px; font-weight: 800; }.thinking-hint-level i { width: 18px; height: 3px; border-radius: 8px; background: #e9e2d7; }.thinking-hint-level i.active { background: #f07855; }
.thinking-hint-sheet h2 { margin: 9px 0 7px; font-size: 23px; }.thinking-hint-sheet p { color: #77798a; font-size: 13px; line-height: 1.75; }.thinking-sheet > button { width: 100%; min-height: 48px; border: 0; border-radius: 16px; color: white; background: var(--lesson-indigo); font-weight: 800; cursor: pointer; }
.thinking-success-sheet { max-width: 520px; margin: 0 auto; padding-top: 26px; text-align: center; }
.thinking-success-mark { display: grid; width: 60px; height: 60px; place-items: center; margin: 0 auto 10px; border-radius: 50% 50% 50% 17px; color: white; background: #7fb99b; box-shadow: 0 7px 0 rgba(127,185,155,.18); font-size: 30px; }
.thinking-success-sheet .thinking-eyebrow { color: #67a887; }.thinking-success-sheet h2 { margin: 5px 0; font-size: 28px; }.thinking-success-sheet > p { max-width: 360px; margin: 0 auto 16px; color: #77798a; font-size: 12px; line-height: 1.7; }
.thinking-method-card { margin-bottom: 16px; padding: 14px 17px; border: 1px dashed rgba(56,70,168,.28); border-radius: 17px; background: #e7e9fb; text-align: left; transform: rotate(-.6deg); }.thinking-method-card span, .thinking-method-card strong, .thinking-method-card small { display: block; }.thinking-method-card span { color: var(--lesson-indigo); font-size: 8px; font-weight: 800; letter-spacing: .1em; }.thinking-method-card strong { margin: 4px 0; font: 700 19px var(--font-family-display); }.thinking-method-card small { color: #77798a; font-size: 10px; }
.thinking-confetti i { position: absolute; top: 28px; left: 50%; width: 7px; height: 12px; border-radius: 2px; background: #f07855; animation: thinking-confetti .8s ease-out both; }.thinking-confetti i:nth-child(2n) { background: #ffca66; --dx: 72px; --r: 90deg; }.thinking-confetti i:nth-child(3n) { background: #3846a8; --dx: -75px; --r: -90deg; }.thinking-confetti i:nth-child(4n) { background: #7fb99b; --dx: 108px; --r: 130deg; }
.thinking-toast { position: absolute; z-index: 50; top: 82px; left: 50%; padding: 10px 15px; border-radius: 999px; color: white; background: rgba(32,36,60,.93); box-shadow: 0 8px 30px rgba(32,36,60,.2); font-size: 11px; white-space: nowrap; transform: translateX(-50%); }
.thinking-sheet-enter-active, .thinking-sheet-leave-active { transition: transform .42s cubic-bezier(.22,1,.36,1), opacity .25s ease; }.thinking-sheet-enter-from, .thinking-sheet-leave-to { opacity: 0; transform: translateY(110%); }
.thinking-fade-enter-active, .thinking-fade-leave-active, .thinking-toast-enter-active, .thinking-toast-leave-active { transition: opacity .2s ease; }.thinking-fade-enter-from, .thinking-fade-leave-to, .thinking-toast-enter-from, .thinking-toast-leave-to { opacity: 0; }
@keyframes thinking-pop { from { opacity: 0; transform: scale(.4); } 70% { transform: scale(1.15); } }
@keyframes thinking-carrot-hint { 50% { transform: translateY(-8px); box-shadow: 0 0 0 7px rgba(255,202,102,.2); } }
@keyframes thinking-shake { 25% { transform: translateX(-5px); } 75% { transform: translateX(5px); } }
@keyframes thinking-confetti { from { opacity: 0; transform: translate(0,0) rotate(0); } to { opacity: 1; transform: translate(var(--dx, -45px), 82px) rotate(var(--r, -55deg)); } }
@keyframes thinking-hop { from { opacity: .5; transform: translateY(8px) scale(.8); } 70% { transform: translateY(-5px) scale(1.08); } }

@media (max-width: 768px) {
  .thinking-lesson { width: calc(100% + 24px); height: 100dvh; min-height: 100dvh; margin: -12px; border-radius: 0; box-shadow: none; }
  .thinking-rabbit-slot { width: 68px; height: 68px; }
  .thinking-rabbits, .thinking-carrots { gap: 9px; }
  .thinking-compose-board { padding-right: 12px; padding-left: 12px; }
  .thinking-split-workbench { grid-template-columns: minmax(86px, 1fr) 72px minmax(86px, 1fr); gap: 6px; }
  .thinking-number-box { min-height: 150px; padding-right: 6px; padding-left: 6px; }
  .thinking-transfer-controls button { width: 43px; }
  .thinking-counter-field i { width: 21px; height: 21px; border-width: 4px; }
  .thinking-line-board { padding-right: 10px; padding-left: 10px; }
  .thinking-line-summary { margin-bottom: 52px; }
  .thinking-number-track { grid-template-columns: repeat(11, minmax(20px, 1fr)); }
  .thinking-line-controls { grid-template-columns: 1fr 64px 1fr; gap: 7px; }
  .thinking-line-controls > div { width: 61px; height: 61px; }
  .thinking-line-controls > button { min-height: 45px; padding: 0 5px; }
  .thinking-whole-board { padding-right: 13px; padding-left: 13px; }
  .thinking-whole-parts { gap: 18px; }
  .thinking-whole-branches { width: 55%; }
  .thinking-balance-board { padding-right: 11px; padding-left: 11px; }
  .thinking-scale-pan { width: 132px; }
  .thinking-scale-pan--left { left: -6%; }
  .thinking-scale-pan--right { right: -6%; }
  .thinking-sort-board { padding-right: 11px; padding-left: 11px; }
  .thinking-sort-tray > div { gap: 7px; }
  .thinking-sort-tray button { width: 43px; height: 43px; }
  .thinking-sort-bins.has-three > button { min-height: 140px; padding-right: 4px; padding-left: 4px; }
}

@media (prefers-reduced-motion: reduce) {
  .thinking-lesson *, .thinking-lesson *::before, .thinking-lesson *::after { animation-duration: .01ms !important; transition-duration: .01ms !important; }
}
</style>
