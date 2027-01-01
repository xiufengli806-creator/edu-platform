<template>
  <div class="literacy-progress">
    <PageHeader title="识字进度" description="查看班级学生识字掌握情况">
      <template #actions>
        <el-select
          v-model="selectedClassId"
          placeholder="选择班级"
          style="width: 220px"
          @change="loadAll"
        >
          <el-option
            v-for="cls in classes"
            :key="cls.id"
            :label="`${cls.name}（${cls.student_count}人）`"
            :value="cls.id"
          />
        </el-select>
      </template>
    </PageHeader>

    <el-empty v-if="!classes.length && !loading" description="你还没有关联的班级" />

    <el-tabs v-else v-model="activeTab" class="progress-tabs">
      <!-- 班级进度 -->
      <el-tab-pane label="班级进度" name="progress">
        <div v-loading="loading">
          <!-- 汇总卡 -->
          <div v-if="summary" class="summary-grid">
            <StatCard
              title="平均掌握率"
              :value="`${summary.avg_mastery_rate}%`"
              tone="primary"
            />
            <StatCard
              title="已开始识字"
              :value="`${summary.active_count}/${summary.student_count}`"
              tone="success"
            />
            <StatCard
              title="故事读完/总数"
              :value="`${summary.story_finished}/${summary.story_total}`"
              tone="accent"
            />
            <StatCard
              title="字库总字数"
              :value="summary.total_characters"
              tone="info"
            />
          </div>

          <!-- 筛选 -->
          <PanelCard>
            <span class="filter-label">字库年级：</span>
            <el-select v-model="gradeFilter" clearable placeholder="全部年级" style="width: 160px" @change="loadProgress">
              <el-option v-for="g in [1, 2, 3, 4, 5, 6]" :key="g" :label="`${g}年级`" :value="g" />
            </el-select>
          </PanelCard>

          <!-- 学生进度表 -->
          <PanelCard flush title="学生进度">
            <el-table :data="students" stripe>
              <el-table-column prop="real_name" label="学生" width="120" />
              <el-table-column prop="mastery_rate" label="掌握率" min-width="200" sortable>
                <template #default="{ row }">
                  <div class="rate-cell">
                    <el-progress
                      :percentage="row.mastery_rate"
                      :stroke-width="10"
                      :show-text="false"
                      :color="rateColor(row.mastery_rate)"
                      style="flex: 1"
                    />
                    <span class="rate-text">{{ row.mastery_rate }}%</span>
                  </div>
                </template>
              </el-table-column>
              <el-table-column label="已掌握" width="100" align="center">
                <template #default="{ row }">
                  <span class="count mastered">{{ row.mastered }}</span>
                </template>
              </el-table-column>
              <el-table-column label="学习中" width="100" align="center">
                <template #default="{ row }">
                  <span class="count learning">{{ row.learning }}</span>
                </template>
              </el-table-column>
              <el-table-column label="故事阅读" width="120" align="center">
                <template #default="{ row }">
                  {{ row.story_finished }}/{{ row.story_total }}
                </template>
              </el-table-column>
              <el-table-column label="小测" width="140" align="center">
                <template #default="{ row }">
                  <span v-if="row.quiz_count">
                    {{ row.quiz_accuracy }}%
                    <span class="quiz-count">（{{ row.quiz_count }}次）</span>
                  </span>
                  <span v-else class="muted">未测</span>
                </template>
              </el-table-column>
              <el-table-column label="最近活跃" width="160">
                <template #default="{ row }">
                  <span v-if="row.last_active_at">{{ formatDate(row.last_active_at) }}</span>
                  <span v-else class="muted">-</span>
                </template>
              </el-table-column>
            </el-table>
          </PanelCard>
        </div>
      </el-tab-pane>

      <!-- 故事审核 -->
      <el-tab-pane :label="`故事审核（${stories.length}）`" name="stories">
        <div v-loading="storiesLoading">
          <el-alert
            type="info"
            :closable="false"
            show-icon
            class="review-tip"
          >
            故事由 AI 生成，如内容不适合可下架，下架后学生端不再展示。
          </el-alert>

          <PanelCard flush title="故事列表">
            <el-table :data="stories" stripe>
              <el-table-column prop="student_name" label="学生" width="110" />
              <el-table-column prop="title" label="标题" min-width="200" show-overflow-tooltip />
              <el-table-column label="生字" min-width="160">
                <template #default="{ row }">
                  <el-tag
                    v-for="char in row.characters_used.slice(0, 6)"
                    :key="char"
                    size="small"
                    class="char-tag"
                  >
                    {{ char }}
                  </el-tag>
                  <span v-if="row.characters_used.length > 6" class="muted">+{{ row.characters_used.length - 6 }}</span>
                </template>
              </el-table-column>
              <el-table-column label="阅读进度" width="120" align="center">
                <template #default="{ row }">{{ row.reading_progress }}%</template>
              </el-table-column>
              <el-table-column label="状态" width="100" align="center">
                <template #default="{ row }">
                  <el-tag v-if="row.is_hidden" type="danger" size="small">已下架</el-tag>
                  <el-tag v-else type="success" size="small">正常</el-tag>
                </template>
              </el-table-column>
              <el-table-column label="创建时间" width="120">
                <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
              </el-table-column>
              <el-table-column label="操作" width="160" fixed="right">
                <template #default="{ row }">
                  <el-button link type="primary" @click="viewStory(row)">查看</el-button>
                  <el-button
                    link
                    :type="row.is_hidden ? 'success' : 'danger'"
                    @click="toggleHidden(row)"
                  >
                    {{ row.is_hidden ? '恢复' : '下架' }}
                  </el-button>
                </template>
              </el-table-column>
            </el-table>
          </PanelCard>
        </div>
      </el-tab-pane>
    </el-tabs>

    <!-- 故事全文 -->
    <el-dialog v-model="storyDialogVisible" :title="activeStory?.title || '故事详情'" width="640px">
      <div v-if="activeStory" class="story-view">
        <div class="story-meta">
          <el-tag size="small">{{ activeStory.student_name }}</el-tag>
          <el-tag size="small" type="info">{{ formatDate(activeStory.created_at) }}</el-tag>
        </div>
        <div v-if="activeStory.image_svg" class="story-svg" v-html="activeStory.image_svg" />
        <p v-for="(para, index) in storyParagraphs" :key="index" class="story-para">{{ para }}</p>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  getTeacherLiteracyClasses,
  getClassLiteracyProgress,
  getClassStories,
  setStoryHidden,
} from '@/api/characters'
import type {
  ClassProgressResponse,
  ClassProgressStudent,
  TeacherClassOption,
  TeacherStoryItem,
} from '@/api/characters'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import StatCard from '@/components/common/StatCard.vue'

const loading = ref(false)
const storiesLoading = ref(false)
const activeTab = ref('progress')

const classes = ref<TeacherClassOption[]>([])
const selectedClassId = ref('')
const gradeFilter = ref<number | undefined>()

const summary = ref<ClassProgressResponse['summary']>(null)
const students = ref<ClassProgressStudent[]>([])
const stories = ref<TeacherStoryItem[]>([])

const storyDialogVisible = ref(false)
const activeStory = ref<TeacherStoryItem | null>(null)

const storyParagraphs = computed(() => {
  if (!activeStory.value) return []
  // 去掉【】标注，教师阅读原文更清爽
  return activeStory.value.content
    .replace(/【([^】]+)】/g, '$1')
    .split('\n')
    .map((p) => p.trim())
    .filter(Boolean)
})

function rateColor(rate: number) {
  if (rate >= 60) return 'var(--color-success)'
  if (rate >= 30) return 'var(--color-warning)'
  return 'var(--color-danger)'
}

function formatDate(value: string | null) {
  if (!value) return '-'
  return new Date(value).toLocaleDateString('zh-CN')
}

async function loadClasses() {
  try {
    classes.value = await getTeacherLiteracyClasses()
    if (classes.value.length && !selectedClassId.value) {
      selectedClassId.value = classes.value[0].id
    }
  } catch (error) {
    console.error('Failed to load classes:', error)
  }
}

async function loadProgress() {
  if (!selectedClassId.value) return
  loading.value = true
  try {
    const data = await getClassLiteracyProgress(selectedClassId.value, gradeFilter.value)
    summary.value = data.summary
    students.value = data.students
  } catch (error) {
    console.error('Failed to load class progress:', error)
    ElMessage.error('加载班级进度失败')
  } finally {
    loading.value = false
  }
}

async function loadStories() {
  if (!selectedClassId.value) return
  storiesLoading.value = true
  try {
    stories.value = await getClassStories(selectedClassId.value)
  } catch (error) {
    console.error('Failed to load class stories:', error)
  } finally {
    storiesLoading.value = false
  }
}

async function loadAll() {
  await Promise.all([loadProgress(), loadStories()])
}

function viewStory(row: TeacherStoryItem) {
  activeStory.value = row
  storyDialogVisible.value = true
}

async function toggleHidden(row: TeacherStoryItem) {
  const next = !row.is_hidden
  if (next) {
    try {
      await ElMessageBox.confirm(
        `确定下架《${row.title || '未命名故事'}》吗？学生将无法再看到这篇故事。`,
        '确认下架',
        { type: 'warning' }
      )
    } catch {
      return
    }
  }

  try {
    await setStoryHidden(row.id, next)
    row.is_hidden = next
    ElMessage.success(next ? '已下架' : '已恢复')
  } catch (error) {
    ElMessage.error('操作失败')
  }
}

onMounted(async () => {
  await loadClasses()
  await loadAll()
})
</script>

<style scoped>
.literacy-progress {
  padding: var(--spacing-5);
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: var(--spacing-4);
  margin-bottom: var(--spacing-4);
}

.summary-grid :deep(.stat-card__icon:empty) {
  display: none;
}

.filter-label {
  font-size: var(--font-size-sm);
  color: var(--text-secondary);
  margin-right: 6px;
}

.rate-cell {
  display: flex;
  align-items: center;
  gap: 10px;
}

.rate-text {
  font-size: var(--font-size-sm);
  color: var(--text-secondary);
  width: 46px;
  text-align: right;
}

.count {
  font-weight: 600;
}

.count.mastered {
  color: var(--color-success);
}

.count.learning {
  color: var(--color-warning);
}

.quiz-count {
  font-size: var(--font-size-xs);
  color: var(--text-tertiary);
}

.muted {
  color: var(--text-tertiary);
}

.review-tip {
  margin-bottom: var(--spacing-4);
}

.char-tag {
  margin-right: 4px;
}

/* 故事全文 */
.story-view {
  max-height: 60vh;
  overflow-y: auto;
}

.story-meta {
  display: flex;
  gap: 8px;
  margin-bottom: 14px;
}

.story-svg {
  text-align: center;
  margin-bottom: 14px;
}

.story-svg :deep(svg) {
  width: 140px;
  height: 140px;
}

.story-para {
  font-size: var(--font-size-base);
  line-height: 1.9;
  color: var(--text-primary);
  margin: 0 0 10px;
  text-indent: 2em;
}

@media (max-width: 1024px) {
  .summary-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 640px) {
  .summary-grid {
    grid-template-columns: 1fr;
  }
}
</style>
