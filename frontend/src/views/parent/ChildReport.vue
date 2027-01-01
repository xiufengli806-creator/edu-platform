<template>
  <div class="child-report">
    <PageHeader :title="`${childName}的学习报告`" />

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
      <el-empty v-else description="暂无成绩数据" />
    </PanelCard>

    <PanelCard title="知识点掌握情况">
      <template #extra>
        <el-tag type="info">薄弱知识点优先</el-tag>
      </template>
      <el-table
        v-if="report.knowledge_mastery.length > 0"
        :data="report.knowledge_mastery"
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
      <el-empty v-else description="暂无知识点数据" />
    </PanelCard>

    <PanelCard title="最近提交">
      <el-table
        v-if="report.recent_submissions.length > 0"
        :data="report.recent_submissions"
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
      </el-table>
      <el-empty v-else description="暂无提交记录" />
    </PanelCard>

    <PanelCard title="AI 认知诊断报告">
      <template #extra>
        <el-tag type="info" size="small">孩子在结果页点开过的诊断会显示在这里</el-tag>
      </template>
      <DiagnosisReportPanel :student-id="studentId" />
    </PanelCard>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getStudentReport, type StudentReport } from '@/api/analytics'
import DiagnosisReportPanel from '@/components/diagnosis/DiagnosisReportPanel.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import StatCard from '@/components/common/StatCard.vue'

const route = useRoute()
const studentId = route.params.studentId as string

const childName = ref('孩子')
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

const loadReport = async () => {
  try {
    report.value = await getStudentReport(studentId)
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '加载报告失败')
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

onMounted(() => {
  loadReport()
})
</script>

<style scoped>
.child-report {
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
  background: linear-gradient(90deg, var(--color-primary), var(--color-success));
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
