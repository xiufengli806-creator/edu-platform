<template>
  <div class="sample-preview">
    <div class="sp-header">
      <h2 class="sp-title">🧪 样板题校验预览</h2>
      <p class="sp-desc">
        共 {{ questions.length }} 道样例，覆盖 {{ subTypeCount }} 个题型模板。逐题作答即时判分，或点「显示全部答案」快速审阅。
      </p>
      <div class="sp-toolbar">
        <div class="sp-stat">
          已答 <b>{{ answeredCount }}</b>/{{ questions.length }}
          <span class="sp-sep">·</span> 答对 <b class="ok">{{ correctCount }}</b>
        </div>
        <el-button size="small" :type="revealAll ? 'warning' : 'default'" @click="revealAll = !revealAll">
          {{ revealAll ? '隐藏答案' : '显示全部答案' }}
        </el-button>
      </div>
    </div>

    <div v-if="loading" class="sp-loading">加载中…</div>

    <!-- 按领域分组 -->
    <section v-for="sec in sections" :key="sec.domain" class="sp-section">
      <h3 class="sp-section-title">{{ sec.label }}</h3>

      <div
        v-for="unit in sec.units" :key="unit.key"
        class="sp-unit" :class="{ 'sp-group': unit.kind === 'group' }"
      >
        <!-- 听力组徽标 -->
        <div v-if="unit.kind === 'group'" class="sp-group-badge">
          🎧 听力题组 · 共 {{ unit.questions.length }} 问（同一段音频，只播一次）
        </div>

        <!-- 听力播放器（组共享 / F1~F4 独立） -->
        <ListeningPlayer
          v-if="unit.audioText"
          :audio-text="unit.audioText"
          :dialogue="unit.dialogue"
          :max-plays="unit.maxPlays"
        />

        <!-- 题目（组内多题依次 / 单题） -->
        <div
          v-for="q in unit.questions" :key="q.id"
          :class="{ 'sp-q-in-group': unit.kind === 'group' }"
        >
          <QuestionBody
            :q="q" :num="numOf(q)" :reveal="revealAll" :state="state[q.id]"
            @answer-choice="answerChoice"
            @answer-judgment="answerJudgment"
            @confirm-fill="confirmFill"
          />
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getGrammarSamples } from '@/api/grammar'
import type { SampleQuestion } from '@/api/grammar'
import ListeningPlayer from '@/components/grammar/ListeningPlayer.vue'
import QuestionBody from '@/components/grammar/SampleQuestionBody.vue'

const loading = ref(true)
const questions = ref<SampleQuestion[]>([])
const revealAll = ref(false)

interface QState { answered: boolean; student: string; correct: boolean }
const state = reactive<Record<string, QState>>({})
function st(id: string): QState {
  if (!state[id]) state[id] = { answered: false, student: '', correct: false }
  return state[id]
}

const numMap = new Map<string, number>()
function numOf(q: SampleQuestion): number {
  return numMap.get(q.id) || 0
}

const subTypeCount = computed(() => new Set(questions.value.map(q => q.content.sub_type)).size)
const answeredCount = computed(() => questions.value.filter(q => state[q.id]?.answered).length)
const correctCount = computed(() => questions.value.filter(q => state[q.id]?.answered && state[q.id]?.correct).length)

const DOMAIN_ORDER = ['grammar', 'vocabulary', 'phrase', 'dialogue', 'reading', 'listening']
const DOMAIN_LABELS: Record<string, string> = {
  grammar: '领域 A · 语法',
  vocabulary: '领域 B · 词法',
  phrase: '领域 C · 短语组合',
  dialogue: '领域 D · 日常对话',
  reading: '领域 E · 综合阅读',
  listening: '领域 F · 听力',
}

interface Unit {
  kind: 'group' | 'single'
  key: string
  domain: string
  audioText: string
  dialogue: boolean
  maxPlays: number
  questions: SampleQuestion[]
}

const sections = computed(() => {
  const qs = questions.value
  const units: Unit[] = []
  let i = 0
  while (i < qs.length) {
    const q = qs[i]
    const gid = q.content.group_id
    const domain = q.content.domain || 'grammar'
    if (gid) {
      const members: SampleQuestion[] = []
      let j = i
      while (j < qs.length && qs[j].content.group_id === gid) { members.push(qs[j]); j++ }
      units.push({
        kind: 'group', key: gid, domain,
        audioText: q.content.audio_text || '',
        dialogue: q.content.sub_type === 'listen_dialogue',
        maxPlays: q.content.audio_plays || 2,
        questions: members,
      })
      i = j
    } else {
      units.push({
        kind: 'single', key: q.id, domain,
        audioText: q.content.audio_text || '',
        dialogue: q.content.sub_type === 'listen_dialogue',
        maxPlays: q.content.audio_plays || 2,
        questions: [q],
      })
      i++
    }
  }
  return DOMAIN_ORDER
    .map(d => ({ domain: d, label: DOMAIN_LABELS[d], units: units.filter(u => u.domain === d) }))
    .filter(s => s.units.length > 0)
})

function grade(q: SampleQuestion, studentAnswer: string): boolean {
  const correct = (q.content.answer || '').trim()
  const sa = (studentAnswer || '').trim()
  if (!sa) return false
  if (q.question_type === 'fill_blank') {
    const alts = correct.split(';').map(s => s.trim().toLowerCase()).filter(Boolean)
    return alts.includes(sa.toLowerCase())
  }
  return sa.toUpperCase() === correct.toUpperCase()
}

function answerChoice(q: SampleQuestion, key: string) {
  const s = st(q.id)
  if (s.answered || revealAll.value) return
  s.student = key
  s.correct = grade(q, key)
  s.answered = true
}

function answerJudgment(q: SampleQuestion, val: string) {
  const s = st(q.id)
  if (s.answered || revealAll.value) return
  s.student = val
  s.correct = grade(q, val)
  s.answered = true
}

function confirmFill(q: SampleQuestion) {
  const s = st(q.id)
  if (s.answered || revealAll.value) return
  if (!s.student.trim()) { ElMessage.warning('请先填写答案'); return }
  s.correct = grade(q, s.student)
  s.answered = true
}

onMounted(async () => {
  try {
    const res = await getGrammarSamples()
    questions.value = res.questions
    res.questions.forEach((q, idx) => { numMap.set(q.id, idx + 1); st(q.id) })
  } catch (e) {
    ElMessage.error('样板题加载失败')
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.sample-preview {
  max-width: 720px;
  margin: 0 auto;
  padding: 4px 0 40px;
}


.sp-header {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  padding: 16px 18px;
  margin-bottom: 16px;
}

.sp-title { margin: 0 0 6px; font-size: 18px; color: var(--text-primary); }
.sp-desc { margin: 0 0 12px; font-size: 13px; color: var(--text-secondary); line-height: 1.6; }

.sp-toolbar {
  display: flex; align-items: center; justify-content: space-between; gap: 12px;
  padding-top: 10px; border-top: 1px solid var(--border-light);
}

.sp-stat { font-size: 13px; color: var(--text-secondary); }
.sp-stat b { color: var(--text-primary); font-size: 15px; }
.sp-stat b.ok { color: var(--color-success); }
.sp-sep { margin: 0 8px; color: var(--text-quaternary, #ccc); }

.sp-loading { text-align: center; padding: 40px; color: var(--text-tertiary); }

.sp-section { margin-bottom: 22px; }

.sp-section-title {
  font-size: 15px; font-weight: 700; color: var(--color-primary);
  margin: 0 0 10px; padding-left: 10px; border-left: 3px solid var(--color-primary);
}

.sp-unit { margin-bottom: 12px; }

.sp-group {
  background: color-mix(in srgb, var(--color-primary) 4%, var(--bg-primary));
  border: 1px solid color-mix(in srgb, var(--color-primary) 18%, var(--border-light));
  border-radius: var(--radius-lg);
  padding: 14px;
  display: flex; flex-direction: column; gap: 12px;
}

.sp-group-badge {
  font-size: 12px; font-weight: 600; color: var(--color-primary);
  background: color-mix(in srgb, var(--color-primary) 12%, transparent);
  padding: 4px 10px; border-radius: 12px; align-self: flex-start;
}

.sp-q-in-group { border-top: 1px dashed var(--border-light); padding-top: 12px; }
.sp-q-in-group:first-of-type { border-top: none; padding-top: 0; }
</style>
