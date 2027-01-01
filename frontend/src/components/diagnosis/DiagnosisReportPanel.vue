<template>
  <div class="diagnosis-panel" v-loading="loading">
    <el-empty
      v-if="!loading && items.length === 0"
      description="暂无 AI 诊断报告（孩子在结果页点开'AI诊断'后，这里就能看到）"
      :image-size="80"
    />

    <div v-for="item in items" :key="item.id" class="diag-item" @click="openDetail(item)">
      <div class="diag-item-head">
        <el-tag size="small" :type="cognitionTag(item).type" effect="dark">
          {{ cognitionTag(item).label }}
        </el-tag>
        <span v-if="item.subject" class="diag-subject">{{ subjectLabel(item.subject) }}</span>
        <span class="diag-time">{{ formatTime(item.created_at) }}</span>
      </div>
      <div class="diag-question">{{ item.question_text || '（题目内容缺失）' }}</div>
      <div v-if="item.content?.cognitive_diagnosis" class="diag-summary">
        {{ item.content.cognitive_diagnosis.slice(0, 80) }}{{ item.content.cognitive_diagnosis.length > 80 ? '…' : '' }}
      </div>
    </div>

    <!-- 详情抽屉 -->
    <el-drawer v-model="detailVisible" :title="'AI 诊断报告'" size="min(92vw, 560px)">
      <template v-if="current">
        <div class="detail-head">
          <el-tag :type="cognitionTag(current).type" effect="dark">{{ cognitionTag(current).label }}</el-tag>
          <span class="diag-time">{{ formatTime(current.created_at) }}</span>
        </div>
        <div class="detail-question">{{ current.question_text }}</div>

        <template v-if="current.content">
          <div v-for="sec in sections" :key="sec.key" class="detail-section">
            <template v-if="current.content[sec.key]">
              <div class="section-title">{{ sec.icon }} {{ sec.title }}</div>
              <p class="section-body">{{ sectionText(current.content[sec.key]) }}</p>
            </template>
          </div>
        </template>
        <el-empty v-else description="诊断内容为空" :image-size="60" />
      </template>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { getStudentDiagnoses } from '@/api/analytics'
import type { StudentDiagnosisItem } from '@/api/analytics'

const props = defineProps<{
  studentId: string
}>()

const loading = ref(false)
const items = ref<StudentDiagnosisItem[]>([])
const detailVisible = ref(false)
const current = ref<StudentDiagnosisItem | null>(null)

// 六段诊断内容（与学生端结构一致）
const sections = [
  { key: 'reading_guide' as const, title: '读题指导', icon: '📖' },
  { key: 'solution_ideas' as const, title: '解题思路', icon: '💡' },
  { key: 'knowledge_points' as const, title: '知识点定位', icon: '🎯' },
  { key: 'standard_process' as const, title: '标准解题过程', icon: '📝' },
  { key: 'cognitive_diagnosis' as const, title: '认知诊断', icon: '🧠' },
  { key: 'suggestions' as const, title: '后续建议', icon: '🚀' },
]

/** 自信度×对错 六格认知标签（与学生端口径一致） */
function cognitionTag(item: StudentDiagnosisItem): { label: string; type: 'success' | 'danger' | 'warning' | 'info' } {
  const conf = item.confidence
  const correct = item.is_correct === 1
  if (correct) {
    if (conf === 'unknown') return { label: '蒙对', type: 'warning' }
    if (conf === 'unsure') return { label: '模糊答对', type: 'info' }
    return { label: '掌握良好', type: 'success' }
  }
  if (conf === 'unknown') return { label: '知识空白', type: 'info' }
  if (conf === 'unsure') return { label: '模糊出错', type: 'warning' }
  return { label: '自信但错', type: 'danger' }
}

function subjectLabel(subject: string): string {
  const map: Record<string, string> = { EN: '英语', MA: '数学', ZH: '语文' }
  return map[subject] || subject
}

function formatTime(iso: string | null): string {
  if (!iso) return ''
  const d = new Date(iso)
  return `${d.getMonth() + 1}/${d.getDate()} ${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`
}

/** 诊断段落内容兼容字符串/数组两种存法（如知识点定位可能是数组） */
function sectionText(value: unknown): string {
  if (Array.isArray(value)) return value.join('、')
  return String(value ?? '')
}

function openDetail(item: StudentDiagnosisItem) {
  current.value = item
  detailVisible.value = true
}

async function load() {
  if (!props.studentId) return
  loading.value = true
  try {
    const result = await getStudentDiagnoses(props.studentId)
    items.value = result.items
  } catch (error) {
    console.error('Failed to load student diagnoses:', error)
    items.value = []
  } finally {
    loading.value = false
  }
}

watch(() => props.studentId, load)
onMounted(load)
</script>

<style scoped>
.diagnosis-panel {
  min-height: 80px;
}

.diag-item {
  padding: 12px 14px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 10px;
  margin-bottom: 10px;
  cursor: pointer;
  transition: box-shadow 0.2s;
}

.diag-item:hover {
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.08);
}

.diag-item-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}

.diag-subject {
  font-size: 12px;
  color: #909399;
}

.diag-time {
  margin-left: auto;
  font-size: 12px;
  color: #c0c4cc;
}

.diag-question {
  font-size: 14px;
  color: #303133;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.diag-summary {
  margin-top: 6px;
  font-size: 12px;
  color: #909399;
}

.detail-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.detail-question {
  background: #f8f9fb;
  border-radius: 8px;
  padding: 10px 12px;
  font-size: 14px;
  color: #303133;
  margin-bottom: 14px;
}

.detail-section {
  margin-bottom: 4px;
}

.section-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 4px;
}

.section-body {
  font-size: 13px;
  color: #606266;
  line-height: 1.7;
  margin: 0 0 12px;
  white-space: pre-wrap;
}
</style>
