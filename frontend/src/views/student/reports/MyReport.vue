<template>
  <div class="my-report">
    <PageHeader title="学习报告" description="从练习结果了解自己的进步" >
      <template #actions>
        <el-button plain @click="$router.push({ name: 'StudentLearningMethods', query: { q: '成绩' } })">查看成绩改进方法</el-button>
      </template>
    </PageHeader>

    <div class="summary-grid">
      <StatCard
        title="已完成作业"
        :value="report.summary.total_assignments"
        tone="primary"
      />
      <StatCard
        title="平均得分"
        :value="report.summary.average_score"
        tone="accent"
      />
      <StatCard
        title="总错题数"
        :value="report.summary.total_mistakes"
        tone="warning"
      />
      <StatCard
        title="错题掌握率"
        :value="`${report.summary.mastery_rate}%`"
        tone="success"
      />
    </div>

    <PanelCard title="成绩趋势">
      <div v-if="report.score_trend.length > 0" class="chart-container">
        <div class="trend-chart">
          <div
            v-for="(item, index) in report.score_trend"
            :key="index"
            class="trend-bar"
          >
            <div class="bar-label">{{ formatDate(item.week) }}</div>
            <div class="bar-wrapper">
              <div
                class="bar-fill"
                :style="{ width: (item.average_score / 10 * 100) + '%' }"
              ></div>
            </div>
            <div class="bar-value">{{ item.average_score }}分</div>
          </div>
        </div>
      </div>
      <EmptyState v-else title="暂无成绩数据" description="完成作业后，这里会展示成绩趋势" />
    </PanelCard>

    <PanelCard title="知识点掌握情况">
      <template #extra>
        <el-tag type="info">薄弱知识点优先</el-tag>
      </template>
      <el-table
        v-if="report.knowledge_mastery.length > 0"
        :data="report.knowledge_mastery"
        class="hide-on-mobile"
        style="width: 100%"
      >
        <el-table-column prop="knowledge_point_name" label="知识点" />
        <el-table-column label="掌握程度" width="200">
          <template #default="{ row }">
            <el-progress
              :percentage="row.mastery_level * 20"
              :status="row.mastery_level >= 3 ? 'success' : 'exception'"
            />
          </template>
        </el-table-column>
        <el-table-column prop="wrong_count" label="错题数" width="100" />
        <el-table-column prop="mastered_count" label="已掌握" width="100" />
        <el-table-column label="掌握率" width="100">
          <template #default="{ row }">
            <el-tag :type="row.mastery_rate >= 60 ? 'success' : 'danger'">
              {{ row.mastery_rate }}%
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
      <EmptyState v-else title="暂无知识点数据" />
      <div v-if="report.knowledge_mastery.length" class="report-mobile-list show-on-mobile">
        <article v-for="item in report.knowledge_mastery" :key="item.knowledge_point_name" class="report-mobile-row">
          <div class="report-row-heading"><strong>{{ item.knowledge_point_name }}</strong><span>{{ item.mastery_rate }}%</span></div>
          <el-progress :percentage="item.mastery_rate" :show-text="false" :color="item.mastery_rate >= 60 ? 'var(--color-success)' : 'var(--color-warning)'" :stroke-width="5" />
          <p>错题 {{ item.wrong_count }} · 已掌握 {{ item.mastered_count }}</p>
        </article>
      </div>
    </PanelCard>

    <PanelCard title="最近提交">
      <el-table
        v-if="report.recent_submissions.length > 0"
        :data="report.recent_submissions"
        class="hide-on-mobile"
        style="width: 100%"
      >
        <el-table-column label="提交时间">
          <template #default="{ row }">
            {{ formatDateTime(row.submitted_at) }}
          </template>
        </el-table-column>
        <el-table-column label="得分">
          <template #default="{ row }">
            <el-tag :type="row.score >= 6 ? 'success' : 'warning'">
              {{ row.score }}分
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100">
          <template #default="{ row }">
            <el-button
              type="primary"
              link
              @click="viewResult(row)"
            >
              查看详情
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <EmptyState v-else title="暂无提交记录" />
      <div v-if="report.recent_submissions.length" class="report-mobile-list show-on-mobile">
        <button v-for="item in report.recent_submissions" :key="item.id" type="button" class="report-submission" @click="viewResult(item)">
          <span><strong>{{ item.score }}分</strong><small>{{ formatDateTime(item.submitted_at) }}</small></span>
          <span class="report-result-link">查看详情 →</span>
        </button>
      </div>
    </PanelCard>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getMyReport, type StudentReport } from '@/api/analytics'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import StatCard from '@/components/common/StatCard.vue'
import EmptyState from '@/components/common/EmptyState.vue'

const router = useRouter()

const report = ref<StudentReport>({
  summary: {
    total_assignments: 0,
    average_score: 0,
    total_mistakes: 0,
    mastered_mistakes: 0,
    mastery_rate: 0,
  },
  knowledge_mastery: [],
  score_trend: [],
  recent_submissions: [],
})

const loading = ref(false)

const loadReport = async () => {
  loading.value = true
  try {
    report.value = await getMyReport()
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '加载报告失败')
  } finally {
    loading.value = false
  }
}

const formatDate = (dateStr: string) => {
  const date = new Date(dateStr)
  return `${date.getMonth() + 1}/${date.getDate()}`
}

const formatDateTime = (dateStr: string | null) => {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return `${date.getMonth() + 1}/${date.getDate()} ${date.getHours()}:${String(date.getMinutes()).padStart(2, '0')}`
}

const viewResult = (submission: any) => {
  router.push(`/student/result/${submission.id}`)
}

onMounted(() => {
  loadReport()
})
</script>

<style scoped>
.my-report {
  padding: var(--spacing-5, 20px);
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: var(--spacing-4, 16px);
  margin-bottom: var(--spacing-5, 20px);
}

.chart-container {
  min-height: 200px;
}

.trend-chart {
  display: flex;
  flex-direction: column;
  gap: 15px;
  padding: 8px 0;
}

.trend-bar {
  display: flex;
  align-items: center;
  gap: 15px;
}

.bar-label {
  width: 80px;
  font-size: 14px;
  color: var(--text-secondary);
}

.bar-wrapper {
  flex: 1;
  height: 24px;
  background: var(--bg-secondary, var(--bg-page));
  border-radius: var(--radius-sm, 4px);
  overflow: hidden;
}

.bar-fill {
  height: 100%;
  background: var(--color-primary);
  border-radius: var(--radius-sm, 4px);
  transition: width 0.3s;
}

.bar-value {
  width: 60px;
  font-size: 14px;
  font-weight: bold;
  color: var(--color-primary);
}

@media (max-width: 768px) {
  .my-report { padding: 0; }
  .summary-grid { gap: 10px; }
  .trend-bar { gap: 8px; }
  .bar-wrapper { height: 10px; border-radius: 8px; }
  .chart-container { min-height: 0; }
  .report-mobile-list { width: 100%; }
  .report-mobile-row { padding: 14px 0; border-bottom: 1px solid var(--border-light); }
  .report-mobile-row:last-child { border-bottom: 0; }
  .report-row-heading { display: flex; justify-content: space-between; gap: 12px; margin-bottom: 10px; font-size: 14px; }
  .report-row-heading strong { min-width: 0; overflow-wrap: anywhere; }
  .report-row-heading span { color: var(--color-primary); }
  .report-mobile-row p { margin: 7px 0 0; font-size: 12px; color: var(--text-tertiary); }
  .report-submission { display: flex; width: 100%; align-items: center; justify-content: space-between; padding: 14px 0; border: 0; border-bottom: 1px solid var(--border-light); background: transparent; font: inherit; text-align: left; color: inherit; }
  .report-submission:last-child { border-bottom: 0; }
  .report-submission strong { display: block; font-size: 18px; }
  .report-submission small { display: block; margin-top: 3px; color: var(--text-tertiary); }
  .report-result-link { font-size: 12px; color: var(--color-primary); }
  .my-report {
    padding: 0;
  }

  .summary-grid {
    grid-template-columns: repeat(2, 1fr);
    gap: 12px;
  }

  .bar-label {
    width: 56px;
    font-size: 12px;
  }

  .bar-value {
    width: 44px;
    font-size: 12px;
  }
}
</style>
