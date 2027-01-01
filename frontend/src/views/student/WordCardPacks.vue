<template>
  <div class="wordcard-packs" v-loading="loading">
    <div class="hub-top">
      <LearnHubHeader title="交互词卡" description="按单元学习，今日待复习优先">
        <template #icon>
          <el-icon><Collection /></el-icon>
        </template>
      </LearnHubHeader>
      <el-button @click="router.push('/student/english')">返回英语乐园</el-button>
    </div>

    <button
      v-if="today && today.due_count > 0"
      type="button"
      class="today-card"
      @click="startReview"
    >
      <div class="today-icon">
        <el-icon><AlarmClock /></el-icon>
      </div>
      <div class="today-body">
        <div class="today-title">今日待复习 {{ today.due_count }} 张卡</div>
        <div class="today-words">{{ today.sample_words.join('、') }}<span v-if="today.due_count > today.sample_words.length"> 等</span></div>
      </div>
      <el-button type="warning" round @click.stop="startReview">开始复习</el-button>
    </button>

    <div class="pack-tools">
      <el-input
        v-model="keyword"
        placeholder="搜索单元或单词"
        clearable
        :prefix-icon="Search"
        aria-label="搜索单元或单词"
      />
      <div class="unit-chips" role="tablist" aria-label="按单元筛选">
        <button
          type="button"
          class="unit-chip"
          :class="{ active: activeUnit === '' }"
          role="tab"
          :aria-selected="activeUnit === ''"
          @click="activeUnit = ''"
        >全部 {{ units.length }}</button>
        <button
          type="button"
          v-for="unit in units"
          :key="unit.unit"
          class="unit-chip"
          :class="{ active: activeUnit === unit.unit }"
          role="tab"
          :aria-selected="activeUnit === unit.unit"
          @click="activeUnit = activeUnit === unit.unit ? '' : unit.unit"
        >{{ unit.unit }}</button>
      </div>
    </div>

    <div v-for="unit in visibleUnits" :key="unit.unit" class="unit-section">
      <button
        type="button"
        class="unit-title"
        :aria-expanded="isExpanded(unit.unit)"
        @click="toggleUnit(unit.unit)"
      >
        <span>{{ unit.unit }}</span>
        <small>{{ packsLearned(unit.packs) }}/{{ packsTotal(unit.packs) }} 张已学</small>
        <i :class="{ folded: !isExpanded(unit.unit) }" aria-hidden="true">▾</i>
      </button>
      <div v-show="isExpanded(unit.unit)" class="pack-grid">
        <button
          type="button"
          v-for="pack in unit.packs"
          :key="pack.knowledge_point_id"
          class="pack-card"
          @click="startLearn(pack)"
        >
          <div class="pack-progress-ring" :style="ringStyle(pack)">
            <span class="ring-text">{{ pack.learned }}/{{ pack.total }}</span>
          </div>
          <div class="pack-info">
            <div class="pack-name">{{ shortName(pack.name) }}</div>
            <div class="pack-words">{{ pack.sample_words.join(' · ') }}</div>
            <el-tag v-if="pack.due > 0" type="warning" size="small">{{ pack.due }}张待复习</el-tag>
            <el-tag v-else-if="pack.learned >= pack.total" type="success" size="small">已学完一遍</el-tag>
          </div>
        </button>
      </div>
    </div>

    <el-empty v-if="!loading && units.length === 0" description="暂无词卡内容" />
    <el-empty v-else-if="!loading && visibleUnits.length === 0" description="没有匹配的词卡，换个关键词试试" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Collection, AlarmClock, Search } from '@element-plus/icons-vue'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'
import { getWordCardPacks, getTodayOverview } from '@/api/wordcards'
import type { PackUnit, TodayOverview, WordCardPack } from '@/api/wordcards'

const router = useRouter()
const loading = ref(false)
const units = ref<PackUnit[]>([])
const today = ref<TodayOverview | null>(null)
/* 审计 F13：12k px 的长页靠搜索 + 单元筛选 + 单元折叠来快速定位，而不是删内容 */
const keyword = ref('')
const activeUnit = ref('')
const expandedUnits = ref<Set<string>>(new Set())

const visibleUnits = computed(() => {
  const key = keyword.value.trim().toLowerCase()
  return units.value
    .filter(unit => !activeUnit.value || unit.unit === activeUnit.value)
    .map(unit => ({
      unit: unit.unit,
      packs: key
        ? unit.packs.filter(pack =>
            `${pack.name} ${pack.sample_words.join(' ')}`.toLowerCase().includes(key),
          )
        : unit.packs,
    }))
    .filter(unit => unit.packs.length > 0)
})

function isExpanded(unit: string) {
  return expandedUnits.value.has(unit)
}

function toggleUnit(unit: string) {
  const next = new Set(expandedUnits.value)
  if (next.has(unit)) next.delete(unit)
  else next.add(unit)
  expandedUnits.value = next
}

function packsLearned(packs: WordCardPack[]) {
  return packs.reduce((sum, pack) => sum + pack.learned, 0)
}

function packsTotal(packs: WordCardPack[]) {
  return packs.reduce((sum, pack) => sum + pack.total, 0)
}

function shortName(name: string) {
  return name.replace(/^U\d+·/, '')
}

function ringStyle(pack: WordCardPack) {
  const percent = pack.total > 0 ? Math.round((pack.learned / pack.total) * 100) : 0
  return {
    background: `conic-gradient(var(--el-color-success) ${percent}%, var(--border-light) ${percent}%)`,
  }
}

function startLearn(pack: WordCardPack) {
  router.push({ path: '/student/english/wordcards/study', query: { kp: pack.knowledge_point_id, mode: 'learn' } })
}

function startReview() {
  router.push({ path: '/student/english/wordcards/study', query: { mode: 'review' } })
}

onMounted(async () => {
  loading.value = true
  try {
    const [packs, overview] = await Promise.all([getWordCardPacks(), getTodayOverview()])
    units.value = packs.units
    today.value = overview
    /* 默认只展开第一个单元，其余收成标题行，避免一进来就是十几屏 */
    expandedUnits.value = new Set(units.value.length ? [units.value[0].unit] : [])
  } catch (error) {
    console.error('Failed to load word card packs:', error)
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.wordcard-packs {
  max-width: 800px;
  margin: 0 auto;
}

.hub-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}

.hub-top :deep(.learn-hub-header) {
  flex: 1;
  margin-bottom: 0;
}

.today-card {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  text-align: left;
  background: color-mix(in srgb, var(--el-color-warning) 14%, var(--bg-primary));
  border-radius: var(--radius-lg);
  padding: 14px 16px;
  margin-bottom: 18px;
  cursor: pointer;
  border: 1px solid color-mix(in srgb, var(--el-color-warning) 35%, var(--border-light));
  font: inherit;
  color: inherit;
}

.today-icon {
  width: 44px;
  height: 44px;
  border-radius: var(--radius-md);
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--el-color-warning);
  color: var(--text-inverse);
  flex-shrink: 0;
}

.today-icon :deep(svg) {
  width: 22px;
  height: 22px;
}

.today-body {
  flex: 1;
  min-width: 0;
}

.today-title {
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary);
}

.today-words {
  font-size: 13px;
  color: var(--text-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pack-tools {
  display: grid;
  gap: 10px;
  margin-bottom: 16px;
}

.unit-chips {
  display: flex;
  gap: 8px;
  overflow-x: auto;
  padding-bottom: 2px;
  scrollbar-width: none;
}

.unit-chips::-webkit-scrollbar {
  display: none;
}

.unit-chip {
  flex-shrink: 0;
  min-height: var(--touch-target);
  padding: 0 14px;
  border-radius: 999px;
  border: 1px solid var(--border-light);
  background: var(--bg-primary);
  color: var(--text-secondary);
  font: inherit;
  font-size: 13px;
  cursor: pointer;
  transition: all var(--transition-fast);
}

.unit-chip.active {
  border-color: var(--color-primary);
  background: var(--color-primary);
  color: var(--text-inverse);
  font-weight: 600;
}

.unit-section {
  margin-bottom: 12px;
}

/* 单元标题兼折叠开关（审计 F13） */
.unit-title {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  min-height: var(--touch-target);
  padding: 0 4px;
  border: 0;
  background: transparent;
  font: inherit;
  font-size: 15px;
  font-weight: 600;
  color: var(--text-secondary);
  text-align: left;
  cursor: pointer;
}

.unit-title small {
  margin-left: auto;
  font-size: 12px;
  font-weight: 400;
  color: var(--text-tertiary);
}

.unit-title i {
  font-style: normal;
  color: var(--text-tertiary);
  transition: transform var(--transition-fast);
}

.unit-title i.folded {
  transform: rotate(-90deg);
}

.pack-grid {
  display: grid;
  /* minmax(0,…) 而不是 minmax(320px,…)：轨道不再被卡内容顶宽，长句不会撑出屏幕（审计 F10） */
  grid-template-columns: repeat(auto-fill, minmax(min(320px, 100%), 1fr));
  gap: 12px;
}

.pack-card {
  display: flex;
  align-items: center;
  gap: 14px;
  min-width: 0;
  width: 100%;
  overflow: hidden;
  background: var(--bg-primary);
  border-radius: var(--radius-lg);
  padding: 14px;
  cursor: pointer;
  border: 1px solid var(--border-light);
  box-shadow: var(--shadow-sm);
  transition: border-color var(--transition-fast), transform var(--transition-fast);
  font: inherit;
  color: inherit;
  text-align: left;
}

.pack-card:hover {
  transform: translateY(-2px);
  border-color: var(--color-primary);
}

.pack-progress-ring {
  width: 54px;
  height: 54px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.ring-text {
  width: 42px;
  height: 42px;
  border-radius: 50%;
  background: var(--bg-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  color: var(--text-secondary);
  font-weight: 600;
}

.pack-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
  align-items: flex-start;
}

.pack-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pack-words {
  font-size: 12px;
  color: var(--text-tertiary);
  max-width: 100%;
  /* 长短语折行显示两行，超出省略；nowrap 会把整句算进最小宽度，卡片因此被顶宽 */
  white-space: normal;
  word-break: break-word;
  overflow: hidden;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

@media (max-width: 768px) {
  .hub-top {
    flex-direction: column;
  }

  .pack-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
