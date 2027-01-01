<template>
  <div class="register-page auth-page">
    <aside class="register-brand" aria-hidden="true">
      <div class="brand-mark">
        <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M12 2L2 7L12 12L22 7L12 2Z" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M2 17L12 22L22 17" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M2 12L12 17L22 12" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </div>
      <p class="brand-kicker">AI LEARNING STUDIO</p>
      <h1 class="brand-title">墨纸学堂</h1>
      <p class="brand-copy">创建账号后即可按角色进入教学工作台或学习空间。</p>
    </aside>

    <main class="register-panel">
      <div class="register-card">
        <header class="register-header">
          <h2>创建账号</h2>
          <p class="subtitle">填写基本信息，约一分钟完成</p>
        </header>

        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          class="register-form"
          label-position="top"
          @submit.prevent="handleRegister"
        >
          <el-row :gutter="16">
            <el-col :span="12">
              <el-form-item label="用户名" prop="username">
                <el-input
                  v-model="form.username"
                  placeholder="用户名"
                  :prefix-icon="User"
                  size="large"
                />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="账号角色" prop="role">
                <el-select v-model="form.role" placeholder="选择角色" size="large" style="width: 100%">
                  <el-option label="学生" value="student">
                    <div class="role-option">
                      <el-icon><Reading /></el-icon>
                      <span>学生</span>
                    </div>
                  </el-option>
                  <el-option label="教师" value="teacher">
                    <div class="role-option">
                      <el-icon><UserFilled /></el-icon>
                      <span>教师</span>
                    </div>
                  </el-option>
                  <el-option label="家长" value="parent">
                    <div class="role-option">
                      <el-icon><Avatar /></el-icon>
                      <span>家长</span>
                    </div>
                  </el-option>
                </el-select>
              </el-form-item>
            </el-col>
          </el-row>

          <el-form-item label="密码" prop="password">
            <el-input
              v-model="form.password"
              type="password"
              placeholder="密码"
              :prefix-icon="Lock"
              show-password
              size="large"
            />
          </el-form-item>

          <el-form-item label="确认密码" prop="confirmPassword">
            <el-input
              v-model="form.confirmPassword"
              type="password"
              placeholder="确认密码"
              :prefix-icon="Lock"
              show-password
              size="large"
            />
          </el-form-item>

          <el-row :gutter="16">
            <el-col :span="12">
              <el-form-item label="邮箱（选填）" prop="email">
                <el-input
                  v-model="form.email"
                  placeholder="邮箱（选填）"
                  :prefix-icon="Message"
                  size="large"
                />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="真实姓名（选填）" prop="real_name">
                <el-input
                  v-model="form.real_name"
                  placeholder="真实姓名（选填）"
                  :prefix-icon="User"
                  size="large"
                />
              </el-form-item>
            </el-col>
          </el-row>

          <el-form-item>
            <el-button
              type="primary"
              native-type="submit"
              :loading="authStore.loading"
              class="register-btn"
              size="large"
            >
              {{ authStore.loading ? '注册中...' : '立即注册' }}
            </el-button>
          </el-form-item>

          <div class="register-footer">
            <span>已有账号？</span>
            <el-link type="primary" @click="goToLogin" class="login-link">
              立即登录
            </el-link>
          </div>
        </el-form>
      </div>
    </main>
  </div>
</template>

<script setup lang="ts">
import '@/styles/auth.css'
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { User, Lock, Message, Reading, UserFilled, Avatar } from '@element-plus/icons-vue'
import type { FormInstance, FormRules } from 'element-plus'
import { useAuthStore } from '@/store/auth'
import type { UserRole } from '@/types'

const router = useRouter()
const authStore = useAuthStore()

const formRef = ref<FormInstance>()

const form = reactive({
  username: '',
  password: '',
  confirmPassword: '',
  email: '',
  real_name: '',
  role: 'student' as UserRole,
})

const validateConfirmPassword = (_rule: any, value: string, callback: any) => {
  if (value !== form.password) {
    callback(new Error('两次输入的密码不一致'))
  } else {
    callback()
  }
}

const rules: FormRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 3, max: 50, message: '用户名长度为3-50个字符', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, max: 100, message: '密码长度为6-100个字符', trigger: 'blur' },
  ],
  confirmPassword: [
    { required: true, message: '请确认密码', trigger: 'blur' },
    { validator: validateConfirmPassword, trigger: 'blur' },
  ],
  email: [
    { type: 'email', message: '请输入正确的邮箱地址', trigger: 'blur' },
  ],
  role: [
    { required: true, message: '请选择角色', trigger: 'change' },
  ],
}

async function handleRegister() {
  const valid = await formRef.value?.validate()
  if (!valid) return

  try {
    await authStore.register({
      username: form.username,
      password: form.password,
      email: form.email || undefined,
      real_name: form.real_name || undefined,
      role: form.role,
    })
    ElMessage.success('注册成功，请登录')
    router.push('/login')
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '注册失败')
  }
}

function goToLogin() {
  router.push('/login')
}
</script>

<style scoped>
.register-page {
  min-height: 100vh;
  min-height: 100dvh;
  display: grid;
  grid-template-columns: minmax(260px, 0.9fr) minmax(360px, 1.1fr);
  background: var(--bg-secondary);
}

.register-brand {
  position: relative;
  padding: 48px 48px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  background:
    radial-gradient(ellipse 70% 50% at 30% 10%, color-mix(in srgb, var(--color-accent) 18%, transparent), transparent 55%),
    linear-gradient(165deg, #15202b 0%, #1c2730 60%, #115e59 150%);
  color: var(--text-inverse);
  overflow: hidden;
}

.register-brand::after {
  content: '';
  position: absolute;
  inset: 0;
  background-image: repeating-linear-gradient(
    -12deg,
    transparent,
    transparent 18px,
    color-mix(in srgb, var(--text-inverse) 3%, transparent) 18px,
    color-mix(in srgb, var(--text-inverse) 3%, transparent) 19px
  );
  pointer-events: none;
}

.brand-mark {
  width: 52px;
  height: 52px;
  margin-bottom: 24px;
  border-radius: var(--radius-lg);
  border: 1px solid color-mix(in srgb, var(--text-inverse) 28%, transparent);
  display: flex;
  align-items: center;
  justify-content: center;
  background: color-mix(in srgb, var(--text-inverse) 8%, transparent);
  position: relative;
  z-index: 1;
}

.brand-mark svg {
  width: 26px;
  height: 26px;
}

.brand-kicker {
  position: relative;
  z-index: 1;
  margin: 0 0 10px;
  font-size: 12px;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  opacity: 0.7;
}

.brand-title {
  position: relative;
  z-index: 1;
  margin: 0 0 14px;
  font-size: clamp(1.75rem, 2.8vw, 2.4rem);
}

.brand-copy {
  position: relative;
  z-index: 1;
  margin: 0;
  max-width: 24rem;
  font-family: var(--font-family-sans);
  font-size: 14px;
  line-height: 1.7;
  opacity: 0.82;
}

.register-panel {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 32px 24px;
  background: linear-gradient(180deg, #f7f3ee 0%, #eef1f4 100%);
}

.register-card {
  width: 100%;
  max-width: 480px;
  padding: 32px 28px;
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-xl);
  box-shadow: var(--shadow-md);
}

.register-header {
  margin-bottom: 22px;
}

.register-header h2 {
  margin: 0 0 6px;
  font-size: 1.4rem;
}

.subtitle {
  margin: 0;
  font-size: 13px;
  color: var(--text-secondary);
}

.register-form :deep(.el-form-item) {
  margin-bottom: 16px;
}

.register-form :deep(.el-input__wrapper),
.register-form :deep(.el-select__wrapper) {
  border-radius: var(--radius-md);
  box-shadow: none;
  border: 1px solid var(--border-base);
  background: var(--bg-muted);
}

.register-form :deep(.el-input__wrapper:hover),
.register-form :deep(.el-select__wrapper:hover),
.register-form :deep(.el-input__wrapper.is-focus),
.register-form :deep(.el-select__wrapper.is-focused) {
  border-color: var(--color-primary);
}

.register-form :deep(.el-input__inner) {
  height: 42px;
}

.role-option {
  display: flex;
  align-items: center;
  gap: 8px;
}

.register-btn {
  width: 100%;
  height: 46px;
  font-size: 15px;
  font-weight: 600;
  border-radius: var(--radius-md);
  margin-top: 4px;
}

.register-footer {
  text-align: center;
  margin-top: 8px;
  padding-top: 18px;
  border-top: 1px solid var(--border-light);
  color: var(--text-secondary);
  font-size: 14px;
}

.login-link {
  font-weight: 600;
  margin-left: 4px;
}

@media (max-width: 900px) {
  .register-page {
    grid-template-columns: 1fr;
  }

  .register-brand {
    padding: 28px 22px;
  }

  .brand-copy {
    display: none;
  }

  .register-panel {
    align-items: flex-start;
    padding: 20px 16px calc(20px + env(safe-area-inset-bottom));
  }
}
</style>
