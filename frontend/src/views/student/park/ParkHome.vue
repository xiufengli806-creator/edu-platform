<template>
  <div class="park-home" data-subject="knowledge">
    <LearningHero
      title="知识乐园"
      subtitle="探索地图"
      description="先学习，再做题，然后去闯关"
      watermark="🗺️"
      pattern="waypoint"
    >
      <template #icon>
        <el-icon><Flag /></el-icon>
      </template>
    </LearningHero>

    <div v-if="loading" class="loading-wrap">
      <el-skeleton :rows="3" animated />
    </div>

    <template v-else>
      <!-- 状态条（P1-2）：与英语/识字/数学乐园同构，汇总探索进度 -->
      <StatStrip
        :items="[
          { value: parks.length, label: '已开放乐园', tone: 'base' },
          { value: totals.learned + '/' + totals.units, label: '已学单元', tone: 'success' },
          { value: totals.passed + '/' + totals.levels, label: '闯关通过', tone: 'info' },
          { value: totals.stars, label: '收集星星', tone: 'warning' },
        ]"
      />

      <!-- 章节地图片段：列表包一层探索地图场景面，卡片保留清楚的进度轨迹 -->
      <SceneSurface pattern="waypoint" :pattern-opacity="0.05" :mist="false" pad="12px">
        <div class="park-list">
          <button
            v-for="park in parks"
            :key="park.id"
            type="button"
            class="park-card"
            @click="router.push(`/student/park/${park.code}`)"
          >
            <div class="park-icon" :class="`park-icon--${toneOf(park.code)}`">
              <el-icon :size="22"><component :is="iconOf(park.code)" /></el-icon>
            </div>
            <div class="park-info">
              <div class="park-name">{{ park.name }}</div>
              <div class="park-desc">{{ park.description }}</div>
              <div class="park-stats">
                <span class="stat">已学 {{ park.learned_count }}/{{ park.unit_count }}</span>
                <span class="stat">闯关 {{ park.passed_levels }}/{{ park.level_count }}</span>
                <span class="stat star">星 {{ park.total_stars }}</span>
              </div>
              <ProgressPath class="park-progress" :percent="progressOf(park)" :show-bar="true" />
            </div>
            <el-icon class="park-arrow"><ArrowRight /></el-icon>
          </button>
        </div>
      </SceneSurface>

      <el-empty v-if="!parks.length" description="乐园还在建设中，敬请期待" />
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, type Component } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Flag, ArrowRight, Reading, EditPen, Compass, Collection, TrendCharts,
} from '@element-plus/icons-vue'
import { parkApi, ParkDomainItem } from '@/api/park'
import LearningHero from '@/components/common/LearningHero.vue'
import SceneSurface from '@/components/common/SceneSurface.vue'
import StatStrip from '@/components/common/StatStrip.vue'
import ProgressPath from '@/components/common/ProgressPath.vue'

const router = useRouter()
const parks = ref<ParkDomainItem[]>([])
const loading = ref(true)

// 乐园汇总指标（供 StatStrip）
const totals = computed(() => {
  const sum = (pick: (p: ParkDomainItem) => number) => parks.value.reduce((acc, p) => acc + (pick(p) || 0), 0)
  return {
    learned: sum((p) => p.learned_count),
    units: sum((p) => p.unit_count),
    passed: sum((p) => p.passed_levels),
    levels: sum((p) => p.level_count),
    stars: sum((p) => p.total_stars),
  }
})

const iconMap: Record<string, Component> = {
  chinese: Reading,
  english: EditPen,
  math: TrendCharts,
  science: Compass,
}

function iconOf(code: string): Component {
  const key = Object.keys(iconMap).find((k) => code.toLowerCase().includes(k))
  return key ? iconMap[key] : Collection
}

function toneOf(code: string): string {
  const lower = code.toLowerCase()
  if (lower.includes('english')) return 'info'
  if (lower.includes('math')) return 'warning'
  if (lower.includes('science')) return 'success'
  return 'primary'
}

function progressOf(park: ParkDomainItem): number {
  if (!park.unit_count) return 0
  return Math.round((park.learned_count / park.unit_count) * 100)
}

async function load() {
  loading.value = true
  try {
    parks.value = await parkApi.getParks()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '加载乐园失败')
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.park-home {
  display: flex;
  flex-direction: column;
  gap: 12px;
  max-width: 720px;
  margin: 0 auto;
}

.loading-wrap {
  padding: 16px;
}

.park-card {
  display: flex;
  align-items: center;
  gap: 14px;
  width: 100%;
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-xl);
  padding: 16px;
  box-shadow: var(--shadow-sm);
  cursor: pointer;
  text-align: left;
  font: inherit;
  color: inherit;
  transition: border-color var(--transition-fast), transform var(--transition-fast);
}

.park-card:hover {
  border-color: color-mix(in srgb, var(--color-primary) 35%, var(--border-base));
}

.park-card:active {
  transform: scale(0.99);
}

.park-icon {
  width: 48px;
  height: 48px;
  border-radius: var(--radius-md);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  color: var(--text-inverse);
  background: var(--color-primary);
}

.park-icon--info { background: var(--color-info); }
.park-icon--warning { background: var(--color-warning); }
.park-icon--success { background: var(--color-success); }
.park-icon--primary { background: var(--color-primary); }

.park-info {
  flex: 1;
  min-width: 0;
}

.park-name {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-primary);
}

.park-desc {
  margin-top: 4px;
  font-size: 12px;
  color: var(--text-tertiary);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.park-stats {
  margin-top: 8px;
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 12px;
  color: var(--text-secondary);
}

.park-stats .star {
  color: var(--color-warning);
  font-weight: 700;
}

.park-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.park-progress {
  margin-top: 10px;
}

.park-arrow {
  color: var(--text-tertiary);
  flex-shrink: 0;
}
</style>
