<template>
  <div class="park-domain">
    <div class="domain-header">
      <div class="header-main">
        <div class="domain-icon" :class="`tone--${toneOf(code)}`">
          <el-icon :size="20"><component :is="iconOf(code)" /></el-icon>
        </div>
        <div class="header-title">{{ domain?.name || '知识乐园' }}</div>
      </div>
      <div class="header-stars">星 {{ totalStars }}</div>
    </div>

    <div v-if="loading" class="loading-wrap">
      <el-skeleton :rows="4" animated />
    </div>

    <template v-else>
      <section class="section">
        <div class="section-title">学习地图</div>
        <div class="section-sub">先学习内容，再做练习题</div>

        <div v-for="group in groupedUnits" :key="group.name" class="unit-group">
          <div class="group-label">{{ group.name }}</div>
          <button
            v-for="unit in group.units"
            :key="unit.id"
            type="button"
            class="unit-item"
            @click="router.push(`/student/park/unit/${unit.id}`)"
          >
            <div class="unit-status" :class="{ done: unit.finished, quiz: unit.quiz_done }">
              {{ unit.finished ? (unit.quiz_done ? '✓' : '学') : '' }}
            </div>
            <div class="unit-body">
              <div class="unit-title">{{ unit.title }}</div>
              <div class="unit-sub" v-if="unit.subtitle">{{ unit.subtitle }}</div>
            </div>
            <div class="unit-extra">
              <span v-if="unit.quiz_done" class="quiz-tag">练过</span>
              <el-icon class="unit-arrow"><ArrowRight /></el-icon>
            </div>
          </button>
        </div>

        <el-empty v-if="!units.length" description="内容整理中" />
      </section>

      <section class="section">
        <div class="section-title">闯关主线</div>
        <div class="section-sub">答对 {{ Math.round((levels[0]?.pass_rate || 0.6) * 100) }}% 以上即可过关</div>

        <button
          v-for="(level, idx) in levels"
          :key="level.id"
          type="button"
          class="level-item"
          :class="{ locked: !level.unlocked }"
          @click="onLevelClick(level)"
        >
          <div class="level-no" :class="{ passed: level.passed, locked: !level.unlocked }">
            {{ level.passed ? '✓' : level.unlocked ? idx + 1 : '锁' }}
          </div>
          <div class="level-body">
            <div class="level-title">第{{ idx + 1 }}关 · {{ level.title }}</div>
            <div class="level-sub">
              {{ level.question_count }}题
              <template v-if="level.unit_titles.length"> · {{ level.unit_titles.join('、') }}</template>
            </div>
          </div>
          <div class="level-stars">
            <span v-for="s in 3" :key="s" class="star" :class="{ on: s <= level.best_stars }">★</span>
          </div>
        </button>

        <el-empty v-if="!levels.length" description="闯关主线设计中" />
      </section>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, type Component } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  ArrowRight, Reading, EditPen, Compass, Collection, TrendCharts,
} from '@element-plus/icons-vue'
import { parkApi, ParkUnitListItem, ParkLevelItem, ParkDomainItem } from '@/api/park'
import { playClickSound } from '@/utils/soundEffects'
import { registerPageBack, unregisterPageBack } from '@/composables/usePageBack'

const router = useRouter()
const route = useRoute()
const code = route.params.code as string

const domain = ref<ParkDomainItem | null>(null)
const units = ref<ParkUnitListItem[]>([])
const levels = ref<ParkLevelItem[]>([])
const loading = ref(true)

const totalStars = computed(() => levels.value.reduce((sum, l) => sum + l.best_stars, 0))

const iconMap: Record<string, Component> = {
  chinese: Reading,
  english: EditPen,
  math: TrendCharts,
  science: Compass,
}

function iconOf(c: string): Component {
  const key = Object.keys(iconMap).find((k) => c.toLowerCase().includes(k))
  return key ? iconMap[key] : Collection
}

function toneOf(c: string): string {
  const lower = c.toLowerCase()
  if (lower.includes('english')) return 'info'
  if (lower.includes('math')) return 'warning'
  if (lower.includes('science')) return 'success'
  return 'primary'
}

const groupedUnits = computed(() => {
  const map = new Map<string, ParkUnitListItem[]>()
  for (const u of units.value) {
    const key = u.group_name || '默认分组'
    if (!map.has(key)) map.set(key, [])
    map.get(key)!.push(u)
  }
  return Array.from(map.entries()).map(([name, list]) => ({ name, units: list }))
})

function onLevelClick(level: ParkLevelItem) {
  playClickSound()
  if (!level.unlocked) {
    ElMessage.warning('先通过上一关再挑战！')
    return
  }
  router.push({
    path: `/student/park/level/${level.id}`,
    query: { pass_rate: level.pass_rate, from: code },
  })
}

async function load() {
  loading.value = true
  try {
    const [unitData, levelData] = await Promise.all([
      parkApi.getUnits(code),
      parkApi.getLevels(code),
    ])
    domain.value = unitData.domain
    units.value = unitData.units
    levels.value = levelData.levels
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '加载失败')
  } finally {
    loading.value = false
  }
}

/** 逐级后退：学科地图 → 乐园学科列表（顶栏返回与安卓物理键共用） */
function handleBack(): boolean {
  router.push('/student/park')
  return true
}

onMounted(() => {
  registerPageBack(handleBack)
  load()
})
onUnmounted(() => unregisterPageBack(handleBack))
</script>

<style scoped>
.park-domain {
  display: flex;
  flex-direction: column;
  gap: 14px;
  max-width: 720px;
  margin: 0 auto;
  padding-bottom: 24px;
}

.domain-header {
  display: flex;
  align-items: center;
  gap: 10px;
}

.header-main {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.domain-icon {
  width: 40px;
  height: 40px;
  border-radius: var(--radius-md);
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-inverse);
  background: var(--color-primary);
  flex-shrink: 0;
}
.tone--info { background: var(--color-info); }
.tone--warning { background: var(--color-warning); }
.tone--success { background: var(--color-success); }
.tone--primary { background: var(--color-primary); }

.header-title {
  font-family: var(--font-family-display);
  font-size: 18px;
  font-weight: 700;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.header-stars {
  color: var(--color-warning);
  font-weight: 700;
  font-size: 14px;
  flex-shrink: 0;
}

.section {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-xl);
  padding: 16px;
}

.section-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-primary);
}

.section-sub {
  margin-top: 2px;
  font-size: 12px;
  color: var(--text-tertiary);
  margin-bottom: 10px;
}

.unit-group {
  margin-bottom: 12px;
}

.group-label {
  font-size: 13px;
  font-weight: 700;
  color: var(--color-accent);
  margin: 8px 0 6px;
}

.unit-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 10px 8px;
  border: none;
  border-bottom: 1px dashed var(--border-light);
  background: transparent;
  cursor: pointer;
  text-align: left;
  font: inherit;
  color: inherit;
}

.unit-item:active {
  background: var(--bg-muted);
}

.unit-status {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  border: 2px solid var(--border-base);
  color: var(--text-inverse);
  font-size: 13px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.unit-status.done {
  background: var(--color-success);
  border-color: var(--color-success);
}

.unit-status.quiz {
  background: var(--color-primary);
  border-color: var(--color-primary);
}

.unit-body {
  flex: 1;
  min-width: 0;
}

.unit-title {
  font-size: 15px;
  color: var(--text-primary);
}

.unit-sub {
  font-size: 12px;
  color: var(--text-tertiary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.unit-extra {
  display: flex;
  align-items: center;
  gap: 6px;
}

.quiz-tag {
  font-size: 11px;
  color: var(--color-primary);
  background: color-mix(in srgb, var(--color-primary) 12%, transparent);
  border-radius: var(--radius-full);
  padding: 1px 6px;
}

.unit-arrow {
  color: var(--text-tertiary);
}

.level-item {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 12px 8px;
  border: none;
  border-bottom: 1px dashed var(--border-light);
  background: transparent;
  cursor: pointer;
  text-align: left;
  font: inherit;
  color: inherit;
}

.level-item.locked {
  opacity: 0.55;
  cursor: not-allowed;
}

.level-no {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: var(--color-primary);
  color: var(--text-inverse);
  font-size: 15px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.level-no.passed {
  background: var(--color-success);
}

.level-no.locked {
  background: var(--text-tertiary);
}

.level-body {
  flex: 1;
  min-width: 0;
}

.level-title {
  font-size: 15px;
  color: var(--text-primary);
}

.level-sub {
  font-size: 12px;
  color: var(--text-tertiary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.level-stars {
  display: flex;
  gap: 2px;
  flex-shrink: 0;
}

.level-stars .star {
  color: var(--border-base);
  font-size: 18px;
}

.level-stars .star.on {
  color: var(--color-warning);
}

.loading-wrap {
  padding: 16px;
}
</style>
