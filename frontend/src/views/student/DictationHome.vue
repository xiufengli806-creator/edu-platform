<template>
  <div class="dictation-home" v-loading="loading">
    <LearnHubHeader title="英语听写" description="听音写词，强化拼写与听力">
      <template #icon>
        <el-icon><Headset /></el-icon>
      </template>
    </LearnHubHeader>

    <!-- 统计概览 -->
    <div v-if="stats.total_sessions > 0" class="stats-bar">
      <div class="stat-item">
        <span class="stat-num">{{ stats.total_sessions }}</span>
        <span class="stat-label">总次数</span>
      </div>
      <div class="stat-item">
        <span class="stat-num accuracy">{{ stats.overall_accuracy }}%</span>
        <span class="stat-label">正确率</span>
      </div>
      <div class="stat-item">
        <span class="stat-num">{{ stats.total_items }}</span>
        <span class="stat-label">总词/句数</span>
      </div>
    </div>

    <!-- 模式选择 -->
    <div class="section">
      <h3 class="section-title">选择模式</h3>
      <div class="mode-cards">
        <button
          class="mode-card"
          :class="{ active: mode === 'word' }"
          @click="mode = 'word'"
        >
          <div class="mode-icon word-icon">📝</div>
          <div class="mode-info">
            <div class="mode-name">单词听写</div>
            <div class="mode-desc">播放单词发音，拼写单词</div>
          </div>
        </button>
        <button
          class="mode-card"
          :class="{ active: mode === 'sentence' }"
          @click="mode = 'sentence'"
        >
          <div class="mode-icon sentence-icon"></div>
          <div class="mode-info">
            <div class="mode-name">句子听写</div>
            <div class="mode-desc">播放句子发音，逐词拼写</div>
          </div>
        </button>
        <button class="mode-card" @click="router.push({ name: 'VideoDictation' })">
          <div class="mode-icon sentence-icon" aria-hidden="true">▶</div>
          <div class="mode-info">
            <div class="mode-name">视频听写</div>
            <div class="mode-desc">看动画，逐句听写对白</div>
          </div>
        </button>
      </div>
    </div>

    <!-- 题量选择 -->
    <div class="section">
      <h3 class="section-title">听写数量</h3>
      <div class="count-chips">
        <button
          v-for="n in [5, 10, 15, 20]"
          :key="n"
          class="count-chip"
          :class="{ active: itemCount === n }"
          @click="itemCount = n"
        >
          {{ n }} 个
        </button>
      </div>
    </div>

    <!-- 知识点选择 -->
    <div class="section">
      <h3 class="section-title">选择范围</h3>
      <div v-if="isMobile && levelGroups.length" class="range-filters">
        <el-select v-model="activeLevel" aria-label="选择年级">
          <el-option v-for="group in levelGroups" :key="group.level" :label="group.level_label" :value="group.level" />
        </el-select>
        <el-select v-model="activeUnit" aria-label="选择单元" placeholder="全部单元">
          <el-option label="全部单元" value="" />
          <el-option v-for="unit in units" :key="unit" :label="unit" :value="unit" />
        </el-select>
        <el-input v-model="keyword" placeholder="搜索知识点" aria-label="搜索听写范围" clearable />
        <el-checkbox v-model="onlySelected">只看已选（{{ selectedKpIds.length }}）</el-checkbox>
      </div>
      <div v-for="group in displayedGroups" :key="group.level" class="level-group">
        <div class="level-label">{{ group.level_label }}</div>
        <div class="kp-grid">
          <button
            v-for="kp in group.points"
            :key="kp.id"
            class="kp-card"
            :aria-pressed="selectedKpIds.includes(kp.id)"
            :class="{ selected: selectedKpIds.includes(kp.id) }"
            @click="toggleKp(kp.id)"
          >
            <div class="kp-name">{{ kp.name }}</div>
            <div class="kp-meta">
              <span class="kp-dimension">{{ kp.dimension_label }}</span>
              <span class="kp-count">{{ kp.item_count }} 项</span>
            </div>
          </button>
        </div>
      </div>
      <EmptyState v-if="isMobile && !loading && levelGroups.length && !filteredPoints.length" variant="search" title="没有匹配的范围" description="调整年级、单元或搜索条件试试" />
      <el-pagination v-if="isMobile && filteredPoints.length > 6" v-model:current-page="rangePage" :total="filteredPoints.length" :page-size="6" layout="prev, pager, next" />
      <div v-if="levelGroups.length === 0 && !loading" class="empty-hint">
        暂无可用知识点，请先完成知识点数据导入
      </div>
    </div>

    <!-- 已选提示 + 开始按钮 -->
    <div class="action-area">
      <div v-if="selectedKpIds.length > 0" class="selected-info">
        已选 <b>{{ selectedKpIds.length }}</b> 个知识点
      </div>
      <button
        class="start-btn"
        :disabled="selectedKpIds.length === 0 || starting"
        @click="startDictation"
      >
        {{ starting ? '准备中...' : '开始听写' }}
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Headset } from '@element-plus/icons-vue'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import { useDevice } from '@/composables/useDevice'
import {
  getDictationKnowledgePoints,
  getDictationStats,
  createDictationSession,
  type DictationLevelGroup,
  type DictationStats,
} from '@/api/dictation'

const router = useRouter()
const loading = ref(true)
const starting = ref(false)
const mode = ref<'word' | 'sentence'>('word')
const itemCount = ref(10)
const selectedKpIds = ref<string[]>([])
const levelGroups = ref<DictationLevelGroup[]>([])
const { isMobile } = useDevice()
const activeLevel = ref('')
const activeUnit = ref('')
const keyword = ref('')
const onlySelected = ref(false)
const rangePage = ref(1)
const currentGroup = computed(() => levelGroups.value.find(g => g.level === activeLevel.value) || levelGroups.value[0])
const units = computed(() => [...new Set((currentGroup.value?.points || []).map(p => p.unit).filter((u): u is string => !!u))])
const filteredPoints = computed(() => {
  // 已选回看跨年级展示，避免用户以为其他年级的选择丢失。
  const points = onlySelected.value ? levelGroups.value.flatMap(g => g.points).filter(p => selectedKpIds.value.includes(p.id)) : currentGroup.value?.points || []
  return points.filter(p => (!activeUnit.value || onlySelected.value || p.unit === activeUnit.value) && p.name.toLowerCase().includes(keyword.value.trim().toLowerCase()))
})
const displayedGroups = computed(() => !isMobile.value ? levelGroups.value : currentGroup.value ? [{ ...currentGroup.value, level_label: onlySelected.value ? '已选范围' : currentGroup.value.level_label, points: filteredPoints.value.slice((rangePage.value - 1) * 6, rangePage.value * 6) }] : [])
watch(activeLevel, () => { activeUnit.value = ''; rangePage.value = 1 })
watch([activeUnit, keyword, onlySelected], () => { rangePage.value = 1 })
watch(() => filteredPoints.value.length, total => { rangePage.value = Math.min(rangePage.value, Math.max(1, Math.ceil(total / 6))) })
const stats = ref<DictationStats>({
  total_sessions: 0,
  total_items: 0,
  total_correct: 0,
  overall_accuracy: 0,
  word_stats: { sessions: 0, items: 0, correct: 0, accuracy: 0 },
  sentence_stats: { sessions: 0, items: 0, correct: 0, accuracy: 0 },
  recent_sessions: [],
})

function toggleKp(id: string) {
  const idx = selectedKpIds.value.indexOf(id)
  if (idx >= 0) {
    selectedKpIds.value.splice(idx, 1)
  } else {
    selectedKpIds.value.push(id)
  }
}

async function startDictation() {
  if (selectedKpIds.value.length === 0) return
  starting.value = true
  try {
    const result = await createDictationSession(selectedKpIds.value, mode.value, itemCount.value)
    router.push({
      path: '/student/english/dictation/practice',
      query: { sessionId: result.session_id },
    })
  } catch (err) {
    console.error('创建听写会话失败:', err)
  } finally {
    starting.value = false
  }
}

onMounted(async () => {
  loading.value = true
  try {
    const [kpRes, statsRes] = await Promise.all([
      getDictationKnowledgePoints(),
      getDictationStats().catch(() => null),
    ])
    levelGroups.value = kpRes.levels
    activeLevel.value = kpRes.levels[0]?.level || ''
    if (statsRes) stats.value = statsRes
  } catch (err) {
    console.error('加载听写数据失败:', err)
  }
  loading.value = false
})
</script>

<style scoped>
.range-filters { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.range-filters :deep(.el-input) { grid-column: 1 / -1; }
.range-filters :deep(.el-select) { min-width: 0; }
.dictation-home {
  max-width: 680px;
  margin: 0 auto;
  padding: 4px 0 24px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

/* 统计栏 */
.stats-bar {
  display: flex;
  gap: 12px;
  padding: 14px 16px;
  border-radius: var(--radius-xl);
  background: var(--bg-primary);
  box-shadow: var(--shadow-sm);
}

.stat-item {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.stat-num {
  font-size: 22px;
  font-weight: 700;
  color: var(--color-primary);
}

.stat-num.accuracy {
  color: var(--color-success);
}

.stat-label {
  font-size: 12px;
  color: var(--text-tertiary);
}

/* 分区 */
.section {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.section-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  margin: 0;
  padding-left: 4px;
}

/* 模式卡片 */
.mode-cards {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.mode-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px;
  border-radius: var(--radius-xl);
  border: 2px solid var(--border-light);
  background: var(--bg-primary);
  cursor: pointer;
  text-align: left;
  font: inherit;
  color: inherit;
  transition: all 0.2s;
}

.mode-card:hover {
  border-color: color-mix(in srgb, var(--color-primary) 40%, var(--border-light));
}

.mode-card.active {
  border-color: var(--color-primary);
  background: color-mix(in srgb, var(--color-primary) 8%, var(--bg-primary));
}

.mode-icon {
  width: 48px;
  height: 48px;
  border-radius: var(--radius-full);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
  flex-shrink: 0;
}

.word-icon {
  background: color-mix(in srgb, var(--color-primary) 15%, transparent);
}

.sentence-icon {
  background: color-mix(in srgb, var(--color-accent) 15%, transparent);
}

.mode-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
}

.mode-desc {
  font-size: 12px;
  color: var(--text-tertiary);
  margin-top: 2px;
}

/* 数量选择 */
.count-chips {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.count-chip {
  display: inline-flex;
  align-items: center;
  min-height: var(--touch-target);
  padding: 0 20px;
  border-radius: var(--radius-full);
  border: 1.5px solid var(--border-light);
  background: var(--bg-primary);
  font-size: 14px;
  font-weight: 500;
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.2s;
}

.count-chip:hover {
  border-color: var(--color-primary);
}

.count-chip.active {
  border-color: var(--color-primary);
  background: var(--color-primary);
  color: #fff;
}

/* 知识点网格 */
.level-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.level-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-secondary);
  padding-left: 4px;
}

.kp-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.kp-card {
  padding: 12px;
  border-radius: var(--radius-lg);
  border: 1.5px solid var(--border-light);
  background: var(--bg-primary);
  cursor: pointer;
  text-align: left;
  font: inherit;
  color: inherit;
  transition: all 0.2s;
}

.kp-card:hover {
  border-color: color-mix(in srgb, var(--color-primary) 30%, var(--border-light));
}

.kp-card.selected {
  border-color: var(--color-primary);
  background: color-mix(in srgb, var(--color-primary) 10%, var(--bg-primary));
}

.kp-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.kp-meta {
  display: flex;
  gap: 8px;
  margin-top: 4px;
}

.kp-dimension {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: var(--radius-sm);
  background: color-mix(in srgb, var(--color-info) 12%, transparent);
  color: var(--color-info);
}

.kp-count {
  font-size: 11px;
  color: var(--text-tertiary);
}

.empty-hint {
  text-align: center;
  padding: 24px;
  color: var(--text-tertiary);
  font-size: 14px;
}

/* 操作区 */
.action-area {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding-top: 8px;
}

.selected-info {
  font-size: 14px;
  color: var(--text-secondary);
}

.selected-info b {
  color: var(--color-primary);
}

.start-btn {
  width: 100%;
  max-width: 320px;
  padding: 14px 32px;
  border-radius: var(--radius-full);
  border: none;
  background: linear-gradient(135deg, var(--color-primary), var(--color-accent));
  color: #fff;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  transition: opacity 0.2s, transform 0.1s;
}

.start-btn:hover:not(:disabled) {
  opacity: 0.9;
  transform: translateY(-1px);
}

.start-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

@media (max-width: 480px) {
  .mode-cards,
  .kp-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .mode-card { padding: 12px; gap: 8px; }
  .mode-icon { width: 32px; height: 32px; font-size: 18px; }
  .mode-name { font-size: 13px; }
  .mode-desc { display: none; }
  .kp-card { min-width: 0; min-height: 78px; padding: 10px; }
  .kp-name { white-space: normal; overflow-wrap: anywhere; line-height: 1.5; }
  .kp-meta { flex-wrap: wrap; gap: 4px; }
  .action-area { position: sticky; bottom: -18px; padding: 12px 0; background: var(--bg-page); border-top: 1px solid var(--border-light); z-index: 2; }
  .start-btn { border-radius: 12px; background: var(--color-primary); min-height: 44px; }
}
</style>
