<template>
  <div class="kc-shell" data-subject="math">
    <ThinkingBrandBar back @back="router.push('/student/math/thinking')" />

    <header class="kc-hero">
      <div>
        <span class="kc-kicker">知识卡实验课 · 一年级</span>
        <h1>数一数与比多少</h1>
        <p>不急着背“大于、小于”，先把“一个对一个”真正看懂。</p>
        <button class="kc-topic-switch" type="button" @click="router.push('/student/math/thinking/knowledge-card/queue')">切换到：排队问题 →</button>
      </div>
      <div class="kc-hero__stamp" aria-label="预计八分钟">
        <strong>8</strong>
        <span>分钟</span>
      </div>
    </header>

    <nav class="kc-rail" aria-label="八张交互知识卡">
      <button
        v-for="(card, index) in cards"
        :key="card.title"
        type="button"
        :class="{ 'is-active': activeCard === index, 'is-done': completedCards.includes(index) }"
        :aria-current="activeCard === index ? 'step' : undefined"
        @click="goToCard(index)"
      >
        <span>{{ completedCards.includes(index) ? '✓' : index + 1 }}</span>
        <small>{{ card.short }}</small>
      </button>
    </nav>

    <main class="kc-layout">
      <section class="kc-stage">
        <div class="kc-stage__meta">
          <span>第 {{ activeCard + 1 }} 张</span>
          <strong>{{ cards[activeCard].title }}</strong>
          <small>{{ cards[activeCard].purpose }}</small>
        </div>

        <Transition name="kc-card" mode="out-in">
          <article :key="activeCard" class="kc-card">
            <template v-if="activeCard === 0">
              <div class="kc-question">
                <span>先看，不急着数</span>
                <h2>哪一边更多？你是怎么看出来的？</h2>
              </div>
              <div class="kc-scene kc-scene--observe">
                <button type="button" :class="{ 'is-picked': observeChoice === 'rabbit' }" @click="chooseObserve('rabbit')">
                  <span class="kc-objects">🐰 🐰 🐰</span>
                  <strong>小兔</strong>
                </button>
                <i>和</i>
                <button type="button" :class="{ 'is-picked': observeChoice === 'carrot' }" @click="chooseObserve('carrot')">
                  <span class="kc-objects">🥕 🥕 🥕 🥕</span>
                  <strong>胡萝卜</strong>
                </button>
              </div>
              <div v-if="observeChoice" class="kc-feedback" :class="{ 'is-success': observeChoice === 'carrot' }" role="status">
                <strong>{{ observeChoice === 'carrot' ? '你的直觉是对的' : '先保留这个猜想' }}</strong>
                <p>{{ observeChoice === 'carrot' ? '下一张卡不用重新数，我们用配对来证明。' : '只看队伍长短可能会被骗，下一张卡用配对验证。' }}</p>
              </div>
            </template>

            <template v-else-if="activeCard === 1">
              <div class="kc-question">
                <span>动手建立关系</span>
                <h2>给每只小兔分一根胡萝卜</h2>
                <p>点击胡萝卜，一根一根配过去。</p>
              </div>
              <div class="kc-pair-board">
                <div v-for="index in 3" :key="index" class="kc-pair-row" :class="{ 'is-paired': pairedCount >= index }">
                  <span>🐰</span><i></i><b>{{ pairedCount >= index ? '🥕' : '?' }}</b>
                </div>
                <div class="kc-carrot-tray">
                  <button
                    v-for="index in 4"
                    :key="index"
                    type="button"
                    :disabled="index <= pairedCount || pairedCount >= 3"
                    :class="{ 'is-used': index <= pairedCount }"
                    :aria-label="`配第 ${index} 根胡萝卜`"
                    @click="pairNext(index)"
                  >🥕</button>
                </div>
              </div>
              <div v-if="pairedCount === 3" class="kc-leftover">
                <span>还剩</span><strong>🥕</strong><b>1 根</b>
                <p>配完以后，谁有剩余，谁就多。</p>
              </div>
            </template>

            <template v-else-if="activeCard === 2">
              <div class="kc-question">
                <span>把动作变成方法</span>
                <h2>“一一对应”一共三步</h2>
                <p>按顺序点亮方法，不靠口诀也能记住。</p>
              </div>
              <div class="kc-method-path">
                <button
                  v-for="(step, index) in methodSteps"
                  :key="step.title"
                  type="button"
                  :class="{ 'is-lit': methodStep >= index }"
                  @click="revealMethod(index)"
                >
                  <span>{{ index + 1 }}</span>
                  <div><strong>{{ step.title }}</strong><small>{{ step.note }}</small></div>
                </button>
              </div>
              <div class="kc-rule-note" :class="{ 'is-visible': methodStep === 2 }">
                <span>今日方法</span>
                <strong>先配对，再看谁剩下</strong>
              </div>
            </template>

            <template v-else-if="activeCard === 3">
              <div class="kc-question">
                <span>同一个关系，三种语言</span>
                <h2>从实物走向数学符号</h2>
              </div>
              <div class="kc-tabs" role="tablist">
                <button v-for="mode in representationModes" :key="mode.id" type="button" :class="{ 'is-active': representation === mode.id }" @click="representation = mode.id">
                  {{ mode.label }}
                </button>
              </div>
              <div class="kc-representation">
                <div v-if="representation === 'object'" class="kc-object-model"><span>🐰 🐰 🐰</span><span>🥕 🥕 🥕 <b>🥕</b></span></div>
                <div v-else-if="representation === 'mark'" class="kc-mark-model"><span>●—●—●</span><span>▲—▲—▲　<b>▲</b></span></div>
                <div v-else class="kc-number-model"><strong>4</strong><i>&gt;</i><strong>3</strong></div>
              </div>
              <p class="kc-caption">{{ representationText }}</p>
            </template>

            <template v-else-if="activeCard === 4">
              <div class="kc-question">
                <span>母题逐步讲解</span>
                <h2>5 只小鸟和 3 个鸟窝，鸟窝少几个？</h2>
              </div>
              <div class="kc-example-board">
                <div class="kc-birds"><span v-for="index in 5" :key="`bird-${index}`">🐦</span></div>
                <div class="kc-nests"><span v-for="index in 3" :key="`nest-${index}`">🪹</span></div>
                <svg viewBox="0 0 500 120" preserveAspectRatio="none" aria-hidden="true">
                  <line v-for="index in Math.min(exampleStep, 3)" :key="index" :x1="45 + (index - 1) * 95" y1="22" :x2="45 + (index - 1) * 95" y2="96" />
                </svg>
              </div>
              <div class="kc-example-steps">
                <button v-for="(step, index) in exampleSteps" :key="step" type="button" :class="{ 'is-shown': exampleStep > index }" @click="exampleStep = Math.max(exampleStep, index + 1); markCard(4)">
                  <span>{{ index + 1 }}</span><p>{{ exampleStep > index ? step : '点我看这一步' }}</p>
                </button>
              </div>
            </template>

            <template v-else-if="activeCard === 5">
              <div class="kc-question">
                <span>变式实验室</span>
                <h2>改变数量，方法还管用吗？</h2>
                <p>拖动数字，观察“多、少、一样多”什么时候改变。</p>
              </div>
              <div class="kc-lab">
                <label>
                  <span>小熊 <b>{{ labLeft }}</b> 只</span>
                  <input v-model.number="labLeft" type="range" min="1" max="6" @input="markCard(5)">
                  <i><em v-for="index in labLeft" :key="`bear-${index}`">🐻</em></i>
                </label>
                <label>
                  <span>蜂蜜 <b>{{ labRight }}</b> 罐</span>
                  <input v-model.number="labRight" type="range" min="1" max="6" @input="markCard(5)">
                  <i><em v-for="index in labRight" :key="`honey-${index}`">🍯</em></i>
                </label>
                <div class="kc-lab-result">
                  <strong>{{ labRelation.symbol }}</strong>
                  <p>{{ labRelation.sentence }}</p>
                  <small>相差 {{ Math.abs(labLeft - labRight) }}</small>
                </div>
              </div>
            </template>

            <template v-else-if="activeCard === 6">
              <div class="kc-question">
                <span>易错诊所</span>
                <h2>小禾说：“右边排得长，所以一定更多。”</h2>
                <p>你能找出这句话的问题吗？</p>
              </div>
              <div class="kc-trick-scene">
                <div><span>● ● ● ●</span><small>排得紧</small></div>
                <div><span>▲　 ▲　 ▲</span><small>排得松</small></div>
              </div>
              <div class="kc-diagnosis-options">
                <button v-for="option in diagnosisOptions" :key="option.id" type="button" :class="{ 'is-selected': diagnosisChoice === option.id, 'is-correct': diagnosisChoice === option.id && option.correct }" @click="diagnose(option.id)">
                  {{ option.label }}
                </button>
              </div>
              <div v-if="diagnosisChoice" class="kc-diagnosis-result">
                <strong>{{ diagnosisCorrect ? '诊断正确：被间距骗了' : '再想想：题目问的是数量' }}</strong>
                <p>{{ diagnosisCorrect ? '队伍长短会被间距影响；数量多少要数一数或一一配对。' : '颜色和形状都不是这次比较的标准。试着让圆点和三角一个对一个。' }}</p>
              </div>
            </template>

            <template v-else>
              <div class="kc-question">
                <span>小老师时间</span>
                <h2>把方法讲给家长听</h2>
                <p>选一句最能说明“怎样比较多少”的话。</p>
              </div>
              <div class="kc-retell-options">
                <button v-for="option in retellOptions" :key="option.id" type="button" :class="{ 'is-selected': retellChoice === option.id }" @click="selectRetell(option.id)">
                  <span>{{ option.glyph }}</span><p>{{ option.text }}</p>
                </button>
              </div>
              <div v-if="retellChoice" class="kc-parent-report">
                <header><span>给家长的学习小结</span><strong>{{ retellCorrect ? '方法已经讲清楚了' : '还差一句关键理由' }}</strong></header>
                <div class="kc-report-grid">
                  <div><small>理解</small><b>{{ retellCorrect ? '能用配对证明' : '需再说清如何证明' }}</b></div>
                  <div><small>迁移</small><b>数量变化仍会判断</b></div>
                  <div><small>易错点</small><b>{{ diagnosisCorrect ? '识别了间距干扰' : '需再练间距干扰' }}</b></div>
                </div>
                <p>家庭游戏：吃水果时故意把少的一组摆得更散，请孩子先猜、再配、最后说明理由。</p>
              </div>
            </template>

            <footer class="kc-actions">
              <button type="button" :disabled="activeCard === 0" @click="previousCard">上一张</button>
              <div><span>{{ completedCards.length }}/8</span><small>学习证据已收集</small></div>
              <button type="button" class="is-primary" @click="nextCard">{{ nextActionLabel }}</button>
            </footer>
          </article>
        </Transition>
      </section>

      <aside class="kc-evidence">
        <span class="kc-kicker">实时学习证据</span>
        <h2>不是只记“做对几题”</h2>
        <p>每一次操作都在回答：孩子究竟理解到了哪一步？</p>
        <div class="kc-evidence__list">
          <article :class="{ 'is-earned': pairedCount === 3 }"><span>01</span><div><strong>会操作</strong><small>完成一一配对</small></div><b>{{ pairedCount === 3 ? '已获得' : '待观察' }}</b></article>
          <article :class="{ 'is-earned': exampleStep === 3 }"><span>02</span><div><strong>懂过程</strong><small>能跟随三步讲解</small></div><b>{{ exampleStep === 3 ? '已获得' : '待观察' }}</b></article>
          <article :class="{ 'is-earned': completedCards.includes(5) }"><span>03</span><div><strong>会迁移</strong><small>在变式中保持方法</small></div><b>{{ completedCards.includes(5) ? '已获得' : '待观察' }}</b></article>
          <article :class="{ 'is-earned': diagnosisCorrect }"><span>04</span><div><strong>能纠错</strong><small>识别间距造成的错觉</small></div><b>{{ diagnosisCorrect ? '已获得' : '待观察' }}</b></article>
          <article :class="{ 'is-earned': retellCorrect }"><span>05</span><div><strong>会表达</strong><small>用自己的话讲方法</small></div><b>{{ retellCorrect ? '已获得' : '待观察' }}</b></article>
        </div>
        <div class="kc-evidence__tip"><strong>设计说明</strong><p>8 张卡不是 8 道题，而是从直觉到表达的一条认知路径。</p></div>
      </aside>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import ThinkingBrandBar from '@/components/math-thinking/ThinkingBrandBar.vue'

const router = useRouter()
const activeCard = ref(0)
const completedCards = ref<number[]>([])
const observeChoice = ref<'rabbit' | 'carrot' | null>(null)
const pairedCount = ref(0)
const methodStep = ref(-1)
const representation = ref<'object' | 'mark' | 'number'>('object')
const exampleStep = ref(0)
const labLeft = ref(4)
const labRight = ref(3)
const diagnosisChoice = ref<string | null>(null)
const retellChoice = ref<string | null>(null)

const cards = [
  { short: '发现', title: '情境发现卡', purpose: '唤起直觉，留下“为什么”的悬念' },
  { short: '动手', title: '动手配对卡', purpose: '把两个数量变成一一对应关系' },
  { short: '方法', title: '方法提炼卡', purpose: '从操作中抽出可重复使用的方法' },
  { short: '建模', title: '图示建模卡', purpose: '在实物、图示和符号之间来回翻译' },
  { short: '例题', title: '母题讲解卡', purpose: '把例题拆成孩子能跟上的思考步骤' },
  { short: '变式', title: '变式实验卡', purpose: '改变条件，验证方法能不能迁移' },
  { short: '纠错', title: '易错诊所卡', purpose: '找到错误背后的思维原因' },
  { short: '复述', title: '复述与迁移卡', purpose: '让孩子说清方法，并生成家长反馈' },
]

const methodSteps = [
  { title: '一个对一个', note: '每个对象只配一个，不重复也不漏掉' },
  { title: '配完再观察', note: '不要被队伍长短或摆放间距骗到' },
  { title: '看谁有剩余', note: '剩下的一边更多；都不剩就一样多' },
]

const representationModes = [
  { id: 'object' as const, label: '实物' },
  { id: 'mark' as const, label: '图示' },
  { id: 'number' as const, label: '符号' },
]

const exampleSteps = [
  '先确认在比较“小鸟”和“鸟窝”的数量。',
  '让一只小鸟对应一个鸟窝，配出 3 对。',
  '还有 2 只小鸟没配到，所以鸟窝少 2 个。',
]

const diagnosisOptions = [
  { id: 'color', label: '颜色不一样', correct: false },
  { id: 'spacing', label: '把队伍长短当成数量多少', correct: true },
  { id: 'shape', label: '形状不一样', correct: false },
]

const retellOptions = [
  { id: 'count', glyph: '1·2·3', text: '我每次都重新数一遍。' },
  { id: 'pair', glyph: '↔', text: '我先一个对一个配，配完看谁有剩余。' },
  { id: 'length', glyph: '—', text: '哪一排看起来长，哪一排就多。' },
]

const representationText = computed(() => {
  if (representation.value === 'object') return '看见的是具体事物：4 根胡萝卜和 3 只小兔。'
  if (representation.value === 'mark') return '换成简单记号以后，配对关系更清楚。'
  return '最后用数学符号记录：4 大于 3，写作 4 > 3。'
})

const labRelation = computed(() => {
  if (labLeft.value === labRight.value) return { symbol: '=', sentence: '小熊和蜂蜜一样多，正好一一配完。' }
  if (labLeft.value > labRight.value) return { symbol: '>', sentence: `小熊多，蜂蜜少 ${labLeft.value - labRight.value} 罐。` }
  return { symbol: '<', sentence: `蜂蜜多，比小熊多 ${labRight.value - labLeft.value} 罐。` }
})

const diagnosisCorrect = computed(() => diagnosisOptions.find((item) => item.id === diagnosisChoice.value)?.correct ?? false)
const retellCorrect = computed(() => retellChoice.value === 'pair')
const nextActionLabel = computed(() => {
  if (activeCard.value < 7) return '下一张'
  return completedCards.value.length >= 8 ? '本课完成' : '补完未体验的卡'
})

function markCard(index = activeCard.value) {
  if (!completedCards.value.includes(index)) completedCards.value = [...completedCards.value, index].sort((a, b) => a - b)
}

function goToCard(index: number) {
  markCard()
  activeCard.value = index
}

function nextCard() {
  markCard()
  if (activeCard.value < 7) {
    activeCard.value += 1
    return
  }
  const firstIncomplete = cards.findIndex((_, index) => !completedCards.value.includes(index))
  if (firstIncomplete >= 0) activeCard.value = firstIncomplete
}

function previousCard() {
  markCard()
  if (activeCard.value > 0) activeCard.value -= 1
}

function chooseObserve(choice: 'rabbit' | 'carrot') {
  observeChoice.value = choice
  markCard(0)
}

function pairNext(index: number) {
  if (index !== pairedCount.value + 1 || pairedCount.value >= 3) return
  pairedCount.value += 1
  if (pairedCount.value === 3) markCard(1)
}

function revealMethod(index: number) {
  if (index > methodStep.value + 1) return
  methodStep.value = Math.max(methodStep.value, index)
  if (methodStep.value === 2) markCard(2)
}

function diagnose(id: string) {
  diagnosisChoice.value = id
  markCard(6)
}

function selectRetell(id: string) {
  retellChoice.value = id
  markCard(7)
}
</script>

<style scoped>
.kc-shell {
  --ink: #24243d;
  --muted: #747687;
  --indigo: #3948aa;
  --orange: #ef7958;
  --yellow: #ffcc68;
  --mint: #74b696;
  width: min(1180px, calc(100% - 28px));
  min-height: 100dvh;
  margin: 0 auto;
  padding-bottom: 60px;
  color: var(--ink);
}

.kc-hero { position: relative; display: flex; min-height: 190px; align-items: center; justify-content: space-between; gap: 24px; overflow: hidden; margin-top: 12px; padding: 34px clamp(24px, 5vw, 64px); border-radius: 34px 34px 34px 10px; color: white; background: var(--indigo); box-shadow: 0 16px 0 rgba(57,72,170,.1); }
.kc-hero::before { position: absolute; inset: 0; opacity: .12; background-image: linear-gradient(white 1px, transparent 1px), linear-gradient(90deg, white 1px, transparent 1px); background-size: 28px 28px; content: ''; }
.kc-hero::after { position: absolute; width: 260px; height: 260px; right: -90px; top: -110px; border: 42px solid rgba(255,204,104,.13); border-radius: 50%; content: ''; }
.kc-hero > * { position: relative; z-index: 1; }
.kc-kicker { color: var(--orange); font-size: 10px; font-weight: 900; letter-spacing: .14em; }
.kc-hero .kc-kicker { color: var(--yellow); }
.kc-hero h1 { margin: 8px 0 6px; color: white; font-size: clamp(30px, 5vw, 50px); letter-spacing: .04em; }
.kc-hero p { margin: 0; color: rgba(255,255,255,.74); font-size: 13px; }
.kc-topic-switch { margin-top: 15px; padding: 0; border: 0; color: #ffca66; background: transparent; font-size: 10px; font-weight: 800; cursor: pointer; }
.kc-hero__stamp { display: grid; width: 104px; height: 104px; flex: 0 0 auto; place-items: center; align-content: center; border: 2px solid rgba(255,255,255,.4); border-radius: 50% 50% 50% 24px; color: var(--indigo); background: var(--yellow); box-shadow: 7px 8px 0 rgba(28,36,94,.25); transform: rotate(5deg); }
.kc-hero__stamp strong { font: 900 42px/1 var(--font-family-display); }
.kc-hero__stamp span { font-size: 10px; font-weight: 900; letter-spacing: .12em; }

.kc-rail { position: relative; z-index: 3; display: grid; grid-template-columns: repeat(8, 1fr); gap: 7px; margin: -13px 20px 26px; padding: 8px; border: 1px solid rgba(36,36,61,.07); border-radius: 20px; background: rgba(255,253,248,.94); box-shadow: 0 12px 30px rgba(42,42,70,.09); backdrop-filter: blur(12px); }
.kc-rail button { display: flex; min-width: 0; min-height: 58px; align-items: center; justify-content: center; gap: 7px; padding: 7px 5px; border: 0; border-radius: 13px; color: var(--muted); background: transparent; cursor: pointer; transition: .2s ease; }
.kc-rail button span { display: grid; width: 25px; height: 25px; flex: 0 0 auto; place-items: center; border: 1px solid #ded8cc; border-radius: 9px 9px 9px 3px; background: #f5efe5; font-size: 10px; font-weight: 900; }
.kc-rail button small { overflow: hidden; font-size: 10px; font-weight: 800; text-overflow: ellipsis; white-space: nowrap; }
.kc-rail button:hover { background: #f5f1e9; transform: translateY(-2px); }
.kc-rail button.is-active { color: white; background: var(--indigo); box-shadow: 0 7px 16px rgba(57,72,170,.2); }
.kc-rail button.is-active span { border-color: rgba(255,255,255,.2); color: var(--indigo); background: var(--yellow); }
.kc-rail button.is-done:not(.is-active) span { border-color: transparent; color: white; background: var(--mint); }

.kc-layout { display: grid; grid-template-columns: minmax(0, 1fr) 290px; align-items: start; gap: 22px; }
.kc-stage { min-width: 0; }
.kc-stage__meta { display: flex; align-items: baseline; gap: 10px; padding: 0 8px 12px; }
.kc-stage__meta > span { color: var(--orange); font-size: 10px; font-weight: 900; letter-spacing: .1em; }
.kc-stage__meta strong { font-family: var(--font-family-display); font-size: 18px; }
.kc-stage__meta small { margin-left: auto; color: var(--muted); font-size: 10px; }
.kc-card { min-height: 610px; padding: clamp(22px, 4vw, 42px); border: 1px solid rgba(36,36,61,.08); border-radius: 32px 32px 32px 10px; background-color: #fffdf8; background-image: radial-gradient(rgba(57,72,170,.11) .7px, transparent .7px); background-size: 11px 11px; box-shadow: 0 16px 45px rgba(42,42,70,.1); }
.kc-question { text-align: center; }
.kc-question > span { color: var(--orange); font-size: 10px; font-weight: 900; letter-spacing: .11em; }
.kc-question h2 { max-width: 650px; margin: 9px auto 4px; font-size: clamp(22px, 3.5vw, 30px); }
.kc-question p { margin: 4px 0 0; color: var(--muted); font-size: 11px; }
.kc-scene { margin-top: 32px; }
.kc-scene--observe { display: grid; grid-template-columns: 1fr 34px 1fr; align-items: center; }
.kc-scene--observe > button { min-height: 175px; padding: 22px 14px; border: 2px solid transparent; border-radius: 26px 26px 26px 8px; color: var(--ink); background: #f5f0e7; cursor: pointer; transition: .2s ease; }
.kc-scene--observe > button:hover, .kc-scene--observe > button.is-picked { border-color: var(--orange); background: #fff5ed; transform: translateY(-4px) rotate(-1deg); box-shadow: 0 10px 24px rgba(239,121,88,.12); }
.kc-scene--observe > i { color: #aaa6a0; font-style: normal; text-align: center; }
.kc-objects { display: block; min-height: 70px; font-size: clamp(25px, 5vw, 39px); line-height: 1.8; }
.kc-scene--observe strong { display: block; font-family: var(--font-family-display); font-size: 16px; }
.kc-feedback { margin: 20px auto 0; padding: 13px 18px; border-left: 4px solid var(--yellow); border-radius: 4px 15px 15px 4px; background: #fff5db; }
.kc-feedback.is-success { border-color: var(--mint); background: #edf8f1; }
.kc-feedback strong, .kc-feedback p { display: block; margin: 0; }.kc-feedback p { color: var(--muted); font-size: 11px; }

.kc-pair-board { display: grid; grid-template-columns: 1fr 150px; gap: 22px; max-width: 630px; margin: 28px auto 0; }
.kc-pair-row { display: grid; grid-template-columns: 66px 1fr 66px; align-items: center; margin-bottom: 8px; }
.kc-pair-row span, .kc-pair-row b { display: grid; width: 62px; height: 62px; place-items: center; border-radius: 20px 20px 20px 6px; background: #f2eee7; font-size: 28px; font-style: normal; }
.kc-pair-row b { color: #aaa6a0; background: #fff5db; }
.kc-pair-row i { height: 2px; margin: 0 5px; background-image: linear-gradient(90deg, #cac4b9 55%, transparent 55%); background-size: 9px 2px; }
.kc-pair-row.is-paired i { background: var(--mint); animation: kc-line .35s ease both; }
.kc-pair-row.is-paired b { color: inherit; background: #eef8f2; animation: kc-pop .35s ease both; }
.kc-carrot-tray { display: grid; grid-template-columns: 1fr 1fr; align-content: center; gap: 10px; padding: 18px; border: 1px dashed rgba(239,121,88,.4); border-radius: 24px; background: #fff7ec; }
.kc-carrot-tray button { width: 50px; height: 50px; border: 0; border-radius: 16px 16px 16px 5px; background: white; box-shadow: 0 4px 0 #f0dfc7; font-size: 25px; cursor: pointer; transition: .2s ease; }
.kc-carrot-tray button:hover { transform: translateY(-3px) rotate(-5deg); }.kc-carrot-tray button.is-used { opacity: .18; transform: scale(.7); }
.kc-leftover { display: flex; max-width: 630px; align-items: center; gap: 10px; margin: 14px auto 0; padding: 12px 16px; border-radius: 16px; background: #eef8f2; animation: kc-pop .35s ease both; }
.kc-leftover strong { font-size: 26px; }.kc-leftover b { color: #3d8665; }.kc-leftover p { margin: 0 0 0 auto; color: var(--muted); font-size: 11px; }

.kc-method-path { position: relative; display: grid; gap: 12px; max-width: 620px; margin: 30px auto 0; }
.kc-method-path::before { position: absolute; width: 2px; left: 25px; top: 38px; bottom: 38px; background: #ded8cc; content: ''; }
.kc-method-path button { position: relative; display: flex; align-items: center; gap: 16px; padding: 14px; border: 1px solid #e9e2d6; border-radius: 19px 19px 19px 6px; color: var(--ink); background: #faf7f0; text-align: left; cursor: pointer; transition: .2s ease; }
.kc-method-path button > span { display: grid; width: 38px; height: 38px; flex: 0 0 auto; place-items: center; border-radius: 50%; color: #8b8790; background: #e8e3db; font-weight: 900; }
.kc-method-path strong, .kc-method-path small { display: block; }.kc-method-path small { margin-top: 2px; color: var(--muted); font-size: 10px; }
.kc-method-path button.is-lit { border-color: rgba(116,182,150,.45); background: #eef8f2; transform: translateX(8px); }.kc-method-path button.is-lit > span { color: white; background: var(--mint); }
.kc-rule-note { display: flex; max-width: 620px; align-items: center; gap: 15px; margin: 18px auto 0; padding: 15px 18px; border-radius: 16px; color: white; background: var(--indigo); opacity: .2; transform: scale(.97); transition: .3s ease; }
.kc-rule-note.is-visible { opacity: 1; transform: none; }.kc-rule-note span { color: var(--yellow); font-size: 9px; font-weight: 900; letter-spacing: .1em; }.kc-rule-note strong { font-family: var(--font-family-display); }

.kc-tabs { display: flex; width: max-content; margin: 28px auto 16px; padding: 5px; border-radius: 14px; background: #eee8de; }
.kc-tabs button { min-width: 86px; padding: 9px 14px; border: 0; border-radius: 10px; color: var(--muted); background: transparent; font-weight: 800; cursor: pointer; }.kc-tabs button.is-active { color: white; background: var(--indigo); box-shadow: 0 5px 12px rgba(57,72,170,.18); }
.kc-representation { display: grid; min-height: 245px; place-items: center; overflow: hidden; border: 1px solid rgba(57,72,170,.12); border-radius: 28px 28px 28px 9px; background: #f6f4ff; }
.kc-object-model, .kc-mark-model { display: grid; gap: 22px; text-align: center; }.kc-object-model span { font-size: clamp(32px, 6vw, 48px); letter-spacing: .1em; }.kc-object-model b, .kc-mark-model b { display: inline-block; padding: 0 8px; color: var(--orange); transform: rotate(8deg); }
.kc-mark-model { font: 800 clamp(28px, 6vw, 46px)/1.4 var(--font-family-display); letter-spacing: .14em; }.kc-mark-model span:first-child { color: var(--indigo); }.kc-mark-model span:last-child { color: var(--mint); }
.kc-number-model { display: flex; align-items: center; gap: 30px; }.kc-number-model strong { display: grid; width: 94px; height: 94px; place-items: center; border-radius: 30px 30px 30px 9px; color: var(--indigo); background: white; box-shadow: 0 9px 0 rgba(57,72,170,.1); font: 900 49px var(--font-family-display); }.kc-number-model i { color: var(--orange); font: 900 45px var(--font-family-display); }
.kc-caption { margin: 14px 0 0; color: var(--muted); font-size: 12px; text-align: center; }

.kc-example-board { position: relative; display: grid; grid-template-rows: 1fr 1fr; gap: 32px; max-width: 580px; min-height: 190px; margin: 24px auto 0; padding: 22px 28px; overflow: hidden; border-radius: 25px; background: #f7f2e8; }
.kc-birds, .kc-nests { display: grid; grid-template-columns: repeat(5, 1fr); align-items: center; text-align: center; }.kc-birds span, .kc-nests span { font-size: 29px; }.kc-nests { grid-template-columns: repeat(5, 1fr); }.kc-nests span:nth-child(1) { grid-column: 1; }.kc-example-board svg { position: absolute; inset: 36px 28px 35px; width: calc(100% - 56px); height: calc(100% - 71px); }.kc-example-board line { stroke: var(--mint); stroke-width: 4; stroke-dasharray: 7 6; animation: kc-line .35s ease both; }
.kc-example-steps { display: grid; gap: 8px; max-width: 580px; margin: 15px auto 0; }.kc-example-steps button { display: flex; align-items: center; gap: 12px; min-height: 48px; padding: 8px 13px; border: 1px solid #e5ded3; border-radius: 14px; color: var(--muted); background: white; text-align: left; cursor: pointer; }.kc-example-steps button span { display: grid; width: 27px; height: 27px; flex: 0 0 auto; place-items: center; border-radius: 8px; background: #eee9e1; font-weight: 900; }.kc-example-steps button p { margin: 0; font-size: 11px; }.kc-example-steps button.is-shown { border-color: rgba(116,182,150,.4); color: var(--ink); background: #eef8f2; }.kc-example-steps button.is-shown span { color: white; background: var(--mint); }

.kc-lab { display: grid; grid-template-columns: 1fr 1fr 160px; gap: 13px; margin-top: 29px; }.kc-lab > label { min-height: 285px; padding: 22px; border-radius: 25px 25px 25px 8px; background: #f7f2e9; }.kc-lab label > span { display: flex; align-items: center; justify-content: space-between; font-weight: 800; }.kc-lab label > span b { display: grid; width: 34px; height: 34px; place-items: center; border-radius: 11px; color: white; background: var(--indigo); font-size: 18px; }.kc-lab input { width: 100%; margin: 24px 0; accent-color: var(--orange); }.kc-lab label > i { display: flex; flex-wrap: wrap; gap: 6px; font-style: normal; }.kc-lab em { font-size: 27px; font-style: normal; }.kc-lab-result { display: grid; min-height: 285px; place-items: center; align-content: center; padding: 18px; border-radius: 25px 25px 25px 8px; color: white; background: var(--indigo); text-align: center; }.kc-lab-result strong { color: var(--yellow); font: 900 58px/1 var(--font-family-display); }.kc-lab-result p { margin: 14px 0 4px; font-size: 12px; }.kc-lab-result small { color: rgba(255,255,255,.65); }

.kc-trick-scene { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin: 28px 0 15px; }.kc-trick-scene div { display: grid; min-height: 130px; place-items: center; align-content: center; border-radius: 22px; background: #f6f1e8; }.kc-trick-scene span { font: 800 clamp(22px, 5vw, 39px) var(--font-family-display); }.kc-trick-scene div:first-child span { color: var(--indigo); }.kc-trick-scene div:last-child span { color: var(--orange); }.kc-trick-scene small { margin-top: 12px; color: var(--muted); }
.kc-diagnosis-options { display: grid; grid-template-columns: repeat(3, 1fr); gap: 9px; }.kc-diagnosis-options button { min-height: 50px; padding: 8px; border: 1px solid #e4ddd2; border-radius: 14px; color: var(--ink); background: white; font-size: 11px; font-weight: 800; cursor: pointer; }.kc-diagnosis-options button.is-selected { border-color: var(--orange); background: #fff2eb; }.kc-diagnosis-options button.is-correct { border-color: var(--mint); background: #edf8f1; }
.kc-diagnosis-result { margin-top: 13px; padding: 14px 17px; border-left: 4px solid var(--mint); border-radius: 4px 15px 15px 4px; background: #edf8f1; }.kc-diagnosis-result p { margin: 3px 0 0; color: var(--muted); font-size: 11px; }

.kc-retell-options { display: grid; gap: 10px; max-width: 650px; margin: 27px auto 0; }.kc-retell-options button { display: flex; align-items: center; gap: 14px; padding: 13px 16px; border: 1px solid #e6dfd4; border-radius: 18px 18px 18px 6px; color: var(--ink); background: white; text-align: left; cursor: pointer; }.kc-retell-options button > span { display: grid; width: 48px; height: 42px; flex: 0 0 auto; place-items: center; border-radius: 13px; color: var(--indigo); background: #eef0ff; font-weight: 900; }.kc-retell-options p { margin: 0; font-size: 12px; }.kc-retell-options button.is-selected { border-color: var(--indigo); background: #f4f5ff; transform: translateX(6px); }
.kc-parent-report { max-width: 650px; margin: 17px auto 0; overflow: hidden; border: 1px solid rgba(57,72,170,.14); border-radius: 20px; background: #fff; box-shadow: 0 9px 25px rgba(42,42,70,.07); }.kc-parent-report header { display: flex; align-items: center; justify-content: space-between; padding: 12px 16px; color: white; background: var(--indigo); }.kc-parent-report header span { color: var(--yellow); font-size: 9px; font-weight: 900; letter-spacing: .1em; }.kc-parent-report header strong { font-size: 12px; }.kc-report-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1px; background: #ebe5db; }.kc-report-grid div { padding: 13px; background: white; }.kc-report-grid small, .kc-report-grid b { display: block; }.kc-report-grid small { color: var(--muted); font-size: 9px; }.kc-report-grid b { margin-top: 3px; font-size: 10px; }.kc-parent-report > p { margin: 0; padding: 12px 16px; color: var(--muted); background: #fff8e8; font-size: 10px; }

.kc-actions { display: flex; align-items: center; justify-content: space-between; gap: 13px; margin-top: 27px; padding-top: 18px; border-top: 1px dashed #dcd5c9; }.kc-actions > button { min-width: 98px; height: 44px; padding: 0 16px; border: 1px solid #ded7cb; border-radius: 14px 14px 14px 5px; color: var(--ink); background: white; font-weight: 800; cursor: pointer; }.kc-actions > button:disabled { opacity: .3; cursor: not-allowed; }.kc-actions > button.is-primary { border-color: var(--indigo); color: white; background: var(--indigo); box-shadow: 0 6px 0 rgba(57,72,170,.16); }.kc-actions > div { text-align: center; }.kc-actions > div span, .kc-actions > div small { display: block; }.kc-actions > div span { color: var(--orange); font-weight: 900; }.kc-actions > div small { color: var(--muted); font-size: 8px; }

.kc-evidence { position: sticky; top: 18px; padding: 24px 20px; border: 1px solid rgba(36,36,61,.08); border-radius: 27px 27px 27px 9px; background: #f2ede4; box-shadow: 0 12px 30px rgba(42,42,70,.07); }.kc-evidence h2 { margin: 7px 0; font-size: 20px; }.kc-evidence > p { margin: 0 0 20px; color: var(--muted); font-size: 10px; }.kc-evidence__list { display: grid; gap: 8px; }.kc-evidence__list article { display: grid; grid-template-columns: 31px 1fr auto; align-items: center; gap: 9px; padding: 10px; border-radius: 13px; background: rgba(255,255,255,.62); opacity: .65; }.kc-evidence__list article > span { color: #aaa49b; font: 800 10px var(--font-family-display); }.kc-evidence__list strong, .kc-evidence__list small { display: block; }.kc-evidence__list strong { font-size: 11px; }.kc-evidence__list small { color: var(--muted); font-size: 8px; }.kc-evidence__list b { color: #aaa49b; font-size: 8px; }.kc-evidence__list article.is-earned { background: #edf8f1; opacity: 1; }.kc-evidence__list article.is-earned > span, .kc-evidence__list article.is-earned b { color: #3c8c68; }
.kc-evidence__tip { margin-top: 16px; padding: 14px; border-radius: 15px; color: white; background: var(--indigo); }.kc-evidence__tip strong { color: var(--yellow); font-size: 9px; letter-spacing: .1em; }.kc-evidence__tip p { margin: 5px 0 0; color: rgba(255,255,255,.78); font-size: 9px; }

.kc-card-enter-active, .kc-card-leave-active { transition: .22s ease; }.kc-card-enter-from { opacity: 0; transform: translateX(18px); }.kc-card-leave-to { opacity: 0; transform: translateX(-12px); }
@keyframes kc-pop { from { opacity: 0; transform: scale(.75); } to { opacity: 1; transform: scale(1); } }
@keyframes kc-line { from { opacity: 0; stroke-dashoffset: 50; } to { opacity: 1; stroke-dashoffset: 0; } }

@media (max-width: 900px) {
  .kc-layout { grid-template-columns: 1fr; }
  .kc-evidence { position: static; }
  .kc-rail { grid-template-columns: repeat(4, 1fr); }
  .kc-stage__meta small { display: none; }
}

@media (max-width: 600px) {
  .kc-shell { width: min(100% - 18px, 1180px); }
  .kc-hero { min-height: 160px; padding: 25px 20px; }.kc-hero__stamp { width: 76px; height: 76px; }.kc-hero__stamp strong { font-size: 31px; }.kc-hero p { max-width: 240px; }
  .kc-rail { grid-template-columns: repeat(4, 1fr); margin-right: 5px; margin-left: 5px; }.kc-rail button { min-height: 48px; }.kc-rail button span { width: 22px; height: 22px; }.kc-rail button small { font-size: 9px; }
  .kc-card { min-height: 590px; padding: 24px 15px; border-radius: 25px 25px 25px 8px; }
  .kc-scene--observe { grid-template-columns: 1fr 22px 1fr; }.kc-scene--observe > button { min-height: 150px; padding: 14px 8px; }.kc-objects { font-size: 25px; }
  .kc-pair-board { grid-template-columns: 1fr 95px; gap: 9px; }.kc-pair-row { grid-template-columns: 50px 1fr 50px; }.kc-pair-row span, .kc-pair-row b { width: 48px; height: 48px; font-size: 23px; }.kc-carrot-tray { grid-template-columns: 1fr; padding: 10px; }.kc-carrot-tray button { width: 42px; height: 42px; font-size: 21px; }.kc-leftover p { display: none; }
  .kc-tabs button { min-width: 72px; }.kc-representation { min-height: 210px; }.kc-number-model { gap: 17px; }.kc-number-model strong { width: 75px; height: 75px; font-size: 40px; }
  .kc-example-board { padding-right: 10px; padding-left: 10px; }.kc-example-board svg { right: 10px; left: 10px; width: calc(100% - 20px); }
  .kc-lab { grid-template-columns: 1fr 1fr; }.kc-lab > label { min-height: 205px; padding: 14px; }.kc-lab-result { grid-column: 1 / -1; min-height: 135px; }.kc-lab em { font-size: 21px; }
  .kc-diagnosis-options { grid-template-columns: 1fr; }.kc-report-grid { grid-template-columns: 1fr; }
  .kc-actions > div { display: none; }.kc-actions > button { flex: 1; min-width: 0; }
}
</style>
