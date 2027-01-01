<template>
  <div class="practice-select" v-loading="loading">

    <LearnHubHeader title="每日精练" description="选择知识点，开始今日练习">
      <template #icon>
        <el-icon><Aim /></el-icon>
      </template>
    </LearnHubHeader>

    <!-- Tab 切换 -->
    <div class="select-card">
      <el-tabs v-model="activeTab" @tab-change="onTabChange">
        <!-- 推荐练习 Tab -->
        <el-tab-pane name="recommend">
          <template #label>
            <span class="tab-label">
              <el-icon><Star /></el-icon>
              推荐练习
            </span>
          </template>

          <div v-if="recommendedKps.length > 0" class="recommend-section">
            <div class="recommend-hint">
              根据你的练习记录，推荐练习以下知识点（可取消勾选）：
            </div>
            <div class="recommend-list">
              <div
                v-for="kp in recommendedKps"
                :key="kp.id"
                class="recommend-item"
                :class="{ selected: selectedKpIds.includes(kp.id) }"
                @click="toggleKp(kp.id)"
              >
                <div class="recommend-check">
                  <el-icon v-if="selectedKpIds.includes(kp.id)" color="var(--color-primary)"><CircleCheckFilled /></el-icon>
                  <el-icon v-else color="#ddd"><CirclePlus /></el-icon>
                </div>
                <div class="recommend-info">
                  <div class="recommend-name">{{ kp.name }}</div>
                  <div class="recommend-meta">
                    <span>{{ kp.dimension_label }}</span>
                    <span v-if="kp.unit"> · {{ kp.unit }}</span>
                  </div>
                </div>
                <el-tag
                  v-if="kp.status_label"
                  :type="kp.status === 'false_mastery' ? 'warning' : 'info'"
                  size="small"
                  effect="dark"
                >
                  {{ kp.status_label }}
                </el-tag>
              </div>
            </div>

            <!-- 补充：自己添加更多 -->
            <div class="recommend-add">
              <el-button text type="primary" size="small" @click="activeTab = 'manual'">
                + 再选几个其他知识点
              </el-button>
            </div>
          </div>

          <div v-else class="empty-recommend">
            <el-icon class="empty-icon-el" :size="36"><Document /></el-icon>
            <div class="empty-text">还没有练习记录</div>
            <div class="empty-tip">切换到「自己选」开始第一次练习吧</div>
            <el-button type="primary" @click="activeTab = 'manual'">去选择</el-button>
          </div>
        </el-tab-pane>

        <!-- 自己选 Tab -->
        <el-tab-pane name="manual">
          <template #label>
            <span class="tab-label">
              <el-icon><Aim /></el-icon>
              自己选
            </span>
          </template>

          <div class="manual-section">
            <div class="manual-hint">先选年级，再按单元浏览，最多选 3 个知识点</div>

            <el-tabs v-model="activeLevel" type="border-card" class="dimension-tabs">
              <el-tab-pane
                v-for="group in overview?.knowledge_points || []"
                :key="group.level"
                :label="group.level_label"
                :name="group.level"
              >
                <div class="unit-filter" v-if="unitsOf(group).length > 1">
                  <el-select v-model="selectedUnit" placeholder="全部单元" clearable size="small" style="width: 130px">
                    <el-option v-for="u in unitsOf(group)" :key="u" :label="u" :value="u" />
                  </el-select>
                </div>
                <div class="kp-grid">
                  <div
                    v-for="kp in filteredPoints(group)"
                    :key="kp.id"
                    class="kp-chip"
                    :class="{ selected: selectedKpIds.includes(kp.id) }"
                    @click="toggleKp(kp.id)"
                  >
                    {{ kp.name }}
                    <span v-if="kp.dimension_label" class="kp-dim-tag">{{ kp.dimension_label }}</span>
                  </div>
                </div>
                <div v-if="filteredPoints(group).length === 0" class="kp-empty">
                  该分类下暂无可练知识点
                </div>
              </el-tab-pane>
            </el-tabs>
          </div>
        </el-tab-pane>
      </el-tabs>

      <!-- 底部操作栏 -->
      <div class="start-bar">
        <div class="start-info">
          已选 <strong>{{ selectedKpIds.length }}</strong> 个知识点
          <span v-if="selectedKpIds.length > 0" class="start-detail">
            （{{ selectedKpNames }}）
          </span>
        </div>
        <el-select v-model="questionCount" size="small" style="width: 80px">
          <el-option label="3题" :value="3" />
          <el-option label="5题" :value="5" />
          <el-option label="8题" :value="8" />
        </el-select>
        <el-button
          type="primary"
          :disabled="selectedKpIds.length === 0"
          @click="showConfirmDialog = true"
        >
          <el-icon><MagicStick /></el-icon>
          开始练习
        </el-button>
      </div>
    </div>

    <!-- 抽题等待遮罩（题目仅从已审核题库抽取） -->
    <el-dialog v-model="creating" :show-close="false" :close-on-click-modal="false" width="300px" align-center>
      <div class="generating-box">
        <el-icon class="is-loading" :size="36" color="var(--color-primary)"><Loading /></el-icon>
        <div class="generating-text">正在从题库为你抽题…</div>
        <div class="generating-tip">题目均来自审核后入库的题库</div>
      </div>
    </el-dialog>

    <!-- 练习确认对话框 -->
    <el-dialog v-model="showConfirmDialog" title="确认练习内容" width="400px" align-center>
      <div class="confirm-dialog">
        <div class="confirm-summary">
          即将开始 <strong>{{ selectedKpIds.length }}</strong> 个知识点的练习，共 <strong>{{ questionCount }}</strong> 题
        </div>
        <div class="confirm-kp-list">
          <div v-for="kp in selectedKpDetails" :key="kp.id" class="confirm-kp-item">
            <el-icon color="var(--color-primary)"><CircleCheckFilled /></el-icon>
            <span>{{ kp.name }}</span>
          </div>
        </div>
        <div class="confirm-tip">练习后将逐题复盘，确认知识点掌握情况</div>
      </div>
      <template #footer>
        <el-button @click="showConfirmDialog = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="confirmStartPractice">开始练习</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Star, Aim, CircleCheckFilled, CirclePlus, MagicStick, Loading, Document
} from '@element-plus/icons-vue'
import { getPracticeOverview, createPracticeSession } from '@/api/practice'
import type {
  PracticeOverview, DimensionGroup, PracticeKnowledgePoint
} from '@/api/practice'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'

const router = useRouter()
const route = useRoute()
const loading = ref(false)
const creating = ref(false)
const overview = ref<PracticeOverview | null>(null)
const activeTab = ref('recommend')
const activeLevel = ref('')
const selectedUnit = ref('')
const selectedKpIds = ref<string[]>([])
const questionCount = ref(5)
const showConfirmDialog = ref(false)
const loopKp = typeof route.query.kp === 'string' ? route.query.kp : ''
const fromLoop = route.query.from === 'loop' || route.query.from === 'loop_retest'

// 推荐的知识点（含状态标签）
const recommendedKps = computed(() => {
  if (!overview.value) return []
  const recIds = overview.value.recommended || []
  if (recIds.length === 0) return []
  const allPoints: PracticeKnowledgePoint[] = []
  for (const group of overview.value.knowledge_points) {
    allPoints.push(...group.points)
  }
  const weakMap = new Map(overview.value.weak_points.map(wp => [wp.knowledge_point_id, wp]))
  return recIds
    .map(id => {
      const kp = allPoints.find(p => p.id === id)
      if (!kp || !hasQuestions(kp)) return null
      const wp = weakMap.get(id)
      return {
        ...kp,
        dimension_label: '',
        status: wp?.status || '',
        status_label: wp?.status_label || '',
      }
    })
    .filter(Boolean) as any[]
})

const selectedKpNames = computed(() => {
  return selectedKpDetails.value.map(kp => kp.name).join('、')
})

const selectedKpDetails = computed(() => {
  if (!overview.value) return []
  const allPoints: PracticeKnowledgePoint[] = []
  for (const group of overview.value.knowledge_points) {
    allPoints.push(...group.points)
  }
  return allPoints.filter(p => selectedKpIds.value.includes(p.id))
})

function unitsOf(group: DimensionGroup): string[] {
  const units = new Set<string>()
  group.points.forEach(p => { if (p.unit && hasQuestions(p)) units.add(p.unit) })
  return Array.from(units)
}

// 只保留「有题可练」的知识点，避免选到空知识点后抽题报错
function hasQuestions(p: PracticeKnowledgePoint): boolean {
  return (p.question_count ?? 0) > 0
}

function filteredPoints(group: DimensionGroup) {
  const points = group.points.filter(hasQuestions)
  if (!selectedUnit.value) return points
  return points.filter(p => p.unit === selectedUnit.value)
}

function toggleKp(kpId: string) {
  const idx = selectedKpIds.value.indexOf(kpId)
  if (idx > -1) {
    selectedKpIds.value.splice(idx, 1)
  } else {
    if (selectedKpIds.value.length >= 3) {
      ElMessage.warning('最多选3个知识点')
      return
    }
    selectedKpIds.value.push(kpId)
  }
}

// Tab 切换时清空选择
function onTabChange(tab: string | number) {
  selectedKpIds.value = []
  if (tab === 'manual') {
    selectedUnit.value = ''
  }
}

function confirmStartPractice() {
  showConfirmDialog.value = false
  startPractice(selectedKpIds.value)
}

async function startPractice(kpIds: string[]) {
  if (kpIds.length === 0 || creating.value) return
  creating.value = true
  try {
    const result = await createPracticeSession(kpIds, questionCount.value)
    router.push(`/student/english/practice/${result.session_id}`)
  } catch (error: any) {
    console.error('Failed to create practice session:', error)
    ElMessage.error(error?.response?.data?.detail || '发起练习失败，请稍后重试')
  } finally {
    creating.value = false
  }
}

onMounted(async () => {
  loading.value = true
  try {
    overview.value = await getPracticeOverview()
    // 默认落在第一个「有可练知识点」的年级，避免打开即是空列表
    const first = (overview.value?.knowledge_points || []).find(
      g => g.points.some(hasQuestions)
    )
    if (first) activeLevel.value = first.level
    // 闭环入口：优先预选 query.kp；来自闭环时直接开练
    if (loopKp) {
      let foundLevel = ''
      for (const group of overview.value?.knowledge_points || []) {
        if (group.points.some(p => p.id === loopKp)) {
          foundLevel = group.level
          break
        }
      }
      if (foundLevel) activeLevel.value = foundLevel
      activeTab.value = 'manual'
      selectedKpIds.value = [loopKp]
      if (fromLoop) {
        await startPractice([loopKp])
      }
    } else if (recommendedKps.value.length) {
      // 默认选中推荐知识点（仅限有题可练的）
      selectedKpIds.value = recommendedKps.value.slice(0, 3).map(kp => kp.id)
    }
  } catch (error) {
    console.error('Failed to load overview:', error)
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.practice-select {
  max-width: 640px;
  margin: 0 auto;
  padding: 4px 0 16px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.select-card {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-xl);
  padding: 16px;
  box-shadow: var(--shadow-sm);
}

.tab-label {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 14px;
}

/* 推荐区域 */
.recommend-section {
  padding: 8px 0;
}

.recommend-hint {
  font-size: 13px;
  color: var(--text-secondary);
  margin-bottom: 12px;
}

.recommend-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.recommend-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border-radius: var(--radius-lg);
  background: var(--bg-muted);
  cursor: pointer;
  border: 1px solid transparent;
  transition: border-color var(--transition-fast), background var(--transition-fast);
}

.recommend-item:hover {
  background: color-mix(in srgb, var(--color-primary) 6%, var(--bg-muted));
}

.recommend-item.selected {
  background: color-mix(in srgb, var(--color-primary) 10%, var(--bg-primary));
  border-color: var(--color-primary);
}

.recommend-check {
  flex-shrink: 0;
  font-size: 20px;
}

.recommend-info {
  flex: 1;
  min-width: 0;
}

.recommend-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
}

.recommend-meta {
  font-size: 12px;
  color: var(--text-tertiary);
  margin-top: 2px;
}

.recommend-add {
  margin-top: 12px;
  text-align: center;
}

.empty-recommend {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 30px 0;
}

.empty-icon-el {
  color: var(--color-primary);
  margin-bottom: 4px;
}

.empty-text {
  font-size: 16px;
  color: var(--text-secondary);
}

.empty-tip {
  font-size: 13px;
  color: var(--text-tertiary);
}

/* 自己选区域 */
.manual-section {
  padding: 8px 0;
}

.manual-hint {
  font-size: 13px;
  color: #999;
  margin-bottom: 10px;
}

.unit-filter {
  margin-bottom: 8px;
}

.kp-grid {
  display: flex;
  flex-wrap: wrap;
  align-content: flex-start;
  gap: 8px;
  /* 固定窗口高度：无论知识点多少都保持同一高度，超出内部滚动，避免页面被拉长 */
  height: 260px;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
}

.kp-chip {
  padding: 6px 14px;
  border-radius: 16px;
  background: #f4f4f5;
  font-size: 13px;
  color: #555;
  cursor: pointer;
  border: 1px solid transparent;
  transition: all 0.15s;
  user-select: none;
}

.kp-chip:hover {
  background: #ecf5ff;
}

.kp-chip.selected {
  background: var(--color-primary);
  color: white;
  border-color: var(--color-primary);
}

.kp-empty {
  padding: 16px 0;
  text-align: center;
  font-size: 13px;
  color: #bbb;
}

/* 底部操作栏 */
.start-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid #f0f0f0;
}

.start-info {
  flex: 1;
  font-size: 13px;
  color: #666;
}

.start-detail {
  color: #999;
  font-size: 12px;
}

/* 抽题等待 */
.generating-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 12px 0;
}

.generating-text {
  font-size: 16px;
  font-weight: 600;
  color: #333;
}

.generating-tip {
  font-size: 12px;
  color: #999;
}

/* 确认对话框 */
.confirm-dialog {
  padding: 8px 0;
}

.confirm-summary {
  font-size: 15px;
  color: #333;
  text-align: center;
  margin-bottom: 14px;
}

.confirm-kp-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 14px;
}

.confirm-kp-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  background: #f0f7ff;
  border-radius: 8px;
  font-size: 14px;
  color: #333;
}

.confirm-tip {
  font-size: 12px;
  color: #999;
  text-align: center;
}

@media (max-width: 768px) {
  .practice-select {
    padding: 12px;
  }

  .start-bar {
    flex-wrap: wrap;
  }
}

.kp-dim-tag {
  font-size: 10px;
  color: #999;
  margin-left: 4px;
  background: #f0f0f0;
  padding: 1px 4px;
  border-radius: 3px;
}
</style>
