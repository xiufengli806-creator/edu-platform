<template>
  <div class="char-book">
    <!-- 顶部：标题 + 汇总 -->
    <div class="book-header">
      <h2 class="book-title">我的识字本</h2>
      <div class="header-btns">
        <el-button size="small" @click="showReviewDialog = true">复习</el-button>
        <el-button size="small" @click="showProgressDialog = true">进度</el-button>
      </div>
    </div>

    <!-- 汇总统计 -->
    <div class="summary-bar" v-if="stats">
      <div class="sum-item">
        <span class="sum-val mastered">{{ stats.mastered }}</span>
        <span class="sum-lbl">已掌握</span>
      </div>
      <div class="sum-item">
        <span class="sum-val learning">{{ stats.learning }}</span>
        <span class="sum-lbl">学习中</span>
      </div>
      <div class="sum-item">
        <span class="sum-val unknown">{{ stats.unknown }}</span>
        <span class="sum-lbl">不认识</span>
      </div>
      <div class="sum-item">
        <span class="sum-val total">{{ stats.total_records }}</span>
        <span class="sum-lbl">总计</span>
      </div>
    </div>

    <!-- 筛选栏 -->
    <div class="filter-bar">
      <el-select v-model="filterStatus" placeholder="状态" clearable size="small" @change="loadRecords" style="width:100px">
        <el-option label="全部状态" value="" />
        <el-option label="不认识" value="unknown" />
        <el-option label="学习中" value="learning" />
        <el-option label="已掌握" value="mastered" />
      </el-select>
      <el-select v-model="filterGrade" placeholder="年级" clearable size="small" @change="loadRecords" style="width:110px">
        <el-option label="全部年级" value="" />
        <el-option label="一年级上" value="1-upper" />
        <el-option label="一年级下" value="1-lower" />
        <el-option label="二年级上" value="2-upper" />
        <el-option label="二年级下" value="2-lower" />
        <el-option label="三年级上" value="3-upper" />
        <el-option label="三年级下" value="3-lower" />
      </el-select>
      <el-checkbox v-model="reviewMode" @change="loadRecords" size="small">复习模式</el-checkbox>
      <el-button v-if="datedRecords.length" size="small" type="primary" plain :disabled="!selectedChars.length || selectedChars.length > 30" @click="startSelectedChallenge">选字闯关</el-button>
      <div class="batch-actions" v-if="selectedChars.length > 0">
        <span class="batch-count">已选{{ selectedChars.length }}字</span>
        <button class="batch-btn mastered" @click="batchMark('mastered')">掌握</button>
        <button class="batch-btn learning" @click="batchMark('learning')">学习中</button>
      </div>
    </div>

    <p v-if="datedRecords.length" class="challenge-hint">点选下方生字后开始闯关，每轮最多 30 字。</p>

    <!-- 分组内容（可滚动） -->
    <div class="book-content" v-if="datedRecords.length > 0">
      <div class="date-group" v-for="group in datedRecords" :key="group.date">
        <div class="date-header">
          <h3>{{ group.dateLabel }}</h3>
          <span class="date-count">{{ group.items.length }}字</span>
        </div>
        <div class="char-grid">
          <div
            class="char-card"
            :class="[`status-${char.status}`, { selected: selectedChars.includes(char.character_id) }]"
            v-for="char in group.items"
            :key="char.id"
            @click="toggleSelect(char.character_id)"
          >
            <div class="card-char">{{ char.character }}</div>
            <div class="card-pinyin">{{ char.pinyin }}</div>
            <div class="card-status-dot" :class="char.status"></div>
            <button class="card-delete" @click.stop="confirmDelete(char)" title="删除" aria-label="删除这个生字">×</button>
          </div>
        </div>
      </div>
    </div>

    <!-- 空状态 -->
    <div class="empty-area" v-else>
      <div class="empty-icon">📖</div>
      <div class="empty-text">还没有识字记录</div>
      <button class="go-learn-btn" @click="$router.push('/student/characters')">去识字乐园</button>
    </div>

    <!-- 复习推荐对话框 -->
    <el-dialog v-model="showReviewDialog" title="复习推荐" width="500px">
      <div class="review-list" v-if="reviewRecommendations.length > 0">
        <div class="review-item" v-for="rec in reviewRecommendations" :key="rec.character_id">
          <div class="review-char">{{ rec.character }}</div>
          <div class="review-info">
            <div class="review-pinyin">{{ rec.pinyin }}</div>
            <div class="review-words">{{ rec.words?.join('、') }}</div>
          </div>
          <el-tag :type="rec.priority > 50 ? 'danger' : rec.priority > 20 ? 'warning' : 'info'" size="small">
            {{ rec.priority > 50 ? '急需' : rec.priority > 20 ? '建议' : '可以' }}
          </el-tag>
        </div>
      </div>
      <el-empty v-else description="暂无需要复习的字" />
    </el-dialog>

    <!-- 学习进度对话框 -->
    <el-dialog v-model="showProgressDialog" title="学习进度" width="500px">
      <div class="progress-list" v-if="learningProgress.length > 0">
        <div class="progress-item" v-for="prog in learningProgress" :key="`${prog.grade}-${prog.semester}`">
          <div class="prog-head">
            <span>{{ prog.grade }}年级{{ prog.semester === 'upper' ? '上' : '下' }}册</span>
            <span class="prog-rate">{{ prog.progress_rate }}%</span>
          </div>
          <el-progress :percentage="prog.progress_rate" :stroke-width="10" :color="getProgressColor(prog.progress_rate)" />
          <div class="prog-detail">
            <span class="mastered">掌握{{ prog.mastered }}</span>
            <span class="learning">学习中{{ prog.learning }}</span>
            <span class="unknown">未学{{ prog.unknown }}</span>
            <span class="total">共{{ prog.total }}</span>
          </div>
        </div>
      </div>
      <el-empty v-else description="暂无学习进度" />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import {
  getStudentRecords,
  getStudentStats,
  batchMarkCharacters,
  getGroupedRecords,
  getReviewRecommendations,
  getLearningProgress,
  deleteStudentRecord
} from '@/api/characters'
import type { StudentCharacterRecord, StudentStats, GroupedRecords, ReviewRecommendation, LearningProgress } from '@/api/characters'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

const router = useRouter()
const records = ref<StudentCharacterRecord[]>([])
const stats = ref<StudentStats | null>(null)
const groupedRecords = ref<GroupedRecords[]>([])
const reviewRecommendations = ref<ReviewRecommendation[]>([])
const learningProgress = ref<LearningProgress[]>([])
const filterStatus = ref('')
const filterGrade = ref('')
const reviewMode = ref(false)
const selectedChars = ref<string[]>([])
const showReviewDialog = ref(false)
const showProgressDialog = ref(false)

// 按日期分组的计算属性
interface DateGroup {
  date: string
  dateLabel: string
  items: StudentCharacterRecord[]
}
const datedRecords = computed<DateGroup[]>(() => {
  let filtered = records.value
  // 状态筛选
  if (filterStatus.value) {
    filtered = filtered.filter(r => r.status === filterStatus.value)
  }
  // 年级筛选
  if (filterGrade.value) {
    const [gs, ss] = filterGrade.value.split('-')
    filtered = filtered.filter(r => r.grade === parseInt(gs) && r.semester === ss)
  }
  // 复习模式
  if (reviewMode.value) {
    filtered = filtered.filter(r => r.status !== 'mastered')
  }
  // 按日期分组
  const map = new Map<string, StudentCharacterRecord[]>()
  filtered.forEach(r => {
    const d = r.updated_at ? r.updated_at.slice(0, 10) : '未知日期'
    if (!map.has(d)) map.set(d, [])
    map.get(d)!.push(r)
  })
  // 转换为数组并排序（由近及远）
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  const groups: DateGroup[] = []
  map.forEach((items, date) => {
    let dateLabel = date
    if (date !== '未知日期') {
      const d = new Date(date)
      const diff = Math.floor((today.getTime() - d.getTime()) / 86400000)
      if (diff === 0) dateLabel = '今天'
      else if (diff === 1) dateLabel = '昨天'
      else if (diff < 7) dateLabel = `${diff}天前`
      else dateLabel = date
    }
    groups.push({ date, dateLabel, items })
  })
  groups.sort((a, b) => b.date.localeCompare(a.date))
  return groups
})

function getProgressColor(rate: number) {
  if (rate >= 80) return '#67c23a'
  if (rate >= 50) return '#e6a23c'
  return '#f56c6c'
}

async function loadRecords() {
  try {
    let status = filterStatus.value || undefined
    if (reviewMode.value) status = undefined
    let grade: number | undefined, semester: string | undefined
    if (filterGrade.value) {
      const [g, s] = filterGrade.value.split('-')
      grade = parseInt(g); semester = s
    }
    const grouped = await getGroupedRecords()
    // 始终应用筛选（状态 + 年级 + 复习模式）
    groupedRecords.value = grouped.filter(g => {
      if (filterGrade.value) {
        const [gs, ss] = filterGrade.value.split('-')
        if (g.grade !== parseInt(gs) || g.semester !== ss) return false
      }
      // 按状态筛选
      if (filterStatus.value) {
        Object.keys(g.units).forEach(k => {
          g.units[k].characters = g.units[k].characters.filter(c => c.status === filterStatus.value)
        })
        Object.keys(g.units).forEach(k => {
          if (g.units[k].characters.length === 0) delete g.units[k]
        })
      }
      if (reviewMode.value) {
        Object.keys(g.units).forEach(k => {
          g.units[k].characters = g.units[k].characters.filter(c => c.status !== 'mastered')
        })
        Object.keys(g.units).forEach(k => {
          if (g.units[k].characters.length === 0) delete g.units[k]
        })
      }
      return Object.keys(g.units).length > 0
    })
    records.value = await getStudentRecords(status, grade, semester)
  } catch (e) {
    console.error('Failed to load records:', e)
  }
}

async function loadStats() {
  try { stats.value = await getStudentStats() } catch (e) { console.error(e) }
}

async function loadReviewRecommendations() {
  try { reviewRecommendations.value = await getReviewRecommendations(10) } catch (e) { console.error(e) }
}

async function loadLearningProgress() {
  try { learningProgress.value = await getLearningProgress() } catch (e) { console.error(e) }
}

function startSelectedChallenge() {
  router.push({ path: '/student/character-challenge', query: { chars: selectedChars.value.join(',') } })
}

function toggleSelect(charId: string) {
  const idx = selectedChars.value.indexOf(charId)
  if (idx > -1) selectedChars.value.splice(idx, 1)
  else selectedChars.value.push(charId)
}

async function batchMark(status: string) {
  try {
    const marks = selectedChars.value.map(charId => ({ character_id: charId, status }))
    await batchMarkCharacters(marks)
    ElMessage.success(`已批量标记 ${marks.length} 个字`)
    selectedChars.value = []
    loadStats(); loadRecords()
  } catch (e) { ElMessage.error('批量标记失败') }
}

async function confirmDelete(char: any) {
  const confirmed = window.confirm(`确定要从识字本中移除"${char.character}"吗？`)
  if (!confirmed) return
  try {
    await deleteStudentRecord(char.id)
    ElMessage.success(`已移除"${char.character}"`)
    loadStats(); loadRecords()
  } catch (e) {
    ElMessage.error('删除失败')
  }
}

onMounted(() => {
  loadRecords(); loadStats(); loadReviewRecommendations(); loadLearningProgress()
})
</script>

<style scoped>
.char-book {
  height: 100vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  max-width: 800px;
  margin: 0 auto;
  padding: 8px 16px;
}

.book-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-shrink: 0;
  padding: 4px 0;
}
.book-title { font-size: 20px; font-weight: 700; color: var(--text-primary); margin: 0; }
.header-btns { display: flex; gap: 8px; }

/* 汇总条 */
.summary-bar {
  display: flex;
  justify-content: center;
  gap: 24px;
  padding: 8px 0;
  flex-shrink: 0;
  background: var(--bg-secondary);
  border-radius: var(--radius-md);
  margin: 6px 0;
}
.sum-item { display: flex; flex-direction: column; align-items: center; gap: 2px; }
.sum-val { font-size: 22px; font-weight: 700; }
.sum-val.mastered { color: #67c23a; }
.sum-val.learning { color: #e6a23c; }
.sum-val.unknown { color: #f56c6c; }
.sum-val.total { color: var(--color-primary); }
.sum-lbl { font-size: 11px; color: #999; }

/* 筛选栏 */
.filter-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
  padding: 6px 0;
  flex-wrap: wrap;
}
.batch-actions { display: flex; gap: 6px; align-items: center; margin-left: auto; }
.batch-count { font-size: 12px; color: #666; }
.challenge-hint { margin: 0 0 8px; color: var(--text-secondary); font-size: 12px; }
.batch-btn {
  padding: 3px 10px; border-radius: 6px; border: none;
  font-size: 12px; cursor: pointer; font-weight: 500;
}
.batch-btn.mastered { background: #f0f9eb; color: #67c23a; }
.batch-btn.learning { background: #fdf6ec; color: #e6a23c; }

/* 内容区 */
.book-content {
  flex: 1;
  overflow-y: auto;
  min-height: 0;
  /* 首行/首列的删除角标靠 44px 命中区外扩，留出 14px 才不会被滚动容器裁掉（审计 F12） */
  padding: 14px 14px 4px;
}

.grade-group { margin-bottom: 12px; }
.date-group { margin-bottom: 12px; }
.grade-header, .date-header {
  display: flex; justify-content: space-between; align-items: center;
  padding: 6px 0; border-bottom: 1.5px solid #f0f0f0; margin-bottom: 6px;
}
.grade-header h3, .date-header h3 { margin: 0; font-size: 15px; color: #333; }
.grade-count, .date-count { font-size: 12px; color: #999; }

.unit-header { margin-bottom: 4px; }
.unit-header h4 { margin: 0; font-size: 13px; color: #666; }

.char-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(64px, 1fr));
  gap: 6px;
  margin-bottom: 8px;
}

.char-card {
  position: relative;
  background: #f8f9fa;
  border-radius: 8px;
  padding: 6px;
  text-align: center;
  cursor: pointer;
  border: 2px solid transparent;
  transition: all 0.2s;
}
.char-card:hover { transform: translateY(-1px); box-shadow: 0 2px 8px rgba(0,0,0,0.08); }
.char-card.selected { border-color: var(--color-primary); background: #ecf5ff; }
.char-card.status-mastered { border-color: #67c23a; }
.char-card.status-learning { border-color: #e6a23c; }
.char-card.status-unknown { border-color: #f56c6c; }

.card-char { font-size: 28px; font-weight: bold; color: #333; line-height: 1.1; }
.card-pinyin { font-size: 10px; color: #999; }
.card-status-dot { width: 6px; height: 6px; border-radius: 50%; position: absolute; top: 4px; right: 4px; }
.card-status-dot.mastered { background: #67c23a; }
.card-status-dot.learning { background: #e6a23c; }
.card-status-dot.unknown { background: #f56c6c; }

/* 删除按钮 */
.card-delete {
  position: absolute;
  top: -4px;
  left: -4px;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  border: none;
  background: #f56c6c;
  color: #fff;
  font-size: 16px;
  line-height: 1;
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.2s;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0;
}
/* 删除角标视觉上只 26px，但点击区扩到 44px（审计 F12） */
.card-delete::after {
  /* 视觉保持 26px，命中区补到 44×44（审计 F12）；方形不可见框，四角不被裁 */
  content: '';
  position: absolute;
  left: 50%;
  top: 50%;
  width: var(--touch-target);
  height: var(--touch-target);
  transform: translate(-50%, -50%);
}
.char-card:hover .card-delete { opacity: 1; }
.card-delete:hover { background: #e6413c; transform: scale(1.1); }
/* 触屏没有 hover，角标不能藏在 hover 后，否则学生根本点不到 */
@media (hover: none) {
  .card-delete { opacity: 1; }
}

/* 空状态 */
.empty-area { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; }
.empty-icon { font-size: 40px; margin-bottom: 8px; }
.empty-text { font-size: 15px; color: #999; margin-bottom: 12px; }
.go-learn-btn {
  padding: 8px 24px; border-radius: 10px; border: none;
  background: var(--color-primary); color: #fff; font-size: 14px; cursor: pointer;
}

/* 复习推荐 */
.review-list { display: flex; flex-direction: column; gap: 8px; }
.review-item { display: flex; align-items: center; gap: 12px; padding: 8px; background: #f8f9fa; border-radius: 8px; }
.review-char { font-size: 28px; font-weight: bold; color: #333; width: 40px; text-align: center; }
.review-info { flex: 1; }
.review-pinyin { font-size: 13px; color: #666; }
.review-words { font-size: 11px; color: #999; }

/* 学习进度 */
.progress-list { display: flex; flex-direction: column; gap: 14px; }
.progress-item { padding: 12px; background: #f8f9fa; border-radius: 10px; }
.prog-head { display: flex; justify-content: space-between; margin-bottom: 6px; font-size: 14px; }
.prog-rate { font-weight: 700; color: var(--color-primary); }
.prog-detail { display: flex; gap: 10px; margin-top: 6px; font-size: 12px; }
.prog-detail .mastered { color: #67c23a; }
.prog-detail .learning { color: #e6a23c; }
.prog-detail .unknown { color: #f56c6c; }
.prog-detail .total { color: #666; margin-left: auto; }

@media (max-width: 480px) {
  .char-grid { grid-template-columns: repeat(auto-fill, minmax(56px, 1fr)); }
  .card-char { font-size: 24px; }
}
</style>
