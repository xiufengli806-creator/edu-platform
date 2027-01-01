<template>
  <form class="ask" @submit.prevent="ask()">
    <el-input v-model="question" maxlength="200" aria-label="你遇到的学习问题" placeholder="例如：数学错题看完答案还是不会" />
    <el-button type="primary" native-type="submit" :disabled="!question.trim()" :loading="loading">提问</el-button>
  </form>
  <p v-if="failed" role="alert">回答加载失败，请重新提问。</p>
  <section v-if="answer && !loading" aria-live="polite">
    <p>你的问题：{{ submittedQuestion }}</p>
    <template v-if="answer.status === 'clarify'">
      <p>下面哪种情况更接近？也可以在上面补充你卡在哪一步。</p>
      <div class="options">
        <el-button v-for="option in answer.options" :key="option.id" @click="ask(option.id)">
          {{ option.label }}
        </el-button>
      </div>
    </template>
    <div v-else class="answers">
      <LearningMethodCard v-for="method in answer.items" :key="method.id" :method="method" />
    </div>
  </section>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'
import { askLearningMethod, type MethodAnswer } from '@/api/learningMethods'
import LearningMethodCard from './LearningMethodCard.vue'

const question = ref('')
const submittedQuestion = ref('')
const answer = ref<MethodAnswer>()
const loading = ref(false)
const failed = ref(false)
let request: AbortController | undefined

async function ask(problemId = '') {
  const text = problemId ? submittedQuestion.value : question.value.trim()
  if (!text) return
  const controller = new AbortController()
  request?.abort()
  request = controller
  submittedQuestion.value = text
  failed.value = false
  loading.value = true
  try {
    const result = await askLearningMethod(text, problemId, controller.signal)
    if (!controller.signal.aborted) answer.value = result
  } catch {
    if (!controller.signal.aborted) {
      answer.value = undefined
      failed.value = true
    }
  } finally {
    if (!controller.signal.aborted) loading.value = false
  }
}

onBeforeUnmount(() => request?.abort())
</script>

<style scoped>
.ask, .options { display: flex; flex-wrap: wrap; gap: 8px; }
.ask .el-input { flex: 1 1 260px; }
.options .el-button { margin-left: 0; max-width: 100%; white-space: normal; height: auto; min-height: 32px; }
.answers { display: grid; gap: 12px; }
</style>
