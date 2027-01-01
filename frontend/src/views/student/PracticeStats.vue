<template>
  <div class="practice-stats" v-loading="loading">

    <LearnHubHeader title="练习档案" description="查看练习趋势、薄弱点与掌握进度">
      <template #icon>
        <el-icon><DataLine /></el-icon>
      </template>
    </LearnHubHeader>

    <template v-if="stats">
      <!-- 总览卡片 -->
      <div class="overview-cards">
        <div class="overview-card">
          <div class="ov-value">{{ stats.total_sessions }}</div>
          <div class="ov-label">练习次数</div>
        </div>
        <div class="overview-card">
          <div class="ov-value">{{ stats.total_questions }}</div>
          <div class="ov-label">累计做题</div>
        </div>
        <div class="overview-card">
          <div class="ov-value">{{ stats.total_correct }}</div>
          <div class="ov-label">答对题数</div>
        </div>
        <div class="overview-card highlight">
          <div class="ov-value">{{ stats.overall_accuracy }}%</div>
          <div class="ov-label">总正确率</div>
        </div>
      </div>

      <!-- 近期趋势 -->
      <div class="section-card">
        <div class="section-title">近 30 天练习趋势</div>
        <div class="chart-area">
          <div class="chart-bars">
            <div
              v-for="(day, idx) in stats.daily_stats"
              :key="idx"
              class="bar-group"
              :title="`${day.date}: ${day.count}题, 正确率${day.accuracy}%`"
            >
              <div class="bar-wrapper">
                <div
                  class="bar count-bar"
                  :style="{ height: barHeight(day.count) + '%' }"
                ></div>
              </div>
              <div class="bar-date" v-if="idx % 5 === 0">{{ day.date.slice(-2) }}</div>
            </div>
          </div>
          <div class="chart-legend">
            <span class="legend-item"><span class="legend-dot count"></span>练习量</span>
          </div>
        </div>
      </div>

      <!-- 薄弱知识点 TOP5 -->
      <div class="section-card" v-if="stats.weak_top5.length > 0">
        <div class="section-title">薄弱知识点 TOP5</div>
        <div class="weak-list">
          <div
            v-for="(item, idx) in stats.weak_top5"
            :key="item.id"
            class="weak-item"
          >
            <span class="weak-rank">{{ idx + 1 }}</span>
            <div class="weak-info">
              <div class="weak-name">{{ item.name }}</div>
              <div class="weak-meta">{{ item.dimension_label }}<span v-if="item.unit"> · {{ item.unit }}</span></div>
            </div>
            <div class="weak-accuracy" :class="{ danger: item.accuracy < 50 }">
              {{ item.accuracy }}%
            </div>
            <div class="weak-detail">{{ item.correct_count }}/{{ item.total_count }}</div>
          </div>
        </div>
      </div>

      <!-- 掌握进度 -->
      <div class="section-card" v-if="stats.unit_progress.length > 0">
        <div class="section-title">掌握进度</div>
        <div class="progress-list">
          <div v-for="unit in stats.unit_progress" :key="unit.unit" class="progress-item">
            <div class="progress-header">
              <span class="progress-unit">{{ unit.unit }}</span>
              <span class="progress-count">{{ unit.mastered }}/{{ unit.total }} 已掌握</span>
            </div>
            <div class="progress-bar-bg">
              <div
                class="progress-bar-seg mastered"
                :style="{ width: pct(unit.mastered, unit.total) + '%' }"
              ></div>
              <div
                class="progress-bar-seg learning"
                :style="{ width: pct(unit.learning, unit.total) + '%' }"
              ></div>
            </div>
            <div class="progress-legend">
              <span class="plg-item"><span class="plg-dot mastered"></span>掌握 {{ unit.mastered }}</span>
              <span class="plg-item"><span class="plg-dot learning"></span>在练 {{ unit.learning }}</span>
              <span class="plg-item"><span class="plg-dot unstarted"></span>未练 {{ unit.unstarted }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 空状态 -->
      <div v-if="stats.total_sessions === 0" class="empty-state">
        <el-icon class="empty-icon-el" :size="36"><Document /></el-icon>
        <div class="empty-text">还没有练习记录</div>
        <el-button type="primary" @click="router.push('/student/english/practice-home')">去练习</el-button>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { DataLine, Document } from '@element-plus/icons-vue'
import { getPracticeStats } from '@/api/practice'
import type { PracticeStatsSummary } from '@/api/practice'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'

const router = useRouter()
const loading = ref(false)
const stats = ref<PracticeStatsSummary | null>(null)

function barHeight(count: number): number {
  if (!stats.value) return 0
  const max = Math.max(...stats.value.daily_stats.map(d => d.count), 1)
  return Math.max(2, (count / max) * 100)
}

function pct(value: number, total: number): number {
  if (total === 0) return 0
  return Math.round((value / total) * 100)
}

onMounted(async () => {
  loading.value = true
  try {
    stats.value = await getPracticeStats()
  } catch (error) {
    console.error('Failed to load stats:', error)
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.practice-stats {
  max-width: 640px;
  margin: 0 auto;
  padding: 4px 0 16px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

/* 总览卡片 */
.overview-cards {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 10px;
}

.overview-card {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  padding: 14px 8px;
  text-align: center;
}

.overview-card.highlight {
  background: color-mix(in srgb, var(--color-primary) 10%, var(--bg-primary));
  border-color: color-mix(in srgb, var(--color-primary) 25%, var(--border-light));
}

.ov-value {
  font-family: var(--font-family-display);
  font-size: 22px;
  font-weight: 700;
  color: var(--color-primary);
}

.overview-card.highlight .ov-value {
  color: var(--color-primary);
}

.ov-label {
  font-size: 12px;
  color: var(--text-tertiary);
  margin-top: 2px;
}

/* 区块卡片 */
.section-card {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-xl);
  padding: 16px;
}

.section-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 12px;
}

/* 趋势图 */
.chart-area {
  padding: 4px 0;
}

.chart-bars {
  display: flex;
  align-items: flex-end;
  gap: 2px;
  height: 100px;
  padding: 0 2px;
}

.bar-group {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  height: 100%;
}

.bar-wrapper {
  flex: 1;
  width: 100%;
  display: flex;
  align-items: flex-end;
  justify-content: center;
}

.bar {
  width: 100%;
  max-width: 14px;
  border-radius: 3px 3px 0 0;
  min-height: 2px;
  transition: height 0.3s;
}

.count-bar {
  background: var(--color-primary);
}

.bar-date {
  font-size: 10px;
  color: #bbb;
  margin-top: 3px;
}

.chart-legend {
  display: flex;
  justify-content: center;
  gap: 16px;
  margin-top: 8px;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: #999;
}

.legend-dot {
  width: 10px;
  height: 10px;
  border-radius: 2px;
}

.legend-dot.count {
  background: var(--color-primary);
}

/* 薄弱知识点 */
.weak-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.weak-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  background: #f8f9fa;
}

.weak-rank {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: #e4e7ed;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 600;
  color: #666;
  flex-shrink: 0;
}

.weak-item:nth-child(1) .weak-rank { background: #f56c6c; color: white; }
.weak-item:nth-child(2) .weak-rank { background: #e6a23c; color: white; }
.weak-item:nth-child(3) .weak-rank { background: var(--color-primary); color: white; }

.weak-info {
  flex: 1;
  min-width: 0;
}

.weak-name {
  font-size: 14px;
  font-weight: 600;
  color: #333;
}

.weak-meta {
  font-size: 11px;
  color: #999;
}

.weak-accuracy {
  font-size: 15px;
  font-weight: 700;
  color: #e6a23c;
}

.weak-accuracy.danger {
  color: #f56c6c;
}

.weak-detail {
  font-size: 11px;
  color: #bbb;
  min-width: 40px;
  text-align: right;
}

/* 掌握进度 */
.progress-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.progress-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.progress-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.progress-unit {
  font-size: 14px;
  font-weight: 600;
  color: #333;
}

.progress-count {
  font-size: 12px;
  color: #999;
}

.progress-bar-bg {
  height: 10px;
  background: #f0f0f0;
  border-radius: 5px;
  overflow: hidden;
  display: flex;
}

.progress-bar-seg {
  height: 100%;
  transition: width 0.3s;
}

.progress-bar-seg.mastered {
  background: #67c23a;
}

.progress-bar-seg.learning {
  background: #e6a23c;
}

.progress-legend {
  display: flex;
  gap: 12px;
}

.plg-item {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: #999;
}

.plg-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.plg-dot.mastered { background: #67c23a; }
.plg-dot.learning { background: #e6a23c; }
.plg-dot.unstarted { background: #e4e7ed; }

/* 空状态 */
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 40px 0;
}

.empty-icon-el {
  color: var(--color-primary);
}

.empty-text {
  font-size: 15px;
  color: var(--text-tertiary);
}

@media (max-width: 768px) {
  .overview-cards {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
