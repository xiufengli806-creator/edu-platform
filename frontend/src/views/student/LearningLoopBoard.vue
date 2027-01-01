<template>
  <div class="loop-board">
    <PageHeader
      title="学习闭环"
      description="定卡点 → 选练法 → 对准练习 → 短复测 → 决定下一步。正确率 alone 不算完成。"
    >
      <template #actions>
        <el-button plain @click="$router.push({ name: 'StudentExamRegion' })">升学考区</el-button>
        <el-button plain @click="$router.push({ name: 'StudentRecommendations' })">练习推荐</el-button>
      </template>
    </PageHeader>

    <PanelCard title="打开新卡点">
      <el-input
        v-model="newStatement"
        type="textarea"
        :rows="2"
        maxlength="200"
        show-word-limit
        placeholder="写清一个可验证的困难，例如：不会用数轴表示有理数"
      />
      <div class="new-actions">
        <el-select v-model="newType" style="width: 140px">
          <el-option label="概念" value="concept" />
          <el-option label="联系" value="link" />
          <el-option label="熟练" value="fluency" />
          <el-option label="迁移" value="transfer" />
        </el-select>
        <el-select v-model="newSubject" clearable placeholder="学科" style="width: 120px">
          <el-option label="数学" value="MA" />
          <el-option label="英语" value="EN" />
          <el-option label="语文" value="ZH" />
          <el-option label="物理" value="PH" />
          <el-option label="化学" value="CH" />
        </el-select>
        <el-button type="primary" :loading="creating" @click="createNew">创建卡点</el-button>
      </div>
    </PanelCard>

    <PanelCard title="进行中的卡点" v-loading="loading">
      <EmptyState
        v-if="!loading && openItems.length === 0"
        title="还没有打开的卡点"
        description="可以从错题本、练习复盘或作业结果里启动，也可在上方直接创建"
        action-label="去错题本"
        @action="$router.push('/student/mistakes')"
      />

      <div v-for="item in openItems" :key="item.checkpoint.id" class="loop-card">
        <div class="loop-head">
          <el-tag size="small">{{ typeLabel(item.checkpoint.checkpoint_type) }}</el-tag>
          <el-tag v-if="item.checkpoint.subject" size="small" type="warning">
            {{ subjectLabel(item.checkpoint.subject) }}
          </el-tag>
          <el-tag size="small" type="info">{{ item.checkpoint.status }}</el-tag>
          <el-tag
            v-if="item.checkpoint.scope_tag"
            size="small"
            :type="scopeTagType(item.checkpoint.scope_tag)"
          >
            {{ scopeLabel(item.checkpoint.scope_tag) }}
          </el-tag>
        </div>
        <p class="statement">{{ item.checkpoint.statement }}</p>

        <div class="steps">
          <div class="step" :class="{ done: !!activeLoop(item)?.method_id }">1 选练法</div>
          <div class="step" :class="{ done: !!activeLoop(item)?.practice_session_id }">2 对准练</div>
          <div class="step" :class="{ done: !!activeLoop(item)?.retest_session_id }">3 短复测</div>
          <div class="step" :class="{ done: !!activeLoop(item)?.next_action }">4 下一步</div>
        </div>

        <div class="method-row" v-if="methodsFor(item).length">
          <el-select
            v-model="methodPick[item.checkpoint.id]"
            placeholder="按卡点类型筛练法"
            filterable
            style="flex: 1"
          >
            <el-option
              v-for="m in methodsFor(item)"
              :key="m.id"
              :label="`${m.problem}${m.subject ? ' · ' + m.subject : ''}`"
              :value="m.id"
            />
          </el-select>
          <el-button @click="bindMethod(item)" :disabled="!methodPick[item.checkpoint.id]">
            绑定练法
          </el-button>
        </div>
        <p v-else-if="methods.length" class="bound-method">
          当前卡点类型暂无精确匹配练法，可换类型或到方法库浏览
        </p>
        <p v-if="activeLoop(item)?.method_label" class="bound-method">
          当前练法：{{ activeLoop(item)?.method_label }}
        </p>
        <p v-if="entryHint(item)" class="bound-method">练习入口：{{ entryHint(item) }}</p>
        <p v-if="!item.checkpoint.subject" class="bound-method entry-fallback">
          未标注学科：将进入练习推荐页；可在上方新建卡点时选学科，或从作业/错题带学科启动。
        </p>

        <div class="action-row">
          <el-button type="primary" @click="goPractice(item)">去对准练习</el-button>
          <el-button @click="goRetest(item)">去短复测</el-button>
          <el-button plain @click="markRetest(item)">标记已短复测</el-button>
        </div>

        <div class="outcome-row">
          <el-input
            v-model="outcomePick[item.checkpoint.id]"
            placeholder="回写一条具体判断，例如：换题后能独立写出数轴三点"
          />
          <div class="outcome-actions">
            <el-button @click="finish(item, 'continue')">继续练</el-button>
            <el-button type="warning" @click="finish(item, 'switch_checkpoint')">换卡点</el-button>
            <el-button type="success" @click="finish(item, 'reduce')">减量关闭</el-button>
          </div>
        </div>
      </div>
    </PanelCard>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import {
  createCheckpoint,
  getCheckpoint,
  listCheckpoints,
  updateLoop,
  type Checkpoint,
  type LearningLoopRow,
} from '@/api/learningLoops'
import { getLearningMethods, type LearningMethod } from '@/api/learningMethods'
import { resolvePracticeEntry, type PracticeEntry } from '@/utils/practiceEntry'

const router = useRouter()
const loading = ref(false)
const creating = ref(false)
const newStatement = ref('')
const newType = ref<'concept' | 'link' | 'fluency' | 'transfer'>('concept')
const newSubject = ref<string>('MA')
const openItems = ref<{ checkpoint: Checkpoint; loops: LearningLoopRow[] }[]>([])
const methods = ref<LearningMethod[]>([])
const methodPick = reactive<Record<string, string>>({})
const outcomePick = reactive<Record<string, string>>({})

function typeLabel(t: string) {
  return ({ concept: '概念', link: '联系', fluency: '熟练', transfer: '迁移' } as Record<string, string>)[t] || t
}

function subjectLabel(s: string) {
  return (
    {
      MA: '数学',
      EN: '英语',
      ZH: '语文',
      PH: '物理',
      CH: '化学',
      HI: '历史',
      BI: '生物',
      GE: '地理',
      PO: '道法/政治',
    } as Record<string, string>
  )[s] || s
}

function methodsFor(item: { checkpoint: Checkpoint }) {
  const t = item.checkpoint.checkpoint_type
  const matched = methods.value.filter((m) => {
    const types = m.applicability?.checkpoint_types
    if (!types || types.length === 0) return true
    return types.includes(t)
  })
  return matched.length ? matched : methods.value
}

function entryFor(
  item: { checkpoint: Checkpoint },
  purpose: 'practice' | 'retest' = 'practice',
): PracticeEntry {
  const cp = item.checkpoint
  return resolvePracticeEntry({
    subject: cp.subject,
    knowledgePointId: cp.knowledge_point_id,
    purpose,
    serverEntry: purpose === 'retest' ? cp.retest_entry : cp.practice_entry,
  })
}

function entryHint(item: { checkpoint: Checkpoint }) {
  const e = entryFor(item)
  return e.label || e.path
}

function navigateEntry(entry: PracticeEntry) {
  if (entry.route_name === 'ExplanationByKp' && entry.path) {
    router.push({ path: entry.path, query: entry.query || {} })
    return
  }
  router.push({
    name: entry.route_name,
    query: entry.query || {},
  })
}

function scopeLabel(tag: string) {
  return (
    {
      required: '本考区必考',
      elective: '选考',
      out_of_exam: '不考',
      in_curriculum_not_exam: '课内非考点',
      unknown: '范围未知',
    } as Record<string, string>
  )[tag] || tag
}

function scopeTagType(tag: string) {
  if (tag === 'required') return 'success'
  if (tag === 'out_of_exam') return 'danger'
  if (tag === 'unknown') return 'info'
  return 'warning'
}

function activeLoop(item: { loops: LearningLoopRow[] }) {
  return item.loops.find((l) => l.status === 'active') || item.loops[0]
}

async function load() {
  loading.value = true
  try {
    const { items } = await listCheckpoints()
    const open = items.filter((c) => ['open', 'practicing', 'retesting'].includes(c.status))
    const detailed = await Promise.all(open.map(async (c) => getCheckpoint(c.id)))
    openItems.value = detailed
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '加载闭环失败')
  } finally {
    loading.value = false
  }
}

async function loadMethods() {
  try {
    const data = await getLearningMethods('', '', new AbortController().signal)
    methods.value = data.items || []
  } catch {
    methods.value = []
  }
}

async function createNew() {
  const stmt = newStatement.value.trim()
  if (!stmt) {
    ElMessage.warning('请先写清卡点')
    return
  }
  creating.value = true
  try {
    await createCheckpoint({
      statement: stmt,
      checkpoint_type: newType.value,
      subject: newSubject.value || undefined,
      source: 'manual',
    })
    newStatement.value = ''
    ElMessage.success('卡点已创建')
    await load()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '创建失败')
  } finally {
    creating.value = false
  }
}

async function bindMethod(item: { checkpoint: Checkpoint; loops: LearningLoopRow[] }) {
  const loop = activeLoop(item)
  const mid = methodPick[item.checkpoint.id]
  if (!loop || !mid) return
  const m = methods.value.find((x) => x.id === mid)
  try {
    await updateLoop(loop.id, {
      method_id: mid,
      method_label: m?.problem || mid,
      status: 'active',
    })
    ElMessage.success('已绑定练法')
    await load()
  } catch {
    ElMessage.error('绑定失败')
  }
}

async function goPractice(item: { checkpoint: Checkpoint; loops: LearningLoopRow[] }) {
  const loop = activeLoop(item)
  const entry = entryFor(item, 'practice')
  if (loop) {
    try {
      await updateLoop(loop.id, {
        practice_session_id: loop.practice_session_id || `pending-${Date.now()}`,
        status: 'active',
      })
    } catch {
      /* navigation still proceeds */
    }
  }
  navigateEntry(entry)
}

function goRetest(item: { checkpoint: Checkpoint }) {
  navigateEntry(entryFor(item, 'retest'))
}

async function markRetest(item: { checkpoint: Checkpoint; loops: LearningLoopRow[] }) {
  const loop = activeLoop(item)
  if (!loop) return
  try {
    await updateLoop(loop.id, {
      retest_session_id: loop.retest_session_id || `manual-${Date.now()}`,
      status: 'waiting_retest',
    })
    ElMessage.success('已记录短复测')
    await load()
  } catch {
    ElMessage.error('更新失败')
  }
}

async function finish(
  item: { checkpoint: Checkpoint; loops: LearningLoopRow[] },
  next: 'continue' | 'switch_checkpoint' | 'reduce',
) {
  const loop = activeLoop(item)
  if (!loop) return
  const note = (outcomePick[item.checkpoint.id] || '').trim()
  if (!note) {
    ElMessage.warning('请先写一条具体判断再决定下一步')
    return
  }
  try {
    await updateLoop(loop.id, {
      outcome_note: note,
      next_action: next,
      close_checkpoint: next === 'reduce',
      status: next === 'continue' ? 'active' : 'done',
    })
    ElMessage.success(next === 'reduce' ? '卡点已关闭并减量' : '已记录下一步')
    await load()
  } catch {
    ElMessage.error('保存失败')
  }
}

onMounted(async () => {
  await Promise.all([load(), loadMethods()])
})
</script>

<style scoped>
.loop-board {
  padding: 16px 20px 40px;
  max-width: 880px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.new-actions {
  margin-top: 10px;
  display: flex;
  gap: 10px;
  align-items: center;
}

.loop-card {
  border: 1px solid var(--border-color, #ebeef5);
  border-radius: 12px;
  padding: 14px;
  margin-bottom: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.loop-head {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.statement {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  line-height: 1.45;
}

.steps {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 6px;
}

.step {
  font-size: 12px;
  text-align: center;
  padding: 6px 4px;
  border-radius: 8px;
  background: #f5f7fa;
  color: var(--text-tertiary);
}

.step.done {
  background: #e8f5e9;
  color: #2e7d32;
  font-weight: 600;
}

.method-row,
.action-row,
.outcome-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: center;
}

.entry-fallback {
  color: var(--el-color-warning);
}
.bound-method {
  margin: 0;
  font-size: 13px;
  color: var(--text-secondary);
}

.outcome-row {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

@media (max-width: 640px) {
  .steps {
    grid-template-columns: 1fr 1fr;
  }
}
</style>
