<template>
  <div class="profile-container">
    <PageHeader title="个人资料" description="查看与维护账号信息" />

    <div class="profile-header">
      <div class="profile-avatar">
        {{ authStore.user?.username?.charAt(0).toUpperCase() }}
      </div>
      <div class="profile-info">
        <p class="profile-eyebrow">我的学习账号</p>
        <h2>{{ authStore.user?.real_name || authStore.user?.username }}</h2>
        <el-tag :type="roleTagType" size="large">{{ roleLabel }}</el-tag>
      </div>
    </div>

    <PanelCard>
      <template #header>
        <h2 class="card-title">个人信息</h2>
      </template>
      <template #extra>
        <el-button type="primary" @click="isEditing = !isEditing" :icon="isEditing ? undefined : Edit">
          {{ isEditing ? '取消' : '编辑' }}
        </el-button>
      </template>

      <dl v-if="!isEditing" class="account-details">
        <div><dt>用户名</dt><dd>{{ authStore.user?.username }}</dd></div>
        <div><dt>角色</dt><dd>{{ roleLabel }}</dd></div>
        <div><dt>真实姓名</dt><dd>{{ authStore.user?.real_name || '未填写' }}</dd></div>
        <div><dt>邮箱</dt><dd>{{ authStore.user?.email || '未填写' }}</dd></div>
        <div><dt>手机号</dt><dd>{{ authStore.user?.phone || '未填写' }}</dd></div>
      </dl>
      <el-form
        v-show="isEditing"
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        :disabled="!isEditing"
        class="profile-form"
      >
        <el-row :gutter="24">
          <el-col :span="12">
            <el-form-item label="用户名">
              <el-input :model-value="authStore.user?.username" disabled size="large">
                <template #prefix>
                  <el-icon><User /></el-icon>
                </template>
              </el-input>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="角色">
              <el-input :model-value="roleLabel" disabled size="large">
                <template #prefix>
                  <el-icon><Avatar /></el-icon>
                </template>
              </el-input>
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="24">
          <el-col :span="12">
            <el-form-item label="邮箱" prop="email">
              <el-input v-model="form.email" placeholder="请输入邮箱" size="large">
                <template #prefix>
                  <el-icon><Message /></el-icon>
                </template>
              </el-input>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="手机号" prop="phone">
              <el-input v-model="form.phone" placeholder="请输入手机号" size="large">
                <template #prefix>
                  <el-icon><Phone /></el-icon>
                </template>
              </el-input>
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="24">
          <el-col :span="12">
            <el-form-item label="真实姓名" prop="real_name">
              <el-input v-model="form.real_name" placeholder="请输入真实姓名" size="large">
                <template #prefix>
                  <el-icon><UserFilled /></el-icon>
                </template>
              </el-input>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="新密码" prop="password">
              <el-input
                v-model="form.password"
                type="password"
                placeholder="不修改请留空"
                show-password
                size="large"
              >
                <template #prefix>
                  <el-icon><Lock /></el-icon>
                </template>
              </el-input>
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item v-if="isEditing" class="form-actions">
          <el-button type="primary" :loading="loading" @click="handleSave" size="large">
            保存修改
          </el-button>
        </el-form-item>
      </el-form>
    </PanelCard>

    <PanelCard v-if="accountItems.length">
      <template #header>
        <h2 class="card-title">常用功能</h2>
      </template>
      <div class="action-list">
        <button
          v-for="item in accountItems"
          :key="item.key"
          type="button"
          class="action-item"
          @click="router.push(item.path)"
        >
          <el-icon class="action-icon"><component :is="item.icon" /></el-icon>
          <span class="action-label">
            {{ item.label }}
            <span v-if="item.description" class="action-desc">{{ item.description }}</span>
          </span>
          <span class="action-arrow">›</span>
        </button>
      </div>
    </PanelCard>

    <PanelCard>
      <button type="button" class="action-item" @click="router.push('/settings')">
        <el-icon class="action-icon"><Setting /></el-icon>
        <span class="action-label">设置</span>
        <span class="action-arrow">›</span>
      </button>
    </PanelCard>

    <div class="mobile-logout show-on-mobile">
      <el-button type="danger" plain size="large" @click="handleLogout">
        退出登录
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { User, Lock, Message, Phone, UserFilled, Avatar, Edit, Setting } from '@element-plus/icons-vue'
import type { FormInstance, FormRules } from 'element-plus'
import { useAuthStore } from '@/store/auth'
import { getGroupItems } from '@/config/mobileNav'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'

const router = useRouter()
const authStore = useAuthStore()

const formRef = ref<FormInstance>()
const isEditing = ref(false)
const loading = ref(false)

// 「作业」与「知识讲解」已从 account 分组并入首页的「效率工具」组，account 组现为空，下方「常用功能」PanelCard 依 v-if 自动隐藏。
const accountItems = computed(() => getGroupItems('account', authStore.user?.role))

const form = reactive({
  email: '',
  phone: '',
  real_name: '',
  password: '',
})

const rules: FormRules = {
  email: [
    { type: 'email', message: '请输入正确的邮箱地址', trigger: 'blur' },
  ],
  password: [
    { min: 6, max: 100, message: '密码长度为6-100个字符', trigger: 'blur' },
  ],
}

const roleLabel = computed(() => {
  const roleMap: Record<string, string> = {
    student: '学生',
    teacher: '教师',
    parent: '家长',
    admin: '管理员',
  }
  return roleMap[authStore.user?.role || ''] || '未知'
})

const roleTagType = computed(() => {
  const typeMap: Record<string, 'success' | 'warning' | 'info' | 'danger'> = {
    student: 'success',
    teacher: 'warning',
    parent: 'info',
    admin: 'danger',
  }
  return typeMap[authStore.user?.role || ''] || 'info'
})

onMounted(() => {
  if (authStore.user) {
    form.email = authStore.user.email || ''
    form.phone = authStore.user.phone || ''
    form.real_name = authStore.user.real_name || ''
  }
})

async function handleSave() {
  const valid = await formRef.value?.validate()
  if (!valid) return

  loading.value = true
  try {
    const updateData: any = {
      email: form.email || undefined,
      phone: form.phone || undefined,
      real_name: form.real_name || undefined,
    }

    if (form.password) {
      updateData.password = form.password
    }

    await authStore.updateProfile(updateData)
    ElMessage.success('保存成功')
    isEditing.value = false
    form.password = ''
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '保存失败')
  } finally {
    loading.value = false
  }
}

async function handleLogout() {
  try {
    await ElMessageBox.confirm('确定要退出登录吗？', '提示', {
      type: 'warning',
      confirmButtonText: '退出',
      cancelButtonText: '取消',
    })
    authStore.logout()
    router.push('/login')
  } catch {
    // 用户取消
  }
}
</script>

<style scoped>
.profile-container {
  max-width: 800px;
  margin: 0 auto;
}

.profile-header {
  background: color-mix(in srgb, var(--color-primary) 5%, var(--bg-primary));
  border: 1px solid var(--border-light);
  border-radius: var(--radius-xl);
  padding: 28px 32px;
  margin-bottom: var(--spacing-4);
  display: flex;
  align-items: center;
  gap: 20px;
}

.profile-avatar {
  width: 72px;
  height: 72px;
  background: var(--color-primary);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28px;
  font-weight: 700;
  color: var(--text-inverse);
  border: 2px solid color-mix(in srgb, var(--text-inverse) 30%, transparent);
  flex-shrink: 0;
}

.profile-info h2 {
  color: var(--text-primary);
  font-size: 22px;
  font-weight: 700;
  margin: 0 0 8px;
}

.profile-info { min-width: 0; }
.profile-info h2 { overflow-wrap: anywhere; font-family: var(--font-family-display); }
.profile-eyebrow { margin: 0 0 5px; font-size: 11px; color: var(--text-tertiary); }
.account-details { margin: 0; }
.account-details > div { display: flex; align-items: baseline; justify-content: space-between; gap: 20px; padding: 14px 0; border-bottom: 1px solid var(--border-light); }
.account-details > div:last-child { border-bottom: 0; }
.account-details dt { flex: 0 0 auto; font-size: 13px; color: var(--text-tertiary); }
.account-details dd { margin: 0; text-align: right; font-size: 14px; color: var(--text-primary); overflow-wrap: anywhere; min-width: 0; }

.card-title {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary);
}

.profile-form :deep(.el-form-item__label) {
  font-weight: 500;
  color: var(--text-secondary);
}

.profile-form :deep(.el-input__wrapper) {
  border-radius: var(--radius-md);
}

.form-actions {
  margin-top: 24px;
  padding-top: 20px;
  border-top: 1px solid var(--border-light);
}

.action-item {
  display: flex;
  align-items: center;
  width: 100%;
  min-height: 44px;
  padding: 6px 0;
  cursor: pointer;
  border: none;
  background: transparent;
  font: inherit;
  color: inherit;
  text-align: left;
}

.action-icon {
  margin-right: 12px;
  color: var(--color-primary);
  font-size: 18px;
}

.action-label {
  flex: 1;
  font-size: 15px;
  font-weight: 500;
  color: var(--text-primary);
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.action-desc {
  font-size: 12px;
  font-weight: 400;
  color: var(--text-tertiary);
}

.action-list .action-item + .action-item {
  margin-top: 6px;
  padding-top: 10px;
  border-top: 1px solid var(--border-light);
}

.action-arrow {
  font-size: 20px;
  color: var(--text-tertiary);
}

.mobile-logout {
  margin-top: 20px;
}

.mobile-logout .el-button {
  width: 100%;
}

@media (max-width: 768px) {
  .profile-header {
    padding: 20px;
    gap: 16px;
    border-radius: var(--mobile-card-radius);
  }

  .profile-avatar {
    width: 56px;
    height: 56px;
    font-size: 22px;
  }

  .profile-info h2 {
    font-size: 18px;
  }

  .profile-form :deep(.el-row) {
    display: block;
  }

  .profile-form :deep(.el-col) {
    width: 100%;
    max-width: 100%;
    flex: 0 0 100%;
  }
  .form-actions .el-button { width: 100%; }
  .mobile-logout { margin-top: 14px; }
  .account-details > div { padding: 11px 0; }
  .profile-header { padding: 16px; }
}
</style>
