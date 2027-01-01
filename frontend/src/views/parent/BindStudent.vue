<template>
  <div class="bind-student">
    <PageHeader title="绑定学生" description="绑定孩子账号后可查看学习报告" />

    <PanelCard title="添加孩子账号">
      <el-form :inline="true" @submit.prevent="handleBind">
        <el-form-item label="学生用户名">
          <el-input
            v-model="studentUsername"
            placeholder="请输入学生的用户名"
            clearable
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleBind" :loading="binding">
            绑定
          </el-button>
        </el-form-item>
      </el-form>
      <div class="bind-tip">
        <el-icon><InfoFilled /></el-icon>
        <span>请输入孩子的用户名进行绑定，绑定后可查看孩子的学习报告</span>
      </div>
    </PanelCard>

    <PanelCard title="已绑定的学生">
      <template #extra>
        <el-tag type="info">{{ children.length }} 人</el-tag>
      </template>

      <el-table
        v-if="children.length > 0"
        :data="children"
        style="width: 100%"
        class="hide-on-mobile"
      >
        <el-table-column prop="name" label="学生姓名" />
        <el-table-column prop="username" label="用户名" />
        <el-table-column prop="total_mistakes" label="错题数" width="100">
          <template #default="{ row }">
            <el-tag :type="row.total_mistakes > 0 ? 'warning' : 'success'">
              {{ row.total_mistakes }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="recent_submissions" label="近期提交" width="100" />
        <el-table-column label="操作" width="180">
          <template #default="{ row }">
            <el-button
              type="primary"
              link
              @click="viewReport(row)"
            >
              查看报告
            </el-button>
            <el-button
              type="danger"
              link
              @click="handleUnbind(row)"
            >
              解绑
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 移动端卡片列表 -->
      <div v-if="children.length > 0" class="mobile-children-list show-on-mobile">
        <div v-for="row in children" :key="row.student_id" class="mobile-child-card">
          <div class="child-info">
            <span class="child-name">{{ row.name }}</span>
            <span class="child-username">@{{ row.username }}</span>
          </div>
          <div class="child-stats">
            <el-tag :type="row.total_mistakes > 0 ? 'warning' : 'success'" size="small">
              错题 {{ row.total_mistakes }}
            </el-tag>
            <span class="stat-text">近期提交 {{ row.recent_submissions }}</span>
          </div>
          <div class="child-actions">
            <el-button type="primary" size="small" @click="viewReport(row)">查看报告</el-button>
            <el-button type="danger" size="small" plain @click="handleUnbind(row)">解绑</el-button>
          </div>
        </div>
      </div>
      <el-empty v-else description="暂未绑定任何学生" />
    </PanelCard>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { InfoFilled } from '@element-plus/icons-vue'
import { getMyChildren, bindStudent, unbindStudent, type ChildInfo } from '@/api/analytics'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'

const router = useRouter()

const studentUsername = ref('')
const binding = ref(false)
const children = ref<ChildInfo[]>([])

const loadChildren = async () => {
  try {
    const result = await getMyChildren()
    children.value = result.children
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '加载失败')
  }
}

const handleBind = async () => {
  if (!studentUsername.value.trim()) {
    ElMessage.warning('请输入学生用户名')
    return
  }

  binding.value = true
  try {
    const result = await bindStudent(studentUsername.value.trim())
    ElMessage.success(`成功绑定 ${result.student?.name || studentUsername.value}`)
    studentUsername.value = ''
    await loadChildren()
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '绑定失败')
  } finally {
    binding.value = false
  }
}

const handleUnbind = async (child: ChildInfo) => {
  try {
    await ElMessageBox.confirm(
      `确定要解除与 ${child.name} 的绑定吗？`,
      '确认解绑',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
      }
    )

    await unbindStudent(child.student_id)
    ElMessage.success('解绑成功')
    await loadChildren()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.response?.data?.detail || '解绑失败')
    }
  }
}

const viewReport = (child: ChildInfo) => {
  router.push(`/parent/report/${child.student_id}`)
}

onMounted(() => {
  loadChildren()
})
</script>

<style scoped>
.bind-student {
  padding: var(--spacing-5, 20px);
}

.bind-tip {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--text-tertiary);
  font-size: 13px;
  margin-top: 10px;
}

.mobile-children-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.mobile-child-card {
  background: var(--bg-secondary, var(--bg-page));
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg, 12px);
  padding: 14px;
}

.child-info {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 8px;
}

.child-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
}

.child-username {
  font-size: 12px;
  color: var(--text-tertiary);
}

.child-stats {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.stat-text {
  font-size: 12px;
  color: var(--text-secondary);
}

.child-actions {
  display: flex;
  gap: 8px;
}

.child-actions .el-button {
  flex: 1;
}

@media (max-width: 768px) {
  .bind-student {
    padding: 0;
  }

  .bind-student :deep(.el-form--inline .el-form-item) {
    width: 100%;
    margin-right: 0;
  }
}
</style>
