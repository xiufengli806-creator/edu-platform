<template>
  <div class="user-list-page">
    <PageHeader title="用户管理" description="创建、检索与维护平台账号">
      <template #actions>
        <el-button type="primary" @click="showCreateDialog" :icon="Plus">
          新建用户
        </el-button>
      </template>
    </PageHeader>

    <PanelCard flat>
      <FilterBar :loading="loading" @search="searchUsers" @reset="resetFilters">
        <el-form :inline="true" :model="filters" class="filter-form">
        <el-form-item label="用户名">
          <el-input v-model="filters.username" placeholder="搜索用户名" clearable @keyup.enter="searchUsers" />
        </el-form-item>
        <el-form-item label="角色">
          <el-select v-model="filters.role" placeholder="全部角色" clearable>
            <el-option label="学生" value="student" />
            <el-option label="教师" value="teacher" />
            <el-option label="家长" value="parent" />
            <el-option label="管理员" value="admin" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filters.is_active" placeholder="全部状态" clearable>
            <el-option label="启用" :value="true" />
            <el-option label="禁用" :value="false" />
          </el-select>
        </el-form-item>
      </el-form>
      </FilterBar>
    </PanelCard>

    <PanelCard flat flush aria-label="用户列表">
      <div v-loading="loading" class="list-state-shell">
        <EmptyState
          v-if="!loading && loadError"
          variant="error"
          :description="loadError"
          action-label="重新加载"
          @action="loadUsers"
        />
        <EmptyState
          v-else-if="!loading && users.length === 0"
          :variant="hasActiveFilters ? 'search' : 'empty'"
          :title="hasActiveFilters ? '没有匹配的用户' : '还没有用户'"
          :description="hasActiveFilters ? '请调整筛选条件或重置后再试。' : '新建用户后，可在这里统一维护账号。'"
          :action-label="hasActiveFilters ? '清除筛选' : '新建用户'"
          @action="hasActiveFilters ? resetFilters() : showCreateDialog()"
        />
      <el-table v-else-if="users.length > 0" :data="users" stripe>
        <el-table-column prop="username" label="用户名" min-width="120" />
        <el-table-column prop="real_name" label="姓名" min-width="100" />
        <el-table-column prop="email" label="邮箱" min-width="180" />
        <el-table-column prop="phone" label="手机号" min-width="120" />
        <el-table-column label="角色" width="100">
          <template #default="{ row }">
            <el-tag :type="getRoleTagType(row.role)" size="small">{{ getRoleLabel(row.role) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'" size="small">
              {{ row.is_active ? '启用' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link @click="showEditDialog(row)">编辑</el-button>
            <el-button type="danger" link @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div v-if="users.length > 0" class="pagination-wrapper">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.pageSize"
          :total="pagination.total"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="loadUsers"
          @current-change="loadUsers"
        />
      </div>
      </div>
    </PanelCard>

    <!-- Create/Edit Dialog -->
    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? '编辑用户' : '新建用户'"
      width="500px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="form.username" :disabled="isEdit" placeholder="请输入用户名" />
        </el-form-item>
        <el-form-item v-if="!isEdit" label="密码" prop="password">
          <el-input v-model="form.password" type="password" placeholder="请输入密码" show-password />
        </el-form-item>
        <el-form-item label="姓名" prop="real_name">
          <el-input v-model="form.real_name" placeholder="请输入姓名" />
        </el-form-item>
        <el-form-item label="邮箱" prop="email">
          <el-input v-model="form.email" placeholder="请输入邮箱" />
        </el-form-item>
        <el-form-item label="手机号" prop="phone">
          <el-input v-model="form.phone" placeholder="请输入手机号" />
        </el-form-item>
        <el-form-item label="角色" prop="role">
          <el-select v-model="form.role" placeholder="请选择角色">
            <el-option label="学生" value="student" />
            <el-option label="教师" value="teacher" />
            <el-option label="家长" value="parent" />
            <el-option label="管理员" value="admin" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="form.is_active" active-text="启用" inactive-text="禁用" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import type { FormInstance, FormRules } from 'element-plus'
import { usersApi, type User, type UserCreate, type UserUpdate } from '@/api/users'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import FilterBar from '@/components/common/FilterBar.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import { confirmAction } from '@/composables/useConfirmAction'

const loading = ref(false)
const loadError = ref('')
const submitting = ref(false)
const users = ref<User[]>([])
const dialogVisible = ref(false)
const isEdit = ref(false)
const editingId = ref('')
const formRef = ref<FormInstance>()

const filters = reactive({
  username: '',
  role: '',
  is_active: undefined as boolean | undefined,
})

const pagination = reactive({
  page: 1,
  pageSize: 10,
  total: 0,
})

const hasActiveFilters = computed(() => Boolean(filters.username || filters.role || filters.is_active !== undefined))

const form = reactive({
  username: '',
  password: '',
  real_name: '',
  email: '',
  phone: '',
  role: 'student' as string,
  is_active: true,
})

const rules: FormRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 3, max: 50, message: '用户名长度为3-50个字符', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, max: 100, message: '密码长度为6-100个字符', trigger: 'blur' },
  ],
  role: [{ required: true, message: '请选择角色', trigger: 'change' }],
  email: [{ type: 'email', message: '请输入正确的邮箱地址', trigger: 'blur' }],
}

onMounted(() => {
  loadUsers()
})

async function loadUsers() {
  loading.value = true
  loadError.value = ''
  try {
    const res = await usersApi.getList({
      page: pagination.page,
      page_size: pagination.pageSize,
      ...filters,
    })
    users.value = res.items
    pagination.total = res.total
  } catch (error: any) {
    loadError.value = error.response?.data?.detail || '暂时无法获取用户列表，请稍后重试。'
  } finally {
    loading.value = false
  }
}

function searchUsers() {
  pagination.page = 1
  loadUsers()
}

function resetFilters() {
  filters.username = ''
  filters.role = ''
  filters.is_active = undefined
  pagination.page = 1
  loadUsers()
}

function showCreateDialog() {
  isEdit.value = false
  editingId.value = ''
  Object.assign(form, {
    username: '',
    password: '',
    real_name: '',
    email: '',
    phone: '',
    role: 'student',
    is_active: true,
  })
  dialogVisible.value = true
}

function showEditDialog(user: User) {
  isEdit.value = true
  editingId.value = user.id
  Object.assign(form, {
    username: user.username,
    password: '',
    real_name: user.real_name || '',
    email: user.email || '',
    phone: user.phone || '',
    role: user.role,
    is_active: user.is_active,
  })
  dialogVisible.value = true
}

async function handleSubmit() {
  const valid = await formRef.value?.validate()
  if (!valid) return

  submitting.value = true
  try {
    if (isEdit.value) {
      const data: UserUpdate = {
        real_name: form.real_name || undefined,
        email: form.email || undefined,
        phone: form.phone || undefined,
        role: form.role as any,
        is_active: form.is_active,
      }
      if (form.password) {
        data.password = form.password
      }
      await usersApi.update(editingId.value, data)
      ElMessage.success('已更新用户')
    } else {
      const data: UserCreate = {
        username: form.username,
        password: form.password,
        real_name: form.real_name || undefined,
        email: form.email || undefined,
        phone: form.phone || undefined,
        role: form.role as any,
        is_active: form.is_active,
      }
      await usersApi.create(data)
      ElMessage.success('已创建用户')
    }
    dialogVisible.value = false
    loadUsers()
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '操作失败')
  } finally {
    submitting.value = false
  }
}

async function handleDelete(user: User) {
  try {
    await confirmAction({
      title: '删除用户',
      message: `删除用户“${user.username}”后，该账号将无法登录，且此操作不可撤销。`,
      confirmButtonText: '删除用户',
      danger: true,
    })
    await usersApi.delete(user.id)
    ElMessage.success('已删除用户')
    loadUsers()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.response?.data?.detail || '删除失败')
    }
  }
}

function getRoleLabel(role: string) {
  const map: Record<string, string> = {
    student: '学生',
    teacher: '教师',
    parent: '家长',
    admin: '管理员',
  }
  return map[role] || role
}

function getRoleTagType(role: string): 'success' | 'warning' | 'info' | 'danger' {
  const map: Record<string, 'success' | 'warning' | 'info' | 'danger'> = {
    student: 'success',
    teacher: 'warning',
    parent: 'info',
    admin: 'danger',
  }
  return map[role] || 'info'
}

function formatDate(date: string) {
  return new Date(date).toLocaleString('zh-CN')
}
</script>

<style scoped>
.user-list-page {
  max-width: 1280px;
  margin: 0 auto;
}

.filter-form :deep(.el-form-item) {
  margin-bottom: 0;
}

.list-state-shell {
  min-height: 160px;
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  padding: 14px 18px;
  border-top: 1px solid var(--border-light);
}
</style>
