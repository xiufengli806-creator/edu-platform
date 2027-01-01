<template>
  <section class="review-panel" aria-labelledby="review-title">
    <header class="review-head">
      <el-button round @click="$emit('close')">‹ 词表</el-button>
      <h1 id="review-title">{{ view === 'stats' ? '单词学情' : '错词本' }}</h1>
    </header>
    <template v-if="view === 'book'">
      <div class="review-head review-summary">
        <span>{{ archived ? '已掌握记录' : '待复习' }} <strong>{{ shown.length }}</strong> 词</span>
        <el-button text @click="archived = !archived">{{ archived ? '返回待复习' : '已掌握记录 ›' }}</el-button>
      </div>
      <el-empty v-if="!shown.length" :description="archived ? '暂无已掌握记录' : '可在词表中把没写对的词加入生词本'" />
      <article v-for="group in groups" :key="group.date" class="review-card">
        <h2>{{ group.date ? group.date + (archived ? ' 掌握' : ' 收录') : '早期收录 · 日期未记录' }} <small>{{ group.words.length }} 词</small></h2>
        <div v-for="word in group.words" :key="word.id" class="review-word">
          <div class="word-content">
            <b>{{ word.en }}</b>
            <span v-if="word.phonetic" class="phonetic">{{ word.phonetic }}</span>
            <button class="audio-button" :disabled="playing" @click="play(word.en)" aria-label="播放发音">🔊</button>
            <p>
              <span v-for="pos in partsOfSpeech(word)" :key="pos" class="word-pos">{{ pos }}</span>{{ word.prompt }}
            </p>
            <details v-if="word.phrases?.length || word.examples?.length" class="word-details">
              <summary>{{ word.phrases?.length && word.examples?.length ? '短语与例句' : word.phrases?.length ? '常用短语' : '例句' }}</summary>
              <p v-for="(phrase, i) in word.phrases" :key="'phrase-' + i">{{ phrase.en }} <span>{{ phrase.zh }}</span></p>
              <p v-for="(example, i) in word.examples" :key="'example-' + i">{{ example.en }} <span>{{ example.zh }}</span></p>
            </details>
          </div>
          <span class="status" :class="{ correct: archived || streak(word.id) }">
            {{ archived ? '全会 · 2/2' : streak(word.id) ? '暂时会 · 1/2' : '不会 · 0/2' }}
          </span>
          <div v-if="!archived" class="review-actions">
            <el-button plain type="success" :disabled="busy" @click="$emit('grade', word.id, 'correct')">写对</el-button>
            <el-button :disabled="busy" @click="$emit('grade', word.id, 'incorrect')">写错</el-button>
          </div>
        </div>
      </article>
      <p class="review-note">不同日期连续写对两次后移出待复习。写错会重新计数。</p>
    </template>
    <template v-else>
      <div class="stat-pair">
        <article class="review-card metric">待复习<strong>{{ pending.length }}</strong></article>
        <article class="review-card metric">累计掌握<strong>{{ masteredCount }}</strong></article>
      </div>
      <article class="review-card chart-card">
        <h2>近7天错词变化</h2>
        <p class="legend"><span>新增</span><span>移出</span></p>
        <div class="chart">
          <div v-for="day in week" :key="day.date" class="chart-day">
            <div class="bars" :aria-label="day.date + ' 新增 ' + day.added + ' 移出 ' + day.mastered">
              <div v-for="(count, i) in [day.added, day.mastered]" :key="i" class="bar"
                :style="{ height: (count / chartMax * 78 + 2) + 'px' }"><span>{{ count }}</span></div>
            </div>
            <small>{{ day.date.slice(5) }}</small>
          </div>
        </div>
      </article>
      <article class="review-card metric">
        近7天听写正确率<strong>{{ attempts.length ? Math.round(correct / attempts.length * 100) + '%' : '—' }}</strong>
        <p>{{ attempts.length ? correct + ' 次写对 / ' + attempts.length + ' 次听写' : '近7天暂无听写记录' }}</p>
      </article>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { fetchTTS } from '@/api/speech'
import type { MistakeState, MistakeWord } from '@/api/vocabSeries'

const props = defineProps<{ view: 'book' | 'stats'; state: MistakeState; busy: boolean }>()
defineEmits<{ close: []; grade: [id: string, action: 'correct' | 'incorrect'] }>()
const archived = ref(false)
const pending = computed(() => Object.values(props.state.pending ?? {}))
const records = computed(() => props.state.mistakes ?? {})
const events = computed(() => props.state.mistake_events ?? [])
const mastered = computed(() => Object.values(records.value).filter(record => record.mastered_on))
const masteredCount = computed(() => new Set(events.value.filter(e => e.kind === 'mastered').map(e => e.word_id)).size)
const shown = computed(() => archived.value ? mastered.value.map(record => record.word) : pending.value)
const groups = computed(() => {
  const byDate = new Map<string, MistakeWord[]>()
  for (const word of shown.value) {
    const record = records.value[word.id]
    const date = (archived.value ? record?.mastered_on : record?.added_on) ?? ''
    const words = byDate.get(date) ?? []
    words.push(word)
    byDate.set(date, words)
  }
  return Array.from(byDate, ([date, words]) => ({ date, words })).sort((a, b) => b.date.localeCompare(a.date))
})
function partsOfSpeech(word: MistakeWord) {
  return [...new Set((word.senses ?? []).map(sense => sense.pos).filter(Boolean))]
}
const streak = (id: string) => records.value[id]?.correct_days.length ?? 0
const dateFormat = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai', dateStyle: 'short' })
const week = computed(() => Array.from({ length: 7 }, (_, i) => {
  const date = dateFormat.format(new Date(Date.now() - (6-i) * 86_400_000))
  const daily = events.value.filter(event => event.day === date)
  return { date, added: daily.filter(e => e.kind === 'add').length, mastered: daily.filter(e => e.kind === 'mastered').length }
}))
const chartMax = computed(() => Math.max(1, ...week.value.flatMap(day => [day.added, day.mastered])))
const attempts = computed(() => events.value.filter(e => e.day >= week.value[0].date && ['correct', 'incorrect'].includes(e.kind)))
const correct = computed(() => attempts.value.filter(e => e.kind === 'correct').length)
const playing = ref(false)
let audio: HTMLAudioElement | undefined
let disposed = false
async function play(word: string) {
  playing.value = true
  audio?.pause()
  try {
    const url = await fetchTTS(word, 'en_word')
    if (disposed) return
    audio = new Audio(url)
    await audio.play()
  } catch {
    if (!disposed) ElMessage.error('发音播放失败，请重试')
  } finally {
    playing.value = false
  }
}
onUnmounted(() => { disposed = true; audio?.pause() })
</script>

<style scoped>
.review-panel { color:#18242e; padding:4px 0 18px; }
.review-head { display:flex; align-items:center; gap:14px; margin-bottom:14px; }
.review-head h1 { font-size:25px; margin:0; }
.review-summary { justify-content:space-between; color:#52616d; }
.review-summary strong { color:#247741; font-size:24px; margin:0 3px; }
.review-card { background:#fff; border:1px solid #e3e9e6; border-radius:16px; padding:12px; margin-bottom:12px; }
.review-card h2 { margin:0; font-size:15px; }
.review-card h2 small { float:right; font-weight:500; }
.review-card > h2 { background:#e7f4e9; border-radius:9px; color:#225638; padding:9px 12px; }
.review-word { display:flex; gap:10px; align-items:center; flex-wrap:wrap; padding:12px 4px; }
.review-word + .review-word { border-top:1px solid #edf0ee; }
.word-content { flex:1 1 135px; }
.word-content b { font-size:22px; margin-right:7px; }
.word-content p, .metric p { margin:3px 0 0; color:#52616d; }
.phonetic { color:#60716c; font-size:13px; margin-right:4px; }
.audio-button { background:#f0f8f2; border:0; border-radius:100%; width:30px; height:30px; cursor:pointer; }
.status { font-size:12px; color:#963e34; background:#fff0ed; padding:4px 8px; border-radius:20px; }
.status.correct { color:#34653e; background:#e8f5e8; }
.review-actions { display:flex; gap:6px; }
.review-actions .el-button { margin:0; }
.review-note { color:#62716a; font-size:13px; padding:0 4px; }
.stat-pair { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
.metric { padding:16px; }
.metric strong { display:block; font-size:32px; color:#247741; margin-top:4px; }
.legend { display:flex; justify-content:flex-end; gap:12px; font-size:12px; }
.legend span::before { content:''; display:inline-block; width:9px; height:9px; margin-right:4px; background:#3b8d57; }
.legend span + span::before { background:#a9b8b2; }
.chart { display:grid; grid-template-columns:repeat(7, 1fr); gap:4px; }
.chart-day { text-align:center; }
.bars { display:flex; align-items:flex-end; justify-content:center; gap:3px; height:100px; border-bottom:1px solid #dde5e0; margin-bottom:4px; }
.bar { position:relative; width:25%; background:#3b8d57; border-radius:3px 3px 0 0; }
.bar + .bar { background:#a9b8b2; }
.bar span { position:absolute; bottom:100%; left:50%; transform:translateX(-50%); font-size:11px; }
.word-pos { display:inline-block; margin-right:6px; color:#315744; background:#edf5ef; border-radius:4px; padding:0 4px; font-size:12px; }
.word-details { margin-top:5px; font-size:13px; }
.word-details summary { color:#247741; cursor:pointer; width:fit-content; }
.word-details p { color:#24372c; }
.word-details p span { display:block; color:#52616d; }
</style>
