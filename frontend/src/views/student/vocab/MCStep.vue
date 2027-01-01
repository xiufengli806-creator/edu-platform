<template>
  <div class="mc-step" v-loading="loading">
    <div class="mc-word">{{ wordItem.word }}</div>
    <div class="mc-hint">选择正确的中文意思</div>

    <div class="mc-options" v-if="options.length">
      <button
        v-for="(opt, idx) in options" :key="idx"
        class="mc-opt"
        :class="{
          selected: selected === idx,
          correct: answered && idx === answerIndex,
          wrong: answered && selected === idx && idx !== answerIndex,
        }"
        :disabled="answered"
        @click="choose(idx)"
      >{{ opt }}</button>
    </div>

    <div v-if="answered" class="mc-feedback" :class="isCorrect ? 'ok' : 'no'">
      <span v-if="isCorrect">✓ 回答正确！</span>
      <span v-else>✗ 正确答案：<b>{{ correct }}</b></span>
      <el-button type="primary" round size="small" @click="$emit('done', isCorrect)">
        继续 →
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { getSeriesMCOptions, seriesSubmitAnswer, type SeriesWord } from '@/api/vocabSeries'

const props = defineProps<{
  series: string
  wordItem: SeriesWord
}>()
defineEmits<{ (e: 'done', correct: boolean): void }>()

const loading = ref(false)
const options = ref<string[]>([])
const correct = ref('')
const answerIndex = ref(-1)
const selected = ref(-1)
const answered = ref(false)
const isCorrect = ref(false)

async function load() {
  answered.value = false
  selected.value = -1
  loading.value = true
  try {
    const res = await getSeriesMCOptions(props.series, props.wordItem.chapter_id, props.wordItem.word, 3)
    options.value = res.options
    correct.value = res.correct
    answerIndex.value = res.answer_index
  } catch (e) {
    console.error('MC options load failed:', e)
    options.value = []
  } finally {
    loading.value = false
  }
}

async function choose(idx: number) {
  if (answered.value) return
  selected.value = idx
  answered.value = true
  isCorrect.value = idx === answerIndex.value
  try {
    await seriesSubmitAnswer({ series: props.series, word: props.wordItem, correct: isCorrect.value })
  } catch (e) {
    console.warn('submit failed:', e)
  }
}

watch(() => props.wordItem.word, load, { immediate: true })
</script>

<style scoped>
.mc-step {
  background: var(--bg-primary);
  border-radius: 16px;
  padding: 24px 16px;
  text-align: center;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
}
.mc-word { font-size: 34px; font-weight: 800; color: #e08a00; letter-spacing: 1px; }
.mc-hint { font-size: 14px; color: var(--text-tertiary); margin: 8px 0 20px; }
.mc-options { display: flex; flex-direction: column; gap: 12px; }
.mc-opt {
  padding: 14px 16px;
  border-radius: 12px;
  border: 1.5px solid #e5e7eb;
  background: white;
  font-size: 16px;
  color: var(--text-primary);
  cursor: pointer;
  text-align: left;
  transition: all 0.15s;
}
.mc-opt:active { transform: scale(0.99); }
.mc-opt.selected { border-color: var(--color-primary); }
.mc-opt.correct { border-color: #67c23a; background: #f0f9eb; color: #529b2e; font-weight: 600; }
.mc-opt.wrong { border-color: #f56c6c; background: #fef0f0; color: #c45656; }
.mc-feedback { margin-top: 18px; font-size: 16px; display: flex; flex-direction: column; gap: 12px; align-items: center; }
.mc-feedback.ok { color: #67c23a; }
.mc-feedback.no { color: #f56c6c; }
</style>
