<template>
  <section class="atlas-questions" aria-label="题库例题与关联试题">
    <p v-if="loading && !page" role="status">正在读取关联试题…</p>
    <p v-if="loadError" role="alert">
      关联试题加载失败。
      <button type="button" class="text-button" @click="loadQuestions()">重试</button>
    </p>
    <template v-if="page && !answering">
      <div v-if="page.example">
        <h3>例题</h3>
        <article class="example-card">
          <small>来自题库 · {{ typeLabels[page.example.question_type] }}</small>
          <p class="stem">{{ page.example.content.text }}</p>
          <ol v-if="page.example.content.options?.length" class="options">
            <li v-for="(option, index) in page.example.content.options" :key="index">{{ option }}</li>
          </ol>
          <button type="button" class="text-button" :aria-expanded="showExample" @click="showExample = !showExample">
            {{ showExample ? '收起解析' : '查看解析 →' }}
          </button>
          <div v-if="showExample" class="feedback">
            <strong>答案：{{ page.example.correct_answer }}</strong>
            <p class="stem">{{ page.example.analysis }}</p>
            <button v-if="page.questions[0]" type="button" class="text-button" @click="openQuestion(page.questions[0])">
              做一道同类题 →
            </button>
          </div>
        </article>
      </div>
      <h3>关联试题 <small v-if="page.total">{{ page.total }} 题</small></h3>
      <p v-if="!page.total" class="muted">这个知识点暂时没有可在线作答的关联试题。</p>
      <p v-else class="muted">考查：{{ pointName }}</p>
      <button
        v-for="question in page.questions"
        :key="question.id"
        type="button"
        class="question-link"
        @click="openQuestion(question)"
      >
        <span class="stem">{{ question.content.text }}</span>
        <span class="question-action">去作答 ›</span>
      </button>
      <button
        v-if="page.questions.length < page.total"
        type="button"
        class="text-button"
        :disabled="loading"
        @click="loadQuestions(true)"
      >
        {{ loading ? '正在读取…' : page.questions.length <= 2 ? '查看全部关联试题 →' : '加载更多试题 →' }}
      </button>
    </template>

    <template v-if="answering">
      <button type="button" class="text-button" @click="answering = null">← 返回知识点</button>
      <h3 ref="answerHeading" tabindex="-1">关联试题</h3>
      <article class="example-card">
        <small>{{ typeLabels[answering.question_type] }}</small>
        <p class="stem">{{ answering.content.text }}</p>
        <form @submit.prevent="submit">
          <fieldset :disabled="submitting || !!result">
            <legend>答案</legend>
            <template v-if="answering.question_type === 'choice'">
              <label v-for="(option, index) in answering.content.options" :key="index" class="choice">
                <input v-model="answer" type="radio" :value="String.fromCharCode(65 + index)" />
                {{ option }}
              </label>
            </template>
            <template v-else-if="answering.question_type === 'judgment'">
              <label v-for="option in ['对', '错']" :key="option" class="choice">
                <input v-model="answer" type="radio" :value="option" /> {{ option }}
              </label>
            </template>
            <input v-else v-model="answer" aria-label="答案" placeholder="请输入答案" class="fill-answer" />
          </fieldset>
          <label v-if="!result" class="confidence">
            把握度
            <select v-model="confidence" :disabled="submitting">
              <option value="">请选择</option>
              <option value="sure">确定</option>
              <option value="unsure">没底</option>
              <option value="unknown">不会</option>
            </select>
          </label>
          <button v-if="!result" type="submit" class="submit-answer" :disabled="submitting || !answer.trim() || !confidence">
            {{ submitting ? '正在提交…' : '提交作答' }}
          </button>
        </form>
        <p v-if="submitError" role="alert">{{ submitError }}</p>
        <div v-if="result" class="feedback" role="status">
          <strong>{{ result.is_correct ? '答对了' : '答错了' }} · 正确答案：{{ result.correct_answer }}</strong>
          <p v-if="result.analysis" class="stem">{{ result.analysis }}</p>
        </div>
      </article>
      <p class="muted">考查知识点 · <button type="button" class="text-button" @click="answering = null">{{ pointName }} ›</button></p>
    </template>
  </section>
</template>

<script setup lang="ts">
import { nextTick, onMounted, ref } from "vue";
import { getAtlasQuestions, submitAtlasQuestion, type AtlasQuestionPage } from "@/api/knowledgeAtlas";
import type { PracticeAnswerPayload, PracticeQuestion, PracticeResultItem } from "@/api/explanations";
import axios from "axios";

const props = defineProps<{ pointId: string; pointName: string }>();
const typeLabels = { choice: "选择题", judgment: "判断题", fill_blank: "填空题" };
const page = ref<AtlasQuestionPage | null>(null);
const loading = ref(false);
const loadError = ref(false);
const showExample = ref(false);
const answering = ref<PracticeQuestion | null>(null);
const answerHeading = ref<HTMLElement | null>(null);
const answer = ref("");
const confidence = ref<NonNullable<PracticeAnswerPayload["confidence"]> | "">("");
const result = ref<PracticeResultItem | null>(null);
const submitting = ref(false);
const submitError = ref("");

async function loadQuestions(append = !!page.value) {
  if (loading.value) return;
  loading.value = true;
  loadError.value = false;
  const previous = append ? page.value?.questions || [] : [];
  try {
    const next = await getAtlasQuestions(props.pointId, previous.length, append ? 30 : 2);
    page.value = { ...next, questions: [...previous, ...next.questions] };
  } catch {
    loadError.value = true;
  } finally {
    loading.value = false;
  }
}

async function openQuestion(question: PracticeQuestion) {
  answering.value = question;
  answer.value = "";
  confidence.value = "";
  result.value = null;
  submitError.value = "";
  await nextTick();
  answerHeading.value?.focus();
}

async function submit() {
  const question = answering.value;
  if (!question || !answer.value.trim() || !confidence.value || submitting.value || result.value) return;
  submitting.value = true;
  submitError.value = "";
  try {
    const response = await submitAtlasQuestion(props.pointId, {
      question_id: question.id, answer: answer.value, confidence: confidence.value,
    });
    if (answering.value === question) result.value = response.results[0] || null;
  } catch (error) {
    if (answering.value === question) {
      const detail = axios.isAxiosError(error) ? error.response?.data?.detail : null;
      submitError.value = typeof detail === "string" ? detail : "提交失败，请重试。";
    }
  } finally {
    submitting.value = false;
  }
}

onMounted(() => loadQuestions());
</script>

<style scoped>
.atlas-questions { margin-block: 1.4rem; color: #172441; }
.atlas-questions h3 { margin: 1.1rem 0 .6rem; }
.atlas-questions small, .muted { color: #506581; }
.example-card, .question-link { border: 1px solid #cfdced; border-radius: 12px; padding: 14px; background: #f7faff; }
.stem, .feedback { white-space: pre-wrap; overflow-wrap: anywhere; }
.example-card p { margin: .5rem 0; }
.text-button { border: 0; background: transparent; padding: 8px 0; color: #2544b6; font: inherit; font-weight: 700; cursor: pointer; }
.question-link { display: flex; align-items: center; justify-content: space-between; gap: 12px; width: 100%; margin-bottom: 8px; text-align: left; color: inherit; font: inherit; cursor: pointer; }
.question-link:hover { background: #eaf1ff; }
.question-action { flex-shrink: 0; color: #2544b6; font-weight: 700; }
.feedback { margin-top: 10px; padding: 12px; border-radius: 8px; background: #e8f0ff; }
.options { list-style: none; padding: 0; }
fieldset { border: 0; margin: 0; padding: 0; min-width: 0; }
.choice { display: block; padding: 6px 0; cursor: pointer; }
.fill-answer, select { width: 100%; padding: 9px 12px; border: 1px solid #aebed5; border-radius: 8px; color: inherit; font: inherit; }
.confidence { display: grid; gap: 5px; margin: 12px 0; }
.submit-answer { border: 0; background: #2d49cc; color: #fff; padding: 10px 18px; border-radius: 8px; font: inherit; font-weight: 700; cursor: pointer; }
button:disabled { opacity: .55; cursor: default; }
</style>
