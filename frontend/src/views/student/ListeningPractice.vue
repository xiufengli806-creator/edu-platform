<template>
  <div class="listening-practice" v-loading="loading">
    <LearnHubHeader title="听力练习" description="先听录音，再作答">
      <template #icon><el-icon><Headset /></el-icon></template>
    </LearnHubHeader>

    <template v-if="flat.length">
      <!-- 进度 -->
      <div class="progress-line">
        <span class="pl-text">第 {{ idx + 1 }} / {{ flat.length }} 题</span>
        <div class="dots">
          <span
            v-for="(_, i) in flat"
            :key="i"
            class="dot"
            :class="{ done: i < idx, cur: i === idx, right: i < idx && results[i], bad: i < idx && results[i] === 0 }"
          ></span>
        </div>
      </div>

      <section class="lp-card">
        <!-- 当前题所属音频（无限重播） -->
        <ListeningPlayer
          :key="current._gid"
          :audio-text="current._audio"
          :max-plays="0"
          :dialogue="current._dialogue"
        />
        <div v-if="current._groupSize > 1" class="lp-group-badge">
          🎧 同一段音频共 {{ current._groupSize }} 问 · 第 {{ current._qInGroup + 1 }} 问
        </div>

        <div class="lp-q-text">{{ current.text }}</div>

        <!-- 选择题 -->
        <div v-if="current.question_type === 'choice'" class="lp-options">
          <button
            v-for="(val, key) in current.options"
            :key="key"
            class="lp-option"
            :class="optionClass(String(key))"
            :disabled="locked"
            @click="answer(String(key), $event)"
          >
            <span class="lp-opt-key">{{ key }}</span>
            <span class="lp-opt-val">{{ val }}</span>
            <span v-if="locked && String(key) === feedback?.correct" class="lp-opt-mark ok">✓</span>
            <span v-else-if="locked && String(key) === picked && !feedback?.is_correct" class="lp-opt-mark no">✗</span>
          </button>
        </div>

        <!-- 判断题 -->
        <div v-else-if="current.question_type === 'judgment'" class="lp-judge">
          <button
            class="lp-judge-btn"
            :class="judgeClass('正确')"
            :disabled="locked"
            @click="answer('正确', $event)"
          >✓ 正确 / 一致</button>
          <button
            class="lp-judge-btn wrong"
            :class="judgeClass('错误')"
            :disabled="locked"
            @click="answer('错误', $event)"
          >✗ 错误 / 不一致</button>
        </div>

        <!-- 填空题 -->
        <div v-else class="lp-fill">
          <input
            class="lp-fill-input"
            type="text"
            placeholder="输入你听到的内容…"
            v-model="fillVal"
            :disabled="locked"
            @keyup.enter="!locked && fillVal.trim() && answer(fillVal.trim())"
          />
          <button v-if="!locked" class="lp-fill-submit" :disabled="!fillVal.trim()" @click="answer(fillVal.trim(), $event)">提交</button>
        </div>

        <!-- 即时反馈 -->
        <div v-if="locked && feedback" class="lp-feedback" :class="feedback.is_correct ? 'ok' : 'no'">
          <div class="fb-head">
            <span v-if="feedback.is_correct" class="fb-emoji">{{ cheerEmoji }}</span>
            <span v-else class="fb-emoji">💡</span>
            <span class="fb-title">{{ feedback.is_correct ? cheerText : '再看一眼解析' }}</span>
          </div>
          <div v-if="!feedback.is_correct" class="fb-answer">
            正确答案：<b>{{ correctDisplay }}</b>
          </div>
          <div v-if="feedback.explanation" class="fb-explain">{{ feedback.explanation }}</div>
        </div>
      </section>

      <!-- 底部操作 -->
      <div class="lp-footer">
        <button v-if="locked" class="lp-submit" :disabled="submitting" @click="next">
          {{ submitting ? '处理中...' : (isLast ? '查看结果' : '下一题 →') }}
        </button>
        <div v-else class="lp-hint">👆 选择你的答案</div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Headset } from '@element-plus/icons-vue'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'
import ListeningPlayer from '@/components/grammar/ListeningPlayer.vue'
import { ElMessage } from 'element-plus'
import { useAnswerFeedback } from '@/composables/useAnswerFeedback'
import {
  getListeningSession,
  checkListeningAnswer,
  submitListeningSession,
  type ListeningGroup,
  type ListeningCheckResult,
} from '@/api/listening'

interface FlatQ {
  question_id: string
  question_type: string
  text: string
  options?: Record<string, string>
  _audio: string
  _dialogue: boolean
  _gid: string
  _groupSize: number
  _qInGroup: number
}

const CHEERS = ['太棒了！', '答对了！', '真厉害！', '完全正确！', '很好，继续保持！']
const CHEER_EMOJI = ['🎉', '👏', '🌟', '✨', '🏆']

const route = useRoute()
const router = useRouter()
const sessionId = route.query.sessionId as string

const loading = ref(true)
const submitting = ref(false)
const groups = ref<ListeningGroup[]>([])
const idx = ref(0)
const picked = ref('')
const fillVal = ref('')
const locked = ref(false)
const feedback = ref<ListeningCheckResult | null>(null)
const results = ref<Record<number, number>>({})   // 全局题序 → 1/0
const answers = ref<Record<string, string>>({})   // question_id → 学生答案
const startTime = ref(Date.now())
const cheerText = ref('')
const cheerEmoji = ref('')
const fb = useAnswerFeedback()

const flat = computed<FlatQ[]>(() => {
  const list: FlatQ[] = []
  groups.value.forEach((g) => {
    const gid = g.group_id || `single::${g.questions[0]?.question_id || g.group_index}`
    g.questions.forEach((q, qi) => {
      list.push({
        question_id: q.question_id,
        question_type: q.question_type,
        text: q.text,
        options: q.options,
        _audio: g.audio_text,
        _dialogue: !!g.is_dialogue,
        _gid: gid,
        _groupSize: g.questions.length,
        _qInGroup: qi,
      })
    })
  })
  return list
})

const current = computed(() => flat.value[idx.value])
const isLast = computed(() => idx.value >= flat.value.length - 1)

const correctDisplay = computed(() => {
  const c = feedback.value?.correct || ''
  if (current.value?.question_type === 'choice' && current.value.options) {
    return current.value.options[c] ? `${c}. ${current.value.options[c]}` : c
  }
  return c
})

function optionClass(key: string) {
  if (!locked.value) return { picked: picked.value === key }
  return {
    picked: picked.value === key,
    'is-correct': key === feedback.value?.correct,
    'is-wrong': picked.value === key && key !== feedback.value?.correct,
  }
}
function judgeClass(val: string) {
  if (!locked.value) return { picked: picked.value === val }
  return {
    picked: picked.value === val,
    'is-correct': val === feedback.value?.correct,
    'is-wrong': picked.value === val && val !== feedback.value?.correct,
  }
}

async function answer(val: string, e?: MouseEvent) {
  if (locked.value) return
  // 必须在 await 之前取走锚点：event.currentTarget 只在事件派发期间有值，异步回来后会是 null
  const anchor = (e?.currentTarget as HTMLElement) || null
  picked.value = val
  answers.value[current.value.question_id] = val
  locked.value = true
  const qid = current.value.question_id
  const pos = idx.value
  try {
    const res = await checkListeningAnswer(sessionId, qid, val)
    feedback.value = res
    results.value[pos] = res.is_correct
    if (res.is_correct) {
      const c = pos % CHEERS.length
      cheerText.value = CHEERS[c]
      cheerEmoji.value = CHEER_EMOJI[c]
    }
    fb.judge(!!res.is_correct, { anchor })
  } catch (err) {
    console.error('判分失败:', err)
    // 判分失败不阻断流程：按已作答放行，最终 submit 仍会判分
    feedback.value = { question_id: qid, is_correct: 0, correct: '', explanation: '' }
    results.value[pos] = 0
  }
}

async function next() {
  if (!locked.value) return
  if (isLast.value) {
    await finish()
    return
  }
  // 进入下一题：重置为未答态（本题作答已记入 answers）
  idx.value += 1
  picked.value = ''
  fillVal.value = ''
  feedback.value = null
  locked.value = false
}

async function finish() {
  submitting.value = true
  try {
    const payload = Object.entries(answers.value).map(([question_id, student_answer]) => ({
      question_id,
      student_answer,
    }))
    const duration = Math.round((Date.now() - startTime.value) / 1000)
    await submitListeningSession(sessionId, payload, duration)
    router.replace({ path: '/student/english/listening/result', query: { sessionId } })
  } catch (err) {
    console.error('提交失败:', err)
    ElMessage.error('提交失败，请重试')
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  if (!sessionId) {
    router.replace('/student/english/listening')
    return
  }
  try {
    const data = await getListeningSession(sessionId)
    groups.value = data.items || []
    startTime.value = Date.now()
  } catch (err) {
    console.error('加载听力会话失败:', err)
    router.replace('/student/english/listening')
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.listening-practice {
  max-width: 680px;
  margin: 0 auto;
  padding: 4px 0 32px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  position: relative;
}
.progress-line { display: flex; align-items: center; justify-content: space-between; padding: 0 4px; }
.pl-text { font-size: 13px; font-weight: 600; color: var(--text-secondary); }
.dots { display: flex; gap: 5px; }
.dot { width: 8px; height: 8px; border-radius: 50%; background: var(--border-light); }
.dot.cur { background: var(--color-primary); transform: scale(1.35); }
.dot.done { background: var(--color-success); }
.dot.right { background: var(--color-success); }
.dot.bad { background: var(--color-danger); }

.lp-card {
  display: flex; flex-direction: column; gap: 12px; padding: 16px;
  border-radius: var(--radius-xl); background: var(--bg-primary); box-shadow: var(--shadow-sm);
}
.lp-group-badge { font-size: 12px; font-weight: 600; color: var(--color-primary); }
.lp-q-text { font-size: 16px; font-weight: 600; color: var(--text-primary); line-height: 1.5; white-space: pre-line; }
.lp-options { display: flex; flex-direction: column; gap: 8px; }
.lp-option {
  display: flex; align-items: center; gap: 10px; padding: 12px 14px; border-radius: var(--radius-lg);
  border: 1.5px solid var(--border-light); background: var(--bg-secondary); cursor: pointer;
  text-align: left; font: inherit; color: inherit; transition: all 0.15s;
}
.lp-option:disabled { cursor: default; }
.lp-option.picked { border-color: var(--color-primary); background: color-mix(in srgb, var(--color-primary) 12%, var(--bg-primary)); }
.lp-option.is-correct { border-color: var(--color-success); background: color-mix(in srgb, var(--color-success) 14%, var(--bg-primary)); }
.lp-option.is-wrong { border-color: var(--color-danger); background: color-mix(in srgb, var(--color-danger) 12%, var(--bg-primary)); }
.lp-opt-key {
  width: 26px; height: 26px; flex-shrink: 0; border-radius: 50%; background: var(--bg-primary);
  border: 1px solid var(--border-light); display: flex; align-items: center; justify-content: center;
  font-size: 13px; font-weight: 700; color: var(--text-secondary);
}
.lp-option.picked .lp-opt-key { background: var(--color-primary); color: #fff; border-color: var(--color-primary); }
.lp-opt-val { font-size: 14px; color: var(--text-primary); flex: 1; }
.lp-opt-mark { font-size: 16px; font-weight: 800; }
.lp-opt-mark.ok { color: var(--color-success); }
.lp-opt-mark.no { color: var(--color-danger); }

.lp-judge { display: flex; gap: 10px; }
.lp-judge-btn {
  flex: 1; padding: 12px; border-radius: var(--radius-lg); border: 1.5px solid var(--border-light);
  background: var(--bg-secondary); font: inherit; font-weight: 600; color: var(--color-success); cursor: pointer;
}
.lp-judge-btn.wrong { color: var(--color-danger); }
.lp-judge-btn.picked { border-color: currentColor; background: color-mix(in srgb, currentColor 12%, var(--bg-primary)); }
.lp-judge-btn.is-correct { border-color: var(--color-success); background: color-mix(in srgb, var(--color-success) 16%, var(--bg-primary)); }
.lp-judge-btn.is-wrong { border-color: var(--color-danger); background: color-mix(in srgb, var(--color-danger) 14%, var(--bg-primary)); }
.lp-judge-btn:disabled { cursor: default; }

.lp-fill { display: flex; gap: 8px; }
.lp-fill-input {
  flex: 1; padding: 11px 14px; border-radius: var(--radius-lg); border: 1.5px solid var(--border-light);
  background: var(--bg-secondary); font: inherit; font-size: 14px;
}
.lp-fill-submit {
  padding: 0 20px; border-radius: var(--radius-lg); border: none; background: var(--color-primary);
  color: #fff; font-weight: 600; cursor: pointer;
}

.lp-feedback { padding: 12px 14px; border-radius: var(--radius-lg); animation: fadein 0.25s ease; }
.lp-feedback.ok { background: color-mix(in srgb, var(--color-success) 12%, var(--bg-primary)); border: 1px solid color-mix(in srgb, var(--color-success) 30%, transparent); }
.lp-feedback.no { background: color-mix(in srgb, var(--color-danger) 10%, var(--bg-primary)); border: 1px solid color-mix(in srgb, var(--color-danger) 28%, transparent); }
.fb-head { display: flex; align-items: center; gap: 8px; }
.fb-emoji { font-size: 20px; }
.fb-title { font-size: 15px; font-weight: 700; color: var(--text-primary); }
.fb-answer { font-size: 14px; color: var(--text-secondary); margin-top: 6px; }
.fb-answer b { color: var(--color-success); }
.fb-explain { font-size: 13px; color: var(--text-tertiary); margin-top: 6px; line-height: 1.6; }

.lp-footer { position: sticky; bottom: 0; padding-top: 4px; }
.lp-hint { text-align: center; font-size: 13px; color: var(--text-tertiary); padding: 8px; }
.lp-submit {
  width: 100%; padding: 14px; border-radius: var(--radius-full); border: none;
  background: linear-gradient(135deg, var(--color-primary), var(--color-accent)); color: #fff;
  font-size: 16px; font-weight: 600; cursor: pointer;
}
.lp-submit:disabled { opacity: 0.5; cursor: not-allowed; }
@keyframes fadein { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: none; } }
</style>
