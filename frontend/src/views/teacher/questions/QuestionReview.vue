<template>
  <div class="review-page" v-loading="loading">
    <PageHeader title="独立审题" description="先作答，再核对。每一次上架都留下审核依据。">
      <template #actions><el-button @click="$router.push('/teacher/questions')">返回题库</el-button></template>
    </PageHeader>
    <div class="review-layout">
      <aside class="review-queue">
        <div class="queue-heading">待审题目 <span>{{ total }}</span></div>
        <button v-for="q in items" :key="q.id" class="queue-item" :class="{ selected: current?.id === q.id }" @click="select(q)">
          {{ q.content.text }}
        </button>
        <el-pagination v-if="total > 10" v-model:current-page="page" :total="total" :page-size="10" layout="prev, next" @current-change="load" />
      </aside>
      <main>
        <el-empty v-if="!current" description="暂无待审题目" />
        <PanelCard v-else :title="attempt ? '02 核对规则与每个选项' : '01 隐藏答案，独立作答'">
          <p class="question-stem">{{ current.content.text }}</p>
          <div v-if="current.question_type === 'choice'" class="answer-options">
            <button v-for="(value, key) in current.content.options" :key="key" :disabled="!!attempt || busy" :class="{ chosen: answer === key }" @click="answer = String(key)">
              <b>{{ key }}</b> {{ value }}
            </button>
          </div>
          <el-radio-group v-else-if="current.question_type === 'judgment'" v-model="answer" :disabled="!!attempt || busy">
            <el-radio-button value="正确">正确</el-radio-button><el-radio-button value="错误">错误</el-radio-button>
          </el-radio-group>
          <el-input v-else v-model="answer" type="textarea" :rows="2" :disabled="!!attempt || busy" aria-label="独立答案" placeholder="请先独立填写答案" />
          <el-button v-if="!attempt" class="submit-attempt" type="primary" :loading="busy" :disabled="!answer.trim()" @click="solve">提交独立答案，再查看解析</el-button>
          <section v-if="attempt" class="review-evidence">
            <el-alert v-if="attempt.agrees === false" title="独立答案与预设答案不一致，请退回核查" type="warning" :closable="false" />
            <el-alert v-else-if="attempt.agrees === null" title="此题需人工判断，请核对独立答案与评分依据" type="info" :closable="false" />
            <p>独立答案：<strong>{{ attempt.independent_answer }}</strong></p>
            <p>预设答案：<strong>{{ attempt.answer.correct }}</strong></p>
            <p v-if="attempt.knowledge_points?.length">关联知识点：{{ attempt.knowledge_points.map(p => p.name).join('、') }}</p>
            <p v-if="attempt.grammar_topics?.length">语法考点：{{ attempt.grammar_topics.map(p => p.name).join('、') }}</p>
            <p v-if="attempt.source_rule">讲解依据（{{ attempt.source_section?.title }}）：{{ attempt.source_rule }}</p>
            <p>具体规则：{{ attempt.tested_rule || '请结合题目内容核对考查规则' }}</p>
            <p class="analysis">{{ attempt.analysis || attempt.answer.explanation }}</p>
            <div v-for="(value, key) in current.content.options" :key="key" class="option-review">
              <label :for="`reason-${key}`">{{ key }} · {{ value }}</label>
              <p v-if="attempt.distractor_diagnostics[String(key)]">命题错因：{{ attempt.distractor_diagnostics[String(key)].explanation }}</p>
              <el-input :id="`reason-${key}`" v-model="optionReviews[String(key)]" :aria-label="`选项${key}审核理由`" placeholder="写出该项成立或排除的理由（至少8字）" />
            </div>
            <div class="review-checks">
              <el-checkbox v-model="checks.context_sufficient">语境线索充分</el-checkbox>
              <el-checkbox v-model="checks.unique_answer">答案唯一</el-checkbox>
              <el-checkbox v-model="checks.explanation_consistent">解析与题目一致</el-checkbox>
              <el-checkbox v-model="checks.answer_supported">答案有明确规则依据</el-checkbox>
            </div>
          </section>
          <div class="review-actions">
            <el-input v-model="note" aria-label="审核备注" placeholder="审核备注；退回时须说明原因（至少8字）" />
            <div>
              <el-button :loading="busy" :disabled="note.trim().length < 8" @click="decide('reject')">退回修改</el-button>
              <el-button type="success" :loading="busy" :disabled="!canApprove" @click="decide('approve')">审核通过并上架</el-button>
            </div>
          </div>
        </PanelCard>
      </main>
    </div>
  </div>
</template>
<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import { questionReviewApi, type PendingQuestion, type ReviewAttemptResult } from '@/api/questionGenerate'
const loading = ref(false), busy = ref(false), page = ref(1), total = ref(0)
const items = ref<PendingQuestion[]>([]), current = ref<PendingQuestion | null>(null)
const answer = ref(''), note = ref(''), attempt = ref<ReviewAttemptResult | null>(null)
const optionReviews = reactive<Record<string, string>>({})
const checks = reactive({ context_sufficient: false, unique_answer: false, explanation_consistent: false, answer_supported: false })
function select(q: PendingQuestion) {
  current.value = q; answer.value = ''; note.value = ''; attempt.value = null
  Object.keys(optionReviews).forEach(k => delete optionReviews[k])
  Object.keys(checks).forEach(k => { checks[k as keyof typeof checks] = false })
}
function message(error: any) { return error?.response?.data?.error?.message || error?.response?.data?.detail || '操作失败，请重试' }
async function load() {
  loading.value = true
  try {
    const result = await questionReviewApi.pending(page.value)
    total.value = result.total; items.value = result.items
    if (!result.items.length && page.value > 1) { page.value--; return await load() }
    current.value = null
    if (result.items[0]) select(result.items[0])
  } catch (e) { ElMessage.error(message(e)) } finally { loading.value = false }
}
async function solve() {
  if (!current.value || busy.value) return
  const selected = current.value.id
  busy.value = true
  try {
    const result = await questionReviewApi.attempt(selected, answer.value)
    if (current.value?.id === selected) attempt.value = result
  } catch (e) { ElMessage.error(message(e)) } finally { busy.value = false }
}
const canApprove = computed(() => !!attempt.value && attempt.value.agrees !== false && Object.values(checks).every(Boolean)
  && Object.keys(current.value?.content.options || {}).every(k => (optionReviews[k] || '').trim().length >= 8))
async function decide(decision: 'approve' | 'reject') {
  if (!current.value || busy.value) return
  busy.value = true
  try {
    await questionReviewApi.decide(current.value.id, { decision, fingerprint: attempt.value?.fingerprint, ...checks, option_reviews: { ...optionReviews }, note: note.value })
    ElMessage.success(decision === 'approve' ? '审核通过，题目已上架' : '已退回并保留审核记录')
    await load()
  } catch (e) { ElMessage.error(message(e)) } finally { busy.value = false }
}
onMounted(load)
</script>
<style scoped>
.review-page { max-width: 1180px; margin: 0 auto; }
.review-layout { display: grid; grid-template-columns: 260px minmax(0, 1fr); gap: 24px; margin-top: 24px; align-items: start; }
.review-queue { border-top: 3px solid var(--color-primary); padding-top: 16px; }
.queue-heading { font-weight: 600; margin-bottom: 12px; display: flex; justify-content: space-between; }
.queue-heading span { color: var(--color-primary); }
.queue-item { display: block; width: 100%; padding: 14px 12px; text-align: left; border: 0; border-bottom: 1px solid var(--el-border-color-lighter); background: transparent; cursor: pointer; line-height: 1.7; max-height: 98px; overflow: hidden; color: inherit; }
.queue-item.selected { background: var(--el-color-primary-light-9); border-left: 3px solid var(--color-primary); }
.question-stem { font-size: 18px; line-height: 1.8; white-space: pre-wrap; margin: 12px 0 24px; }
.answer-options { display: grid; gap: 10px; }
.answer-options button { border: 1px solid var(--el-border-color); border-radius: 8px; background: var(--el-fill-color-blank); color: inherit; text-align: left; padding: 13px 16px; cursor: pointer; }
.answer-options button b { display: inline-block; width: 28px; color: var(--color-primary); }
.answer-options button.chosen { border-color: var(--color-primary); background: var(--el-color-primary-light-9); }
.submit-attempt { margin-top: 24px; max-width: 100%; }
.review-evidence { margin-top: 28px; border-top: 1px solid var(--el-border-color); padding-top: 24px; line-height: 1.8; }
.analysis { white-space: pre-wrap; background: var(--el-fill-color-light); padding: 16px; border-radius: 8px; }
.option-review { margin: 18px 0; }
.option-review label { font-weight: 600; }
.option-review p { font-size: 13px; color: var(--el-text-color-secondary); }
.review-checks { display: flex; flex-wrap: wrap; gap: 4px 12px; }
.review-actions { display: grid; gap: 16px; margin-top: 24px; }
.review-actions > div { display: flex; flex-wrap: wrap; gap: 8px; }
@media (max-width: 720px) { .review-layout { grid-template-columns: 1fr; gap: 16px; } .review-queue { max-height: 230px; overflow: auto; } .question-stem { font-size: 16px; } }
</style>
