<template>
  <div class="class-report">
    <PageHeader title="班级学习报告" description="查看班级整体表现与学生成绩排名">
      <template #actions>
        <el-select
          v-model="selectedClassId"
          placeholder="请选择班级"
          style="width: 220px"
          @change="loadReport"
        >
          <el-option
            v-for="cls in classes"
            :key="cls.id"
            :label="cls.name"
            :value="cls.id"
          />
        </el-select>
      </template>
    </PageHeader>

    <template v-if="selectedClassId && report">
      <div class="summary-grid">
        <StatCard title="学生总数" :value="report.summary.total_students" tone="primary" />
        <StatCard title="班级平均分" :value="report.summary.average_score" tone="accent" />
        <StatCard title="作业提交数" :value="report.summary.total_submissions" tone="info" />
        <StatCard title="提交率" :value="`${report.summary.submission_rate}%`" tone="success" />
      </div>

      <PanelCard flush title="学生成绩排名">
        <el-table
          v-if="report.student_rankings.length > 0"
          :data="report.student_rankings"
          stripe
        >
          <el-table-column type="index" label="排名" width="80" />
          <el-table-column prop="student_name" label="学生姓名" />
          <el-table-column label="平均得分" width="150">
            <template #default="{ row }">
              <el-tag :type="row.average_score >= 6 ? 'success' : 'warning'">
                {{ row.average_score }}分
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="submission_count" label="提交作业数" width="120" />
          <el-table-column label="操作" width="100">
            <template #default="{ row }">
              <el-button type="primary" link @click="viewStudentReport(row)">
                查看详情
              </el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-empty v-else description="暂无学生数据" />
      </PanelCard>
    </template>

    <el-empty v-else-if="!selectedClassId" description="请选择班级查看报告" />

    <el-drawer
      v-model="studentDrawerVisible"
      :title="`${currentStudentName} · AI 认知诊断报告`"
      size="min(92vw, 600px)"
    >
      <el-alert
        type="info"
        :closable="false"
        show-icon
        title="学生在结果页点开过的 AI 诊断会显示在这里，可用于了解孩子的认知盲点"
        style="margin-bottom: 14px"
      />
      <DiagnosisReportPanel v-if="currentStudentId" :student-id="currentStudentId" />
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getClassReport, type ClassReport } from '@/api/analytics'
import { getMyClasses } from '@/api/classes'
import DiagnosisReportPanel from '@/components/diagnosis/DiagnosisReportPanel.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import StatCard from '@/components/common/StatCard.vue'

const classes = ref<any[]>([])
const selectedClassId = ref('')
const report = ref<ClassReport | null>(null)
const studentDrawerVisible = ref(false)
const currentStudentId = ref('')
const currentStudentName = ref('')

const loadClasses = async () => {
  try {
    const result = await getMyClasses()
    classes.value = result
    if (classes.value.length > 0) {
      selectedClassId.value = classes.value[0].id
      await loadReport()
    }
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '加载班级列表失败')
  }
}

const loadReport = async () => {
  if (!selectedClassId.value) return

  try {
    report.value = await getClassReport(selectedClassId.value)
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '加载报告失败')
  }
}

const viewStudentReport = (student: any) => {
  currentStudentId.value = student.student_id
  currentStudentName.value = student.student_name || '学生'
  studentDrawerVisible.value = true
}

onMounted(() => {
  loadClasses()
})
</script>

<style scoped>
.class-report {
  max-width: 1280px;
  margin: 0 auto;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: var(--spacing-4);
  margin-bottom: var(--spacing-4);
}

@media (max-width: 900px) {
  .summary-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
