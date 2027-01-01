<template>
  <div class="english-practice" v-loading="loading">

    <LearnHubHeader title="英语随手练" description="选知识点练习，交卷后逐题复盘">
      <template #icon>
        <el-icon><EditPen /></el-icon>
      </template>
    </LearnHubHeader>

    <div v-if="statsSummary" class="stats-bar">
      <div class="stat-item">
        <span class="stat-value">{{ statsSummary.total_sessions }}</span>
        <span class="stat-label">练习次数</span>
      </div>
      <div class="stat-item">
        <span class="stat-value">{{ statsSummary.total_questions }}</span>
        <span class="stat-label">累计做题</span>
      </div>
      <div class="stat-item">
        <span class="stat-value">{{ statsSummary.overall_accuracy }}%</span>
        <span class="stat-label">正确率</span>
      </div>
    </div>

    <div v-if="overview && overview.pending_review.length > 0" class="panel-card pending">
      <div class="card-title">
        <el-icon color="var(--color-danger)"><BellFilled /></el-icon>
        有练习还没复盘
      </div>
      <div
        v-for="s in overview.pending_review"
        :key="s.id"
        class="pending-item"
        @click="router.push(`/student/english/practice/${s.id}/review`)"
      >
        <span class="pending-name">{{ s.knowledge_point_names.join('、') || '英语练习' }}</span>
        <span class="pending-score">{{ s.correct_count }}/{{ s.total_count }}</span>
        <el-button type="danger" size="small" round>去复盘</el-button>
      </div>
    </div>

    <LearnTileGrid :items="entries" />

    <div v-if="overview && overview.recent_sessions.length > 0" class="panel-card">
      <div class="card-title">
        <el-icon color="var(--text-tertiary)"><Clock /></el-icon>
        最近练习
      </div>
      <div
        v-for="s in overview.recent_sessions"
        :key="s.id"
        class="recent-item"
        @click="openSession(s)"
      >
        <div class="recent-info">
          <div class="recent-name">{{ s.knowledge_point_names.join('、') || '英语练习' }}</div>
          <div class="recent-date">{{ formatDate(s.created_at) }}</div>
        </div>
        <span v-if="s.status !== 'in_progress'" class="recent-score">{{ s.correct_count }}/{{ s.total_count }}</span>
        <el-tag :type="statusTag(s.status).type" size="small">{{ statusTag(s.status).text }}</el-tag>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { BellFilled, Clock, EditPen, Aim, DataLine } from '@element-plus/icons-vue'
import { getPracticeOverview, getPracticeStats } from '@/api/practice'
import type { PracticeOverview, SessionBrief, PracticeStatsSummary } from '@/api/practice'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'
import LearnTileGrid from '@/components/common/LearnTileGrid.vue'
import type { LearnTileItem } from '@/components/common/learnTile'

const router = useRouter()
const loading = ref(false)
const overview = ref<PracticeOverview | null>(null)
const statsSummary = ref<PracticeStatsSummary | null>(null)

const entries: LearnTileItem[] = [
  { title: 'Power Up 专项练习', desc: '按级别和单元练习', path: '/student/english/power-up', color: 'var(--color-primary)', icon: EditPen },
  { title: '每日精练', desc: '选知识点练，交卷逐题复盘', path: '/student/english/practice-select', color: 'var(--color-primary)', icon: Aim },
  { title: '练习档案', desc: '趋势、薄弱点与掌握进度', path: '/student/english/practice-stats', color: 'var(--color-info)', icon: DataLine },
]

function openSession(s: SessionBrief) {
  if (s.status === 'in_progress') {
    router.push(`/student/english/practice/${s.id}`)
  } else {
    router.push(`/student/english/practice/${s.id}/review`)
  }
}

function statusTag(status: string): { type: 'success' | 'warning' | 'info'; text: string } {
  if (status === 'reviewed') return { type: 'success', text: '已复盘' }
  if (status === 'submitted') return { type: 'warning', text: '待复盘' }
  return { type: 'info', text: '答题中' }
}

function formatDate(dateStr: string | null) {
  if (!dateStr) return ''
  return new Date(dateStr).toLocaleDateString('zh-CN')
}

onMounted(async () => {
  loading.value = true
  try {
    const [ov, stats] = await Promise.all([
      getPracticeOverview(true),
      getPracticeStats().catch(() => null),
    ])
    overview.value = ov
    statsSummary.value = stats
  } catch (error) {
    console.error('Failed to load data:', error)
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.english-practice {
  max-width: 640px;
  margin: 0 auto;
  padding: 4px 0 16px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.stats-bar {
  display: flex;
  justify-content: space-around;
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  padding: 14px 0;
}

.stat-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
}

.stat-value {
  font-family: var(--font-family-display);
  font-size: 22px;
  font-weight: 700;
  color: var(--color-primary);
}

.stat-label {
  font-size: 12px;
  color: var(--text-tertiary);
}

.panel-card {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-xl);
  padding: 14px;
}

.panel-card.pending {
  border-color: color-mix(in srgb, var(--color-danger) 25%, var(--border-light));
}

.card-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 10px;
}

.pending-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: var(--radius-md);
  background: color-mix(in srgb, var(--color-danger) 8%, var(--bg-primary));
  cursor: pointer;
  margin-bottom: 6px;
}

.pending-item:last-child { margin-bottom: 0; }

.pending-name {
  flex: 1;
  font-size: 13px;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pending-score {
  font-size: 12px;
  color: var(--text-tertiary);
}

.recent-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 4px;
  border-bottom: 1px solid var(--border-light);
  cursor: pointer;
}

.recent-item:last-child { border-bottom: none; }

.recent-info {
  flex: 1;
  min-width: 0;
}

.recent-name {
  font-size: 13px;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.recent-date {
  font-size: 11px;
  color: var(--text-tertiary);
}

.recent-score {
  font-size: 12px;
  color: var(--text-secondary);
}
</style>
