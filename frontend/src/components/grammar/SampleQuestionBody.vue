<template>
  <div class="qbody">
    <!-- 元信息 chips -->
    <div class="q-meta">
      <span class="q-num">第 {{ num }} 题</span>
      <span class="q-chip sub">{{ q.content.sub_type }}</span>
      <span class="q-chip" v-if="q.grade">{{ gradeLabel }}</span>
      <span class="q-chip">难度 {{ '★'.repeat(q.difficulty || 2) }}</span>
      <span class="q-chip code" v-for="c in (q.content.grammar_topic_codes || [])" :key="c">{{ c }}</span>
    </div>

    <!-- 题干 -->
    <div class="q-text">{{ q.content.text }}</div>

    <!-- 选择/判断/填空 三类作答区 -->
    <!-- choice：options 对象网格 -->
    <div v-if="q.question_type === 'choice' && q.content.options" class="q-options">
      <button
        v-for="(label, key) in q.content.options"
        :key="key"
        :class="['opt', optionClass(key as string)]"
        :disabled="locked"
        @click="$emit('answerChoice', q, key as string)"
      >
        <span class="opt-key">{{ key }}</span>
        <span class="opt-text">{{ label }}</span>
      </button>
    </div>

    <!-- judgment：正确 / 错误 -->
    <div v-else-if="q.question_type === 'judgment'" class="q-judgment">
      <button
        v-for="val in ['正确', '错误']" :key="val"
        :class="['judge-btn', judgeClass(val)]"
        :disabled="locked"
        @click="$emit('answerJudgment', q, val)"
      >{{ val }}</button>
    </div>

    <!-- fill_blank：文本输入（样例均单空、单词级） -->
    <div v-else-if="q.question_type === 'fill_blank'" class="q-fill">
      <input
        class="fill-input"
        type="text"
        placeholder="输入答案…"
        v-model="state.student"
        :disabled="locked"
        @keyup.enter="$emit('confirmFill', q)"
      />
      <el-button size="small" type="primary" :disabled="locked" @click="$emit('confirmFill', q)">确认</el-button>
    </div>

    <!-- 结果 + 解析 -->
    <div v-if="showResult" class="q-result" :class="resultClass">
      <div class="q-result-head">
        <span class="q-result-flag">{{ resultFlag }}</span>
        <span v-if="state.answered" class="q-your">你的答案：{{ state.student || '未作答' }}</span>
      </div>
      <div class="q-correct">正确答案：<b>{{ correctDisplay }}</b></div>
      <div v-if="q.content.explanation" class="q-explain">💡 {{ q.content.explanation }}</div>
      <!-- 听力题交卷后显示原文 -->
      <div v-if="q.content.audio_text" class="q-script">
        <div class="q-script-label">🎧 听力原文</div>
        <TranscriptBubbles :audio-text="q.content.audio_text" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { SampleQuestion } from '@/api/grammar'
import TranscriptBubbles from '@/components/common/TranscriptBubbles.vue'

interface QState { answered: boolean; student: string; correct: boolean }

const props = defineProps<{
  q: SampleQuestion
  num: number
  reveal: boolean
  state: QState
}>()

defineEmits<{
  (e: 'answerChoice', q: SampleQuestion, key: string): void
  (e: 'answerJudgment', q: SampleQuestion, val: string): void
  (e: 'confirmFill', q: SampleQuestion): void
}>()

const gradeLabel = computed(() => (props.q.grade ? `${['一', '二', '三', '四', '五', '六'][props.q.grade - 1] || props.q.grade}年级` : ''))
const showResult = computed(() => props.state.answered || props.reveal)
const locked = computed(() => props.state.answered || props.reveal)
const correctKey = computed(() => (props.q.content.answer || '').trim())

const resultClass = computed(() => {
  if (props.reveal && !props.state.answered) return 'reveal'
  return props.state.correct ? 'right' : 'wrong'
})
const resultFlag = computed(() => {
  if (props.reveal && !props.state.answered) return '📘 参考答案'
  return props.state.correct ? '✓ 回答正确' : '✗ 回答错误'
})

const correctDisplay = computed(() => {
  const k = correctKey.value
  if (props.q.question_type === 'choice' && props.q.content.options) {
    const label = props.q.content.options[k] || props.q.content.options[k.toUpperCase()]
    return label ? `${k}. ${label}` : k
  }
  return k
})

function optionClass(key: string) {
  if (!showResult.value) return { selected: props.state.student === key }
  const isCorrect = key.toUpperCase() === correctKey.value.toUpperCase()
  return {
    selected: props.state.student === key,
    correct: isCorrect,
    wrong: props.state.answered && props.state.student === key && !isCorrect,
  }
}

function judgeClass(val: string) {
  if (!showResult.value) return { selected: props.state.student === val }
  const isCorrect = val === correctKey.value
  return {
    selected: props.state.student === val,
    correct: isCorrect,
    wrong: props.state.answered && props.state.student === val && !isCorrect,
  }
}
</script>

<style scoped>
.qbody {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.q-meta { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.q-num { font-size: 13px; font-weight: 700; color: var(--text-primary); margin-right: 2px; }
.q-chip {
  font-size: 11px; color: var(--text-tertiary);
  background: var(--bg-secondary); padding: 2px 8px; border-radius: 10px;
}
.q-chip.sub { color: var(--color-primary); background: color-mix(in srgb, var(--color-primary) 12%, transparent); font-weight: 600; }
.q-chip.code { font-family: monospace; color: var(--text-secondary); }

.q-text {
  font-size: 15px; line-height: 1.7; color: var(--text-primary);
  white-space: pre-line;
}

.q-options { display: flex; flex-direction: column; gap: 8px; }

.opt {
  display: flex; align-items: flex-start; gap: 10px;
  padding: 11px 14px; border-radius: var(--radius-lg);
  border: 1px solid var(--border-light); background: var(--bg-primary);
  text-align: left; cursor: pointer; transition: all 0.15s;
}
.opt:hover:not(:disabled) { border-color: var(--color-primary); }
.opt.selected { border-color: var(--color-primary); background: color-mix(in srgb, var(--color-primary) 8%, var(--bg-primary)); }
.opt.correct { border-color: var(--color-success); background: color-mix(in srgb, var(--color-success) 12%, var(--bg-primary)); }
.opt.wrong { border-color: var(--color-danger); background: color-mix(in srgb, var(--color-danger) 10%, var(--bg-primary)); }
.opt:disabled { cursor: default; }

.opt-key {
  width: 24px; height: 24px; border-radius: 50%; background: var(--bg-secondary);
  display: flex; align-items: center; justify-content: center;
  font-size: 12px; font-weight: 600; color: var(--text-secondary); flex-shrink: 0;
}
.opt.correct .opt-key { background: var(--color-success); color: #fff; }
.opt.wrong .opt-key { background: var(--color-danger); color: #fff; }
.opt-text { font-size: 14px; color: var(--text-primary); line-height: 1.5; }

.q-judgment { display: flex; gap: 10px; }
.judge-btn {
  flex: 1; padding: 12px; border-radius: var(--radius-lg);
  border: 1px solid var(--border-light); background: var(--bg-primary);
  font-size: 15px; font-weight: 600; color: var(--text-primary); cursor: pointer; transition: all 0.15s;
}
.judge-btn:hover:not(:disabled) { border-color: var(--color-primary); }
.judge-btn.selected { border-color: var(--color-primary); background: color-mix(in srgb, var(--color-primary) 8%, var(--bg-primary)); }
.judge-btn.correct { border-color: var(--color-success); background: color-mix(in srgb, var(--color-success) 12%, var(--bg-primary)); color: var(--color-success); }
.judge-btn.wrong { border-color: var(--color-danger); background: color-mix(in srgb, var(--color-danger) 10%, var(--bg-primary)); color: var(--color-danger); }
.judge-btn:disabled { cursor: default; }

.q-fill { display: flex; gap: 10px; align-items: center; }
.fill-input {
  flex: 1; padding: 11px 14px; border-radius: var(--radius-lg);
  border: 1px solid var(--border-light); background: var(--bg-primary);
  font-size: 15px; color: var(--text-primary); outline: none;
}
.fill-input:focus { border-color: var(--color-primary); }
.fill-input:disabled { background: var(--bg-secondary); color: var(--text-secondary); }

.q-result {
  padding: 12px 14px; border-radius: var(--radius-lg);
  border: 1px solid var(--border-light); background: var(--bg-secondary);
  display: flex; flex-direction: column; gap: 6px;
}
.q-result.right { border-color: color-mix(in srgb, var(--color-success) 40%, var(--border-light)); background: color-mix(in srgb, var(--color-success) 7%, var(--bg-primary)); }
.q-result.wrong { border-color: color-mix(in srgb, var(--color-danger) 40%, var(--border-light)); background: color-mix(in srgb, var(--color-danger) 6%, var(--bg-primary)); }
.q-result-head { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.q-result-flag { font-size: 14px; font-weight: 700; color: var(--text-primary); }
.q-result.right .q-result-flag { color: var(--color-success); }
.q-result.wrong .q-result-flag { color: var(--color-danger); }
.q-your { font-size: 13px; color: var(--text-secondary); }
.q-correct { font-size: 13px; color: var(--text-secondary); }
.q-correct b { color: var(--text-primary); }
.q-explain { font-size: 13px; line-height: 1.7; color: var(--text-secondary); }
.q-script {
  display: flex; flex-direction: column; gap: 7px;
  padding-top: 8px; border-top: 1px dashed var(--border-light);
}
.q-script-label { font-size: 12px; font-weight: 600; color: var(--text-primary); }
</style>
