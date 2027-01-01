<template>
  <div class="class-report">
    <PageHeader
      :title="report.title ? `${report.title} · 班级报告` : '班级作业报告'"
      description="提交概况与高频错题"
    >
      <template #actions>
        <el-button type="primary" @click="exportSheet">导出作业单</el-button>
      </template>
    </PageHeader>

    <div v-loading="loading">
      <div class="summary-grid">
        <StatCard title="学生总数" :value="report.total_students" tone="primary" />
        <StatCard title="已提交" :value="report.submitted_count" tone="info" />
        <StatCard title="提交率" :value="`${report.submission_rate}%`" tone="success" />
        <StatCard title="平均分" :value="report.average_score" tone="accent" />
      </div>

      <PanelCard :title="`高频错题 TOP ${report.top_wrong_questions?.length || 0}`">
        <div v-if="report.top_wrong_questions?.length" class="wrong-questions">
          <div
            v-for="(item, idx) in report.top_wrong_questions"
            :key="item.question_id"
            class="wrong-item"
          >
            <div class="wrong-rank">{{ idx + 1 }}</div>
            <div class="wrong-info">
              <div class="wrong-title">
                第{{ item.order_num || idx + 1 }}题
                <el-tag size="small" type="info">{{ item.question_type === 'choice' ? '选择' : '填空' }}</el-tag>
              </div>
              <div v-if="item.content" class="wrong-content">
                {{ (typeof item.content === 'string' ? item.content : (item.content as any).text || '').length > 60 ? (typeof item.content === 'string' ? item.content : (item.content as any).text || '').slice(0, 60) + '...' : (typeof item.content === 'string' ? item.content : (item.content as any).text || '') }}
              </div>
            </div>
            <div class="wrong-stats">
              <span class="wrong-count">{{ item.wrong_count }}人错</span>
              <span class="wrong-rate">{{ item.wrong_rate }}%</span>
            </div>
          </div>
        </div>
        <el-empty v-else description="暂无错题数据" />
      </PanelCard>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { homeworkApi, type ClassReport } from '@/api/homework'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import StatCard from '@/components/common/StatCard.vue'

const route = useRoute()
const assignmentId = route.params.id as string

const loading = ref(false)
const report = ref<ClassReport>({
  assignment_id: '',
  title: '',
  total_students: 0,
  submitted_count: 0,
  graded_count: 0,
  submission_rate: 0,
  average_score: 0,
  max_score: 100,
  min_score: 0,
  score_distribution: [],
  top_wrong_questions: [],
})

async function loadReport() {
  loading.value = true
  try {
    report.value = await homeworkApi.getClassReport(assignmentId)
  } catch (e) {
    ElMessage.error('加载班级报告失败')
  } finally {
    loading.value = false
  }
}

async function exportSheet() {
  try {
    const blob = await homeworkApi.downloadSheet(assignmentId)
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${report.value.title}_作业单.pdf`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
    ElMessage.success('导出成功')
  } catch (e) {
    ElMessage.error('导出失败，请先生成作业单')
  }
}

onMounted(() => {
  loadReport()
})
</script>

<style scoped>
.class-report {
  max-width: 960px;
  margin: 0 auto;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: var(--spacing-4);
  margin-bottom: var(--spacing-4);
}

.wrong-questions {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.wrong-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  background: color-mix(in srgb, var(--el-color-danger) 8%, var(--bg-primary));
  border-radius: var(--radius-md);
  border-left: 4px solid var(--el-color-danger);
}

.wrong-rank {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--el-color-danger);
  color: var(--text-inverse);
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 600;
  font-size: 14px;
  flex-shrink: 0;
}

.wrong-info {
  flex: 1;
  min-width: 0;
}

.wrong-title {
  font-weight: 600;
  font-size: 14px;
  margin-bottom: 4px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.wrong-content {
  font-size: 13px;
  color: var(--text-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.wrong-stats {
  text-align: right;
  flex-shrink: 0;
}

.wrong-count {
  display: block;
  font-weight: 600;
  color: var(--el-color-danger);
}

.wrong-rate {
  font-size: 12px;
  color: var(--text-tertiary);
}

@media (max-width: 768px) {
  .summary-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
