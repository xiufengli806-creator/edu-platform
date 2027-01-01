<template>
  <div class="student-explanation-list">
    <!-- 第一步：选择知识分类 -->
    <div v-if="step === 'category'" class="category-step">
      <LearnHubHeader
        title="选择知识分类"
        description="先选择学科和单元，再查看讲解内容"
      >
        <template #icon>
          <el-icon><Notebook /></el-icon>
        </template>
      </LearnHubHeader>
      <div class="category-grid">
        <div
          v-for="subject in subjectCategories"
          :key="subject.id"
          class="category-card"
          :class="subject.id"
          @click="selectSubject(subject)"
        >
          <div class="category-icon">{{ subject.icon }}</div>
          <div class="category-name">{{ subject.label }}</div>
          <div class="category-count">{{ subject.stats }} 个知识点</div>
        </div>
      </div>
    </div>

    <!-- 第二步：显示讲解列表 -->
    <div v-else class="explanation-step">
      <div class="step-header">
        <h2>{{ currentCategoryLabel }}</h2>
      </div>

      <!-- 级别选择 (PU0-PU4) -->
      <div v-if="currentSubject && levelNodes.length > 0" class="level-selector">
        <div
          v-for="lv in levelNodes"
          :key="lv.value"
          class="level-chip"
          :class="{ active: selectedLevel === lv.value }"
          @click="selectLevel(lv)"
        >
          {{ lv.label }}
        </div>
      </div>

      <!-- 单元选择 -->
      <div v-if="selectedLevel && unitNodes.length > 0" class="unit-selector">
        <div
          v-for="unit in unitNodes"
          :key="unit.id"
          class="unit-chip"
          :class="{ active: selectedUnit === unit.unit }"
          @click="selectUnit(unit)"
        >
          {{ unit.label }}
        </div>
      </div>

      <!-- 讲解列表 -->
      <div class="explanation-grid" v-loading="loading">
        <div
          v-for="item in tableData"
          :key="item.id"
          class="explanation-card"
          @click="handleView(item)"
        >
          <span class="card-title-text">{{ item.title || item.knowledge_point?.name }}</span>
          <el-tag :type="getStatusType(item)" size="small">
            {{ getStatusLabel(item) }}
          </el-tag>
        </div>
      </div>

      <!-- 空状态 -->
      <el-empty v-if="!loading && tableData.length === 0" description="该分类下暂无讲解内容" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, onUnmounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { Notebook } from '@element-plus/icons-vue'
import {
  explanationsApi,
  type Explanation,
  type ExplanationFilterParams,
} from '@/api/explanations'
import { knowledgePointsApi } from '@/api/questions'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'
import { registerPageBack, unregisterPageBack } from '@/composables/usePageBack'

const router = useRouter()
const route = useRoute()

// 两步流程状态
const step = ref<'category' | 'explanation'>('category')
const currentSubject = ref<string | null>(null)
const selectedLevel = ref<string | undefined>(undefined)
const selectedUnit = ref<string | undefined>(undefined)

// 级别标签映射
const levelLabels: Record<string, string> = {
  PU0: 'PU0 启蒙',
  PU1: 'PU1 基础',
  PU2: 'PU2 提高',
  PU3: 'PU3 进阶',
  PU4: 'PU4 拓展',
}

// 状态
const loading = ref(false)
const tableData = ref<Explanation[]>([])
const progressMap = ref<Map<string, number>>(new Map())

// 学科分类数据（icon 为短文本标签，非 emoji）
interface SubjectCategory {
  id: string
  label: string
  icon: string
  stats: number
}

const subjectCategories = ref<SubjectCategory[]>([
  { id: 'EN', label: '英语', icon: 'EN', stats: 0 },
  { id: 'ZH', label: '语文', icon: '语', stats: 0 },
  { id: 'MA', label: '数学', icon: '数', stats: 0 },
])

// 级别节点
interface LevelNode {
  value: string
  label: string
  count: number
}
const levelNodes = ref<LevelNode[]>([])

// 单元节点
interface UnitNode {
  id: string
  label: string
  unit: string
  level: string
  subject: string
}

const unitNodes = ref<UnitNode[]>([])

// 当前分类标签
const currentCategoryLabel = computed(() => {
  if (!currentSubject.value) return '知识讲解'
  const subject = subjectCategories.value.find(s => s.id === currentSubject.value)
  const label = subject?.label || currentSubject.value
  const parts = [label]
  if (selectedLevel.value) {
    parts.push(levelLabels[selectedLevel.value] || selectedLevel.value)
  }
  if (selectedUnit.value) parts.push(selectedUnit.value)
  return parts.join(' · ')
})

const pagination = reactive({
  page: 1,
  page_size: 24,
  total: 0,
})

function getStatusType(item: Explanation): 'success' | 'warning' | 'info' {
  const progress = progressMap.value.get(item.id) || 0
  if (progress >= 90) return 'success'
  if (progress > 0) return 'warning'
  return 'info'
}

function getStatusLabel(item: Explanation): string {
  const progress = progressMap.value.get(item.id) || 0
  if (progress >= 90) return '已完成'
  if (progress > 0) return '学习中'
  return '未开始'
}

// 从知识点代码中提取单元信息（英语 code 形如 EN-PU0-V-U03-...；数学/语文 code 无单元段，直接用 unit 字段）
function extractUnitFromCode(code?: string): string {
  if (!code) return '其他'
  const parts = code.split('-')
  // 找到以 U 开头后跟数字的段（跳过 PU0 等）
  for (const part of parts) {
    const m = part.match(/^U(\d+)$/)
    if (m) return `U${m[1]}`
  }
  return '其他'
}

// 年级档位排序：一年上→六年下（PU 档位走默认字典序）
const gradeLevelOrder = ['一年上', '一年下', '二年上', '二年下', '三年上', '三年下', '四年上', '四年下', '五年上', '五年下', '六年上', '六年下']
function levelSortKey(v: string): number {
  const idx = gradeLevelOrder.indexOf(v)
  return idx >= 0 ? idx : 100
}

// 选择学科
async function selectSubject(subject: SubjectCategory) {
  currentSubject.value = subject.id
  selectedLevel.value = undefined
  selectedUnit.value = undefined
  step.value = 'explanation'
  await loadLevels()
  unitNodes.value = []
  tableData.value = []
}

// 加载级别列表
async function loadLevels() {
  if (!currentSubject.value) return
  try {
    const kps = await knowledgePointsApi.getList({ subject: currentSubject.value, lite: true }, true)
    const levelMap = new Map<string, number>()
    for (const kp of kps) {
      const lv = kp.level || '其他'
      levelMap.set(lv, (levelMap.get(lv) || 0) + 1)
    }
    levelNodes.value = Array.from(levelMap.entries())
      .map(([value, count]) => ({ value, label: levelLabels[value] || value, count }))
      .sort((a, b) => levelSortKey(a.value) - levelSortKey(b.value) || a.value.localeCompare(b.value))
  } catch (e) {
    console.warn('加载级别失败:', e)
  }
}

// 选择级别
async function selectLevel(lv: LevelNode) {
  selectedLevel.value = lv.value
  selectedUnit.value = undefined
  tableData.value = []
  await loadUnits()
  // 加载该级别所有讲解
  await loadExplanationsByLevel(currentSubject.value!, lv.value)
}

// 加载单元列表（基于当前级别）
async function loadUnits() {
  if (!currentSubject.value || !selectedLevel.value) return
  try {
    const kps = await knowledgePointsApi.getList({ subject: currentSubject.value, level: selectedLevel.value, lite: true }, true)
    const unitSet = new Map<string, UnitNode>()
    for (const kp of kps) {
      // 数学/语文的知识点 unit 存在独立字段；英语从 code 中提取
      const unit = kp.unit && kp.unit !== '其他' ? kp.unit : extractUnitFromCode(kp.code)
      if (unit === '其他') continue
      if (!unitSet.has(unit)) {
        unitSet.set(unit, {
          id: `${currentSubject.value}-${selectedLevel.value}-${unit}`,
          label: unit,
          unit: unit,
          level: selectedLevel.value,
          subject: currentSubject.value,
        })
      }
    }
    unitNodes.value = Array.from(unitSet.values()).sort((a, b) => {
      const aNum = parseInt(a.label.replace('U', '') || '999')
      const bNum = parseInt(b.label.replace('U', '') || '999')
      return aNum - bNum
    })
  } catch (e) {
    console.warn('加载单元失败:', e)
  }
}

// 选择单元
async function selectUnit(unit: UnitNode) {
  selectedUnit.value = unit.unit
  await loadExplanationsByUnit(currentSubject.value!, selectedLevel.value!, unit.unit)
}

// 按级别加载讲解
async function loadExplanationsByLevel(subject: string, level: string) {
  loading.value = true
  try {
    const params: ExplanationFilterParams = {
      subject: subject as any,
      level: level,
      page: 1,
      page_size: 100,
    }
    const response = await explanationsApi.getList(params)
    tableData.value = response.items
    pagination.total = response.total
    await loadProgressForItems(response.items)
  } catch (error) {
    console.error('加载讲解失败:', error)
  } finally {
    loading.value = false
  }
}

// 按单元加载讲解
async function loadExplanationsByUnit(subject: string, level: string, unit: string) {
  loading.value = true
  try {
    // 直接用列表 API 按 subject + level + unit 筛选
    const params: ExplanationFilterParams = {
      subject: subject as any,
      level: level,
      page: 1,
      page_size: 100,
    }
    const response = await explanationsApi.getList(params)
    // 前端再按 unit 过滤（优先知识点 unit 字段，兼容英语 code 提取）
    const unitCode = unit // e.g. 'U01'
    const filtered = response.items.filter(item => {
      const kpUnit = item.knowledge_point?.unit
      if (kpUnit) return kpUnit === unitCode
      return (item.knowledge_point?.code || '').includes(unitCode)
    })
    tableData.value = filtered
    pagination.total = filtered.length
    await loadProgressForItems(filtered)
  } catch (error) {
    console.error('加载单元讲解失败:', error)
    tableData.value = []
  } finally {
    loading.value = false
  }
}

// 批量加载学习进度
async function loadProgressForItems(items: Explanation[]) {
  for (const item of items) {
    try {
      const record = await explanationsApi.getLearningRecord(item.id)
      progressMap.value.set(item.id, record.progress)
    } catch (e) {
      progressMap.value.set(item.id, 0)
    }
  }
}

// 返回上一层级（顶栏/物理返回键通过 registerPageBack 调用 handleBack → 此函数，逐级后退）
function goBack() {
  if (selectedUnit.value) {
    // 从单元 → 级别
    selectedUnit.value = undefined
    tableData.value = []
    // 重新加载该级别的讲解列表
    if (currentSubject.value && selectedLevel.value) {
      loadExplanationsByLevel(currentSubject.value, selectedLevel.value)
    }
  } else if (selectedLevel.value) {
    // 从级别 → 学科
    selectedLevel.value = undefined
    unitNodes.value = []
    tableData.value = []
  } else if (currentSubject.value) {
    // 从学科 → 分类
    step.value = 'category'
    currentSubject.value = null
    levelNodes.value = []
    unitNodes.value = []
    tableData.value = []
  }
}

// 逐级后退：单元 → 级别 → 学科 → 分类；已在分类顶层时回到带入的来源乐园（默认门户）
function handleBack(): boolean {
  if (selectedUnit.value || selectedLevel.value || currentSubject.value) {
    goBack()
    return true
  }
  const from = (route.query.from as string) || ''
  if (from === 'math') {
    router.push('/student/math')
    return true
  }
  if (from === 'english') {
    router.push('/student/english')
    return true
  }
  return false
}

onMounted(() => registerPageBack(handleBack))
onUnmounted(() => unregisterPageBack(handleBack))

// 查看讲解
function handleView(item: Explanation) {
  router.push(`/explanations/${item.id}`)
}

// 初始化：加载各学科知识点数量
onMounted(async () => {
  const subjects = ['EN', 'ZH', 'MA']
  for (const subject of subjects) {
    try {
      const kps = await knowledgePointsApi.getList({ subject }, true)
      const cat = subjectCategories.value.find(s => s.id === subject)
      if (cat) cat.stats = kps.length
    } catch (e) {
      console.warn(`加载${subject}知识点失败:`, e)
    }
  }
})
</script>

<style scoped>
.student-explanation-list {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 120px);
  padding: var(--spacing-4, 16px);
  gap: var(--spacing-4, 16px);
}

.category-step {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: stretch;
  padding: 8px 0;
  max-width: 720px;
  width: 100%;
  margin: 0 auto;
}

.category-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
  width: 100%;
  margin-top: var(--spacing-5, 20px);
}

.category-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 28px 16px;
  border-radius: var(--radius-xl, 16px);
  cursor: pointer;
  transition: transform var(--transition-fast, 0.2s), box-shadow var(--transition-fast, 0.2s);
  border: 1px solid var(--border-light);
  background: var(--bg-secondary, var(--bg-page));
}

.category-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-sm);
  border-color: var(--border-base);
}

.category-card.EN { background: color-mix(in srgb, var(--color-success) 12%, var(--bg-primary)); }
.category-card.ZH { background: color-mix(in srgb, var(--color-accent, var(--color-primary)) 12%, var(--bg-primary)); }
.category-card.MA { background: color-mix(in srgb, var(--color-warning) 14%, var(--bg-primary)); }

.category-icon {
  width: 48px;
  height: 48px;
  border-radius: var(--radius-md, 8px);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: var(--text-inverse, #fff);
  background: var(--color-primary);
  line-height: 1;
}

.category-card.EN .category-icon { background: var(--color-success); }
.category-card.ZH .category-icon { background: var(--color-accent, var(--color-primary)); }
.category-card.MA .category-icon { background: var(--color-warning); }

.category-name {
  font-size: 18px;
  font-weight: 700;
  color: var(--text-primary);
}

.category-count {
  font-size: 13px;
  color: var(--text-secondary);
}

.explanation-step {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.step-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.step-header h2 {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  color: var(--text-primary);
}

.level-selector {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}

.level-chip {
  padding: 8px 20px;
  border-radius: 20px;
  font-size: 14px;
  font-weight: 600;
  background: var(--bg-secondary, var(--bg-page));
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.2s;
  border: 1px solid transparent;
}

.level-chip:hover {
  color: var(--color-primary);
  border-color: var(--border-light);
}

.level-chip.active {
  background: var(--color-primary);
  color: var(--text-inverse, #fff);
  border-color: var(--color-primary);
}

.unit-selector {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
}

.unit-chip {
  padding: 6px 16px;
  border-radius: 20px;
  font-size: 13px;
  background: var(--bg-secondary, var(--bg-page));
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.2s;
  border: 1px solid transparent;
}

.unit-chip:hover {
  color: var(--color-primary);
  border-color: var(--border-light);
}

.unit-chip.active {
  background: var(--color-primary);
  color: var(--text-inverse, #fff);
  border-color: var(--color-primary);
}

.explanation-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 16px;
  overflow-y: auto;
}

.explanation-card {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-md, 8px);
  padding: 16px;
  cursor: pointer;
  transition: border-color 0.2s, box-shadow 0.2s;
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 48px;
  gap: 12px;
}

.explanation-card:hover {
  border-color: var(--color-primary);
  box-shadow: var(--shadow-sm);
}

.card-title-text {
  font-size: 15px;
  font-weight: 500;
  color: var(--text-primary);
}

@media (max-width: 768px) {
  .category-grid {
    grid-template-columns: repeat(2, 1fr);
  }
  .explanation-grid {
    grid-template-columns: 1fr;
  }
}
</style>
