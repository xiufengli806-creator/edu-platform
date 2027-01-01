<template>
  <div class="knowledge-profile">
    <PageHeader title="知识画像" description="了解掌握程度，找到下一步的学习重点">
      <template #actions>
      <el-button plain @click="$router.push({ name: 'StudentLearningMethods', query: { q: '把握度' } })">查看做题把握度复盘方法</el-button>
      <el-button plain @click="$router.push('/student/knowledge-atlas')">打开小学知识地图</el-button>
      <el-radio-group v-model="viewMode" size="default">
        <el-radio-button label="list">档案列表</el-radio-button>
        <el-radio-button label="graph">知识图谱</el-radio-button>
      </el-radio-group>
      </template>
    </PageHeader>

    <!-- ============ 图谱视图 ============ -->
    <template v-if="viewMode === 'graph'">
      <el-card class="filter-card" shadow="never">
        <div class="graph-filters">
          <el-select v-model="graphSubject" style="width: 140px" @change="onGraphSubjectChange">
            <el-option label="数学" value="MA" />
            <el-option label="英语" value="EN" />
            <el-option label="语文" value="ZH" />
          </el-select>
          <el-select
            v-if="graphLevels.length > 0"
            v-model="graphLevel"
            placeholder="选择年级学期"
            style="width: 180px"
            @change="loadGraph"
          >
            <el-option
              v-for="lv in graphLevels"
              :key="lv.level"
              :label="`${lv.level}（${lv.count}个知识点）`"
              :value="lv.level"
            />
          </el-select>
          <span v-if="graphStatusCounts" class="graph-stat-tip">
            真会 {{ graphStatusCounts.mastered || 0 }} ·
            假会 {{ graphStatusCounts.false_mastery || 0 }} ·
            模糊 {{ graphStatusCounts.fuzzy || 0 }} ·
            空白 {{ graphStatusCounts.blank || 0 }} ·
            未测 {{ graphStatusCounts.untested || 0 }}
          </span>
          <el-switch
            v-model="graphSimple"
            active-text="简单模式"
            class="simple-switch"
          />
        </div>
      </el-card>

      <KnowledgeGraph
        :nodes="graphNodes"
        :edges="graphEdges"
        :categories="graphCategories"
        mode="student"
        :simple="graphSimple"
        :loading="graphLoading"
        @node-click="onGraphNodeClick"
      />
    </template>

    <!-- ============ 列表视图 ============ -->
    <template v-else>
    <!-- 状态统计 -->
    <el-row :gutter="16" class="stats-row">
      <el-col :span="6">
        <div class="stat-card mastered" role="button" tabindex="0" :aria-pressed="filterStatus === 'mastered'" aria-label="筛选：真会"
          @click="filterStatus = filterStatus === 'mastered' ? '' : 'mastered'" @keydown.enter.prevent="filterStatus = filterStatus === 'mastered' ? '' : 'mastered'" @keydown.space.prevent="filterStatus = filterStatus === 'mastered' ? '' : 'mastered'" :class="{ selected: filterStatus === 'mastered' }">
          <div class="stat-value">{{ statusCounts.mastered || 0 }}</div>
          <div class="stat-label">真会</div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card false-mastery" role="button" tabindex="0" :aria-pressed="filterStatus === 'false_mastery'" aria-label="筛选：假会"
          @click="filterStatus = filterStatus === 'false_mastery' ? '' : 'false_mastery'" @keydown.enter.prevent="filterStatus = filterStatus === 'false_mastery' ? '' : 'false_mastery'" @keydown.space.prevent="filterStatus = filterStatus === 'false_mastery' ? '' : 'false_mastery'" :class="{ selected: filterStatus === 'false_mastery' }">
          <div class="stat-value">{{ statusCounts.false_mastery || 0 }}</div>
          <div class="stat-label">假会（需警惕）</div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card fuzzy" role="button" tabindex="0" :aria-pressed="filterStatus === 'fuzzy'" aria-label="筛选：模糊"
          @click="filterStatus = filterStatus === 'fuzzy' ? '' : 'fuzzy'" @keydown.enter.prevent="filterStatus = filterStatus === 'fuzzy' ? '' : 'fuzzy'" @keydown.space.prevent="filterStatus = filterStatus === 'fuzzy' ? '' : 'fuzzy'" :class="{ selected: filterStatus === 'fuzzy' }">
          <div class="stat-value">{{ statusCounts.fuzzy || 0 }}</div>
          <div class="stat-label">模糊</div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card blank" role="button" tabindex="0" :aria-pressed="filterStatus === 'blank'" aria-label="筛选：空白"
          @click="filterStatus = filterStatus === 'blank' ? '' : 'blank'" @keydown.enter.prevent="filterStatus = filterStatus === 'blank' ? '' : 'blank'" @keydown.space.prevent="filterStatus = filterStatus === 'blank' ? '' : 'blank'" :class="{ selected: filterStatus === 'blank' }">
          <div class="stat-value">{{ statusCounts.blank || 0 }}</div>
          <div class="stat-label">空白</div>
        </div>
      </el-col>
    </el-row>

    <!-- 筛选 -->
    <el-card class="filter-card" shadow="never">
      <el-select v-model="filterSubject" placeholder="全部学科" clearable style="width: 140px" @change="loadProfiles">
        <el-option label="英语" value="EN" />
        <el-option label="数学" value="MA" />
        <el-option label="语文" value="ZH" />
      </el-select>
      <span class="filter-tip" v-if="filterStatus">当前筛选: {{ statusLabel(filterStatus) }}（点击统计卡取消）</span>
    </el-card>

    <!-- 知识点卡片列表：加载/失败/空/正常四态（P1-5） -->
    <div v-loading="loading" class="profile-grid">
      <div v-if="listError" class="load-error">
        <el-icon :size="32"><WarningFilled /></el-icon>
        <p>档案加载失败，请检查网络后重试</p>
        <el-button type="primary" @click="loadProfiles">重试</el-button>
      </div>
      <EmptyState v-else-if="!loading && filteredItems.length === 0" title="暂无匹配的知识点" description="完成练习后，这里会记录知识掌握情况" action-label="去练习" @action="goPractice" />
      <div
        v-for="item in filteredItems"
        :key="item.knowledge_point_id"
        class="kp-card"
        :class="'status-' + item.status"
        @click="openDetail(item)"
      >
        <div class="kp-card-header">
          <span class="kp-name">{{ item.name }}</span>
          <el-tag v-if="item.decayed" size="small" type="warning" effect="plain">该复习了 ⏰</el-tag>
          <el-tag v-else size="small" :type="statusTagType(item.status)" effect="plain">
            {{ statusLabel(item.status) }}
          </el-tag>
        </div>
        <div class="kp-stats">
          <span>练习 {{ item.total_count }} 题</span>
          <span class="stat-correct">对 {{ item.correct_count }}</span>
          <span class="stat-wrong">错 {{ item.wrong_count }}</span>
        </div>
        <div class="kp-signals">
          <el-tag v-if="item.confident_wrong_count > 0" size="small" type="danger" effect="plain">
            自信但错 x{{ item.confident_wrong_count }}
          </el-tag>
          <el-tag v-if="item.lucky_guess_count > 0" size="small" type="warning" effect="plain">
            蒙对 x{{ item.lucky_guess_count }}
          </el-tag>
          <el-tag v-if="item.unsure_count > 0" size="small" type="info" effect="plain">
            模糊 x{{ item.unsure_count }}
          </el-tag>
        </div>
      </div>
    </div>
    </template>

    <!-- 详情抽屉 -->
    <el-drawer v-model="detailVisible" :title="detail?.knowledge_point?.name || '知识点详情'" size="55%">
      <div v-if="detail" v-loading="detailLoading" class="detail-content">
        <!-- 知识点信息 -->
        <div class="detail-kp-info">
          <el-tag size="small">{{ subjectLabel(detail.knowledge_point.subject) }}</el-tag>
          <el-tag v-if="detail.knowledge_point.dimension" size="small" type="info">{{ detail.knowledge_point.dimension }}</el-tag>
          <p v-if="detail.knowledge_point.description" class="kp-desc">{{ detail.knowledge_point.description }}</p>
        </div>

        <!-- 掌握统计 -->
        <div v-if="detail.mastery" class="detail-section">
          <h4>掌握情况</h4>
          <div class="mastery-summary">
            <el-tag :type="statusTagType(detail.mastery.status)" effect="dark" size="large">
              {{ statusLabel(detail.mastery.status) }}
            </el-tag>
            <div class="mastery-nums">
              <span>共练习 {{ detail.mastery.total_count }} 题</span>
              <span class="stat-correct">答对 {{ detail.mastery.correct_count }}</span>
              <span class="stat-wrong">答错 {{ detail.mastery.wrong_count }}</span>
              <span v-if="detail.mastery.confident_wrong_count > 0" class="stat-wrong">
                自信但错 {{ detail.mastery.confident_wrong_count }} 次
              </span>
              <span v-if="detail.mastery.lucky_guess_count > 0">蒙对 {{ detail.mastery.lucky_guess_count }} 次</span>
            </div>
          </div>
          <!-- 最近表现 -->
          <div v-if="detail.mastery.recent_results?.length" class="recent-trend">
            <span class="trend-label">最近表现：</span>
            <span
              v-for="(r, idx) in detail.mastery.recent_results"
              :key="idx"
              class="trend-dot"
              :class="r.correct === 1 ? 'dot-correct' : 'dot-wrong'"
              :title="(r.correct === 1 ? '答对' : '答错') + (r.confidence ? ' / ' + confLabel(r.confidence) : '')"
            ></span>
          </div>
        </div>

        <!-- 学习建议：依据作答与把握度按规则模板生成，文案里的数字能对上练习记录 -->
        <div class="detail-section">
          <div class="section-header">
            <h4>学习建议</h4>
            <el-button size="small" type="primary" :loading="adviceLoading" @click="loadAdvice">
              {{ detail.mastery?.ai_advice ? '刷新建议' : '生成建议' }}
            </el-button>
          </div>
          <div v-if="aiAdvice" class="advice-box">{{ aiAdvice }}</div>
          <div v-else-if="adviceError" class="advice-empty">
            <span>建议生成失败</span>
            <el-button size="small" type="primary" :loading="adviceLoading" @click="loadAdvice">重试</el-button>
          </div>
          <el-empty v-else description="该知识点还没有练习数据，暂无诊断建议" :image-size="60" />
        </div>

        <!-- 快捷操作 -->
        <div class="detail-section">
          <h4>快捷操作</h4>
          <div class="quick-actions">
            <el-button size="small" @click="goExplanation">查看知识点讲解</el-button>
            <el-button size="small" @click="goMistakes">查看相关错题</el-button>
            <el-button size="small" type="success" @click="goPractice">去练习推荐</el-button>
          </div>
        </div>

        <!-- 题目明细 -->
        <div class="detail-section">
          <h4>做题明细（最近{{ detail.questions.length }}条）</h4>
          <el-table :data="detail.questions" size="small" max-height="400">
            <el-table-column label="题目" min-width="220">
              <template #default="{ row }">
                <span class="q-text">{{ row.text || '(无题干)' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="结果" width="90">
              <template #default="{ row }">
                <el-tag size="small" :type="row.is_correct === 1 ? 'success' : row.is_correct === 2 ? 'warning' : 'danger'">
                  {{ row.is_correct === 1 ? '正确' : row.is_correct === 2 ? '部分' : '错误' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="当时标记" width="100">
              <template #default="{ row }">
                <el-tag v-if="row.confidence" size="small" :type="confTagType(row.confidence)" effect="plain">
                  {{ confLabel(row.confidence) }}
                </el-tag>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column label="得分" width="80">
              <template #default="{ row }">{{ row.score }}/{{ row.max_score }}</template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import EmptyState from '@/components/common/EmptyState.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import { ref, computed, watch, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { WarningFilled } from '@element-plus/icons-vue'
import {
  getKpProfileList,
  getKpProfileDetail,
  generateKpAdvice,
  type KpProfileItem,
  type KpProfileDetail,
} from '@/api/analytics'
import { getMyGraph, getGraphStructure, type GraphNode, type GraphEdge, type LevelInfo } from '@/api/knowledgeGraph'
import KnowledgeGraph from '@/components/knowledge/KnowledgeGraph.vue'

const router = useRouter()

const loading = ref(false)
// 首屏加载失败标记（P1-5：失败态与空态区分，提供重试）
const listError = ref(false)
const items = ref<KpProfileItem[]>([])
const statusCounts = ref<Record<string, number>>({})
const filterSubject = ref('')
const filterStatus = ref('')

// ============ 图谱视图状态 ============
const viewMode = ref<'list' | 'graph'>('list')
const graphSubject = ref('MA')
const graphLevel = ref('')
const graphLevels = ref<LevelInfo[]>([])
const graphNodes = ref<GraphNode[]>([])
// 低年级简化模式（2C-2）：首次加载按学生年级（≤3年级）自动开启，孩子/家长可手动切换
const graphSimple = ref(false)
let simpleAutoApplied = false
const graphEdges = ref<GraphEdge[]>([])
const graphCategories = ref<string[]>([])
const graphStatusCounts = ref<Record<string, number> | null>(null)
const graphLoading = ref(false)

const detailVisible = ref(false)
const detailLoading = ref(false)
const detail = ref<KpProfileDetail | null>(null)
const aiAdvice = ref('')
const adviceLoading = ref(false)
const adviceError = ref(false)

const filteredItems = computed(() => {
  if (!filterStatus.value) return items.value
  return items.value.filter(i => i.status === filterStatus.value)
})

function statusLabel(status: string): string {
  const map: Record<string, string> = {
    mastered: '真会', false_mastery: '假会', fuzzy: '模糊', blank: '空白',
  }
  return map[status] || status
}

function statusTagType(status: string): 'success' | 'danger' | 'warning' | 'info' {
  const map: Record<string, 'success' | 'danger' | 'warning' | 'info'> = {
    mastered: 'success', false_mastery: 'danger', fuzzy: 'warning', blank: 'info',
  }
  return map[status] || 'info'
}

function subjectLabel(subject: string): string {
  const map: Record<string, string> = { EN: '英语', MA: '数学', ZH: '语文' }
  return map[subject] || subject
}

function confLabel(conf: string | null): string {
  const map: Record<string, string> = { sure: '确认会', unsure: '模棱两可', unknown: '不会' }
  return conf ? map[conf] || conf : ''
}

function confTagType(conf: string | null): 'success' | 'warning' | 'danger' | 'info' {
  const map: Record<string, 'success' | 'warning' | 'danger'> = {
    sure: 'success', unsure: 'warning', unknown: 'danger',
  }
  return conf ? map[conf] || 'info' : 'info'
}

async function loadProfiles() {
  loading.value = true
  try {
    const result = await getKpProfileList(filterSubject.value || undefined)
    items.value = result.items
    statusCounts.value = result.status_counts
    listError.value = false
  } catch (error) {
    console.error('Failed to load kp profiles:', error)
    listError.value = true
    ElMessage.error('加载知识点档案失败')
  } finally {
    loading.value = false
  }
}

async function openDetail(item: KpProfileItem) {
  detailVisible.value = true
  detailLoading.value = true
  detail.value = null
  aiAdvice.value = ''
  adviceError.value = false
  try {
    detail.value = await getKpProfileDetail(item.knowledge_point_id)
    aiAdvice.value = detail.value.mastery?.ai_advice || ''
  } catch (error) {
    console.error('Failed to load detail:', error)
    ElMessage.error('加载详情失败')
  } finally {
    detailLoading.value = false
  }
}

async function loadAdvice() {
  if (!detail.value) return
  adviceLoading.value = true
  adviceError.value = false
  try {
    const result = await generateKpAdvice(detail.value.knowledge_point.id)
    aiAdvice.value = result.advice
    if (!result.cached) {
      ElMessage.success('建议已按最新练习数据更新')
    }
  } catch (error: any) {
    adviceError.value = true
  } finally {
    adviceLoading.value = false
  }
}

function goExplanation() {
  if (!detail.value) return
  router.push(`/explanations/kp/${detail.value.knowledge_point.id}`)
}

function goMistakes() {
  router.push('/student/mistakes')
}

function goPractice() {
  router.push('/student/recommendations')
}

// ============ 图谱视图逻辑 ============

async function loadGraph() {
  graphLoading.value = true
  graphStatusCounts.value = null
  try {
    let result
    try {
      result = await getMyGraph(graphSubject.value, graphLevel.value || undefined)
    } catch (err: any) {
      // 无学生档案（如管理员账号）时降级为基础图谱（无个人着色）
      if (err?.response?.status === 404) {
        result = await getGraphStructure(graphSubject.value, graphLevel.value || undefined)
      } else {
        throw err
      }
    }
    if (result.needs_level_selection) {
      // 大数据学科需先选档位
      graphLevels.value = result.levels || []
      graphNodes.value = []
      graphEdges.value = []
      graphCategories.value = []
      if (graphLevels.value.length > 0 && !graphLevel.value) {
        // 默认选第一档并自动加载
        graphLevel.value = graphLevels.value[0].level
        await loadGraph()
        return
      }
    } else {
      graphNodes.value = (result.nodes || []) as GraphNode[]
      graphEdges.value = (result.edges || []) as GraphEdge[]
      graphCategories.value = result.categories || []
      graphStatusCounts.value = result.status_counts || null
      // 首次拿到年级信息时，低年级（≤3）默认开启简单模式；之后尊重用户手动选择
      if (!simpleAutoApplied) {
        const grade = (result as { student_grade?: number | null }).student_grade
        if (typeof grade === 'number' && grade > 0 && grade <= 3) {
          graphSimple.value = true
        }
        simpleAutoApplied = true
      }
    }
  } catch (error) {
    console.error('Failed to load knowledge graph:', error)
    ElMessage.error('加载知识图谱失败')
  } finally {
    graphLoading.value = false
  }
}

async function onGraphSubjectChange() {
  graphLevel.value = ''
  graphLevels.value = []
  await loadGraph()
}

function onGraphNodeClick(node: GraphNode) {
  // 点击节点打开详情抽屉（复用列表视图的详情逻辑）
  openDetail({ knowledge_point_id: node.id } as KpProfileItem)
}

watch(viewMode, (mode) => {
  if (mode === 'graph' && graphNodes.value.length === 0) {
    loadGraph()
  }
})

onMounted(() => {
  loadProfiles()
})
</script>

<style scoped>
.knowledge-profile {
  max-width: 1200px;
  margin: 0 auto;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: var(--spacing-4);
  gap: var(--spacing-3);
}

.page-header h2 {
  font-size: var(--font-size-2xl);
  font-weight: 700;
  margin: 0;
  color: var(--text-primary);
}

.graph-filters {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.graph-stat-tip {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.subtitle {
  font-size: 13px;
  color: var(--el-text-color-secondary);
  margin-top: 4px;
}

.stats-row {
  margin: 20px 0 16px;
}

.stat-card {
  text-align: center;
  padding: 18px 12px;
  border-radius: 10px;
  cursor: pointer;
  transition: box-shadow 0.2s, transform 0.2s;
  border: 2px solid transparent;
}

.stat-card:hover {
  transform: translateY(-2px);
}

.stat-card.selected {
  border-color: var(--el-color-primary);
}

.stat-card .stat-value {
  font-size: 28px;
  font-weight: 700;
}

.stat-card .stat-label {
  font-size: 13px;
  margin-top: 4px;
  color: var(--el-text-color-secondary);
}

.stat-card.mastered { background: #f0f9eb; }
.stat-card.mastered .stat-value { color: #67c23a; }

.stat-card.false-mastery { background: #fef0f0; }
.stat-card.false-mastery .stat-value { color: #f56c6c; }

.stat-card.fuzzy { background: #fdf6ec; }
.stat-card.fuzzy .stat-value { color: #e6a23c; }

.stat-card.blank { background: #f4f4f5; }
.stat-card.blank .stat-value { color: #909399; }

.filter-card {
  margin-bottom: 16px;
}

.filter-tip {
  margin-left: 12px;
  font-size: 13px;
  color: var(--el-color-primary);
}

.profile-grid {
  display: grid;
  align-items: start;
  align-content: start;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 14px;
  min-height: 200px;
}

/* P1-5 失败态：整行居中，带重试 */
.load-error {
  grid-column: 1 / -1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 40px 0;
  color: var(--text-secondary);
}
.load-error .el-icon {
  color: var(--color-warning);
}

.advice-empty {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px;
  color: var(--text-secondary);
  font-size: 13px;
  background: color-mix(in srgb, var(--color-danger) 6%, #fff);
  border: 1px dashed var(--color-danger);
  border-radius: 6px;
}

.kp-card {
  background: #fff;
  border-radius: 10px;
  padding: 16px;
  cursor: pointer;
  border-left: 4px solid #dcdfe6;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.06);
  transition: all 0.2s;
}

.kp-card:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.12);
  transform: translateY(-2px);
}

.kp-card.status-mastered { border-left-color: #67c23a; }
.kp-card.status-false_mastery { border-left-color: #f56c6c; }
.kp-card.status-fuzzy { border-left-color: #e6a23c; }
.kp-card.status-blank { border-left-color: #909399; }

.kp-card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

.kp-name {
  font-weight: 600;
  font-size: 15px;
}

.kp-stats {
  display: flex;
  gap: 14px;
  font-size: 13px;
  color: var(--el-text-color-secondary);
  margin-bottom: 8px;
}

.stat-correct { color: #67c23a; }
.stat-wrong { color: #f56c6c; }

.kp-signals {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

/* 详情抽屉 */
.detail-kp-info {
  margin-bottom: 20px;
}

.kp-desc {
  margin-top: 10px;
  font-size: 14px;
  color: var(--el-text-color-secondary);
  line-height: 1.6;
}

.detail-section {
  margin-bottom: 24px;
}

.detail-section h4 {
  font-size: 15px;
  font-weight: 600;
  margin: 0 0 12px;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.section-header h4 {
  margin: 0;
}

.mastery-summary {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}

.mastery-nums {
  display: flex;
  gap: 14px;
  font-size: 14px;
  flex-wrap: wrap;
}

.recent-trend {
  margin-top: 12px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.trend-label {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.trend-dot {
  display: inline-block;
  width: 14px;
  height: 14px;
  border-radius: 50%;
}

.dot-correct { background: #67c23a; }
.dot-wrong { background: #f56c6c; }

.advice-box {
  padding: 14px 16px;
  background: #f0f9eb;
  border-radius: 8px;
  font-size: 14px;
  line-height: 1.8;
  color: #606266;
  white-space: pre-wrap;
}

.quick-actions {
  display: flex;
  gap: 10px;
}

.q-text {
  font-size: 13px;
}

/* 移动端适配 */
@media (max-width: 768px) {
  .page-header {
    flex-direction: column;
    gap: 10px;
  }

  .page-header h2 {
    font-size: 18px;
  }

  .stats-row {
    margin: 14px 0 12px;
  }

  .stats-row :deep(.el-col) {
    width: 50%;
    max-width: 50%;
    flex: 0 0 50%;
    margin-bottom: 12px;
  }

  .stat-card {
    padding: 12px 8px;
  }

  .stat-card .stat-value {
    font-size: 22px;
  }

  .stat-card .stat-label {
    font-size: 12px;
  }

  .profile-grid {
    grid-template-columns: 1fr;
    gap: 10px;
  }

  .quick-actions {
    flex-wrap: wrap;
  }

  .quick-actions .el-button {
    margin-left: 0 !important;
  }

  .knowledge-profile { padding: 0; }
  .page-header { align-items: stretch; margin-bottom: 14px; }
  .page-header h2 { font-family: var(--font-family-display); font-size: 22px; }
  .subtitle { font-size: 12px; line-height: 1.6; }
  .stats-row { margin-bottom: 4px; }
  .stat-card { background: var(--bg-primary) !important; border: 1px solid var(--border-light); border-radius: var(--mobile-card-radius); text-align: left; padding: 14px; box-shadow: none; }
  .stat-card.selected { border-color: var(--color-primary); background: color-mix(in srgb, var(--color-primary) 5%, var(--bg-primary)) !important; }
  .stat-card .stat-value { font-family: var(--font-family-display); }
  .filter-card { border-radius: var(--mobile-card-radius); border-color: var(--border-light); }
  .filter-card :deep(.el-card__body) { display: flex; flex-wrap: wrap; gap: 10px; padding: 14px; }
  .filter-tip { margin-left: 0; font-size: 12px; line-height: 1.5; }
  .kp-card { border: 1px solid var(--border-light); border-left-width: 3px; border-radius: var(--mobile-card-radius); box-shadow: none; }
  .kp-card-header { align-items: flex-start; gap: 8px; }
  .kp-card-header .el-tag { flex-shrink: 0; }
  .kp-name { overflow-wrap: anywhere; line-height: 1.6; }
  .kp-stats { flex-wrap: wrap; gap: 8px 14px; font-size: 12px; }
  .graph-filters { width: 100%; min-width: 0; }
  .graph-filters :deep(.el-select) { flex: 1; min-width: 120px; }
}
</style>
