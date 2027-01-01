<template>
  <div class="login-page auth-page">
    <aside class="login-brand" aria-hidden="true">
      <div
        class="brand-mark"
        @pointerdown="startLongPress"
        @pointerup="cancelLongPress"
        @pointerleave="cancelLongPress"
        @pointercancel="cancelLongPress"
        @contextmenu.prevent
      >
        <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M12 2L2 7L12 12L22 7L12 2Z" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M2 17L12 22L22 17" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M2 12L12 17L22 12" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </div>
      <p class="brand-kicker">AI LEARNING STUDIO</p>
      <h1 class="brand-title">墨纸学堂</h1>
      <p class="brand-copy">为教与学准备的清晰工作台——少装饰，多专注。</p>
    </aside>

    <main class="login-panel">
      <div class="login-card">
        <header class="login-header">
          <h2>登录</h2>
          <p class="subtitle">使用账号进入你的学习或教学空间</p>
        </header>

        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          class="login-form"
          label-position="top"
          @submit.prevent="handleLogin"
        >
          <el-form-item label="用户名" prop="username">
            <el-input
              v-model="form.username"
              placeholder="请输入用户名"
              :prefix-icon="User"
              size="large"
            />
          </el-form-item>

          <el-form-item label="密码" prop="password">
            <el-input
              v-model="form.password"
              type="password"
              placeholder="请输入密码"
              :prefix-icon="Lock"
              show-password
              size="large"
            />
          </el-form-item>

          <el-form-item>
            <el-button
              type="primary"
              native-type="submit"
              :loading="authStore.loading"
              class="login-btn"
              size="large"
            >
              {{ authStore.loading ? '登录中...' : '登 录' }}
            </el-button>
          </el-form-item>

          <div class="login-footer">
            <span>还没有账号？</span>
            <el-link type="primary" @click="goToRegister" class="register-link">
              立即注册
            </el-link>
          </div>
        </el-form>

        <!--
          测试模式面板：默认不渲染。
          开启方式：① 长按左上角品牌标识 800ms；② 访问 /login?debug=1（状态会写入 localStorage）。
          点任意账号 = 预填账号密码并立即提交登录。
        -->
        <section v-if="testMode" class="test-panel" aria-label="测试账号">
          <header class="test-panel-head">
            <span class="test-badge">测试模式</span>
            <el-link :underline="false" class="test-close" @click="disableTestMode">关闭</el-link>
          </header>
          <p class="test-hint">
            {{ testModeHint }}
          </p>
          <div class="test-accounts">
            <button
              v-for="acc in TEST_ACCOUNTS"
              :key="acc.username"
              type="button"
              class="test-account"
              :disabled="authStore.loading"
              @click="loginAs(acc)"
            >
              <span class="ta-role" :class="`role-${acc.role}`">{{ TEST_ROLE_LABELS[acc.role] }}</span>
              <span class="ta-main">
                <span class="ta-name">{{ acc.username }}</span>
                <span class="ta-sub">{{ acc.label }}{{ acc.desc ? ` · ${acc.desc}` : '' }}</span>
              </span>
              <span class="ta-pwd">{{ acc.password }}</span>
            </button>
          </div>
        </section>
      </div>
    </main>
  </div>
</template>

<script setup lang="ts">
import '@/styles/auth.css'
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { User, Lock } from '@element-plus/icons-vue'
import type { FormInstance, FormRules } from 'element-plus'
import { useAuthStore } from '@/store/auth'
import {
  TEST_ACCOUNTS,
  TEST_ROLE_LABELS,
  findTestAccount,
  isTestModeEnabled,
  setTestModeEnabled,
  type TestAccount,
} from '@/config/testAccounts'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()

const formRef = ref<FormInstance>()

const form = reactive({
  username: '',
  password: '',
})

const rules: FormRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
  ],
}

async function handleLogin() {
  await submitLoginForm()
}

function goToRegister() {
  router.push('/register')
}

/* ------------------------------ 测试模式 ------------------------------ */

const LONG_PRESS_MS = 800
const longPressTimer = ref<number | null>(null)
const testMode = ref(isTestModeEnabled())

const testModeHint = computed(() =>
  testMode.value
    ? '点击账号即预填并完成登录，当前环境：' + (import.meta.env.PROD ? '生产构建' : '开发构建')
    : ''
)

/** 长按品牌标识 —— 桌面鼠标与移动端触摸统一走 pointer 事件 */
function startLongPress() {
  cancelLongPress()
  longPressTimer.value = window.setTimeout(() => {
    testMode.value = true
    setTestModeEnabled(true)
    ElMessage.success('测试模式已开启')
  }, LONG_PRESS_MS)
}

function cancelLongPress() {
  if (longPressTimer.value !== null) {
    clearTimeout(longPressTimer.value)
    longPressTimer.value = null
  }
}

function disableTestMode() {
  testMode.value = false
  setTestModeEnabled(false)
  cancelLongPress()
  // 清掉 URL 上的调试参数，避免刷新后又被开启
  if (route.query.debug !== undefined || route.query.account !== undefined) {
    const rest = { ...route.query }
    delete rest.debug
    delete rest.account
    router.replace({ path: route.path, query: rest })
  }
}

/** 预填测试账号并直接提交登录 */
async function loginAs(acc: TestAccount) {
  form.username = acc.username
  form.password = acc.password
  await submitLoginForm()
}

/** 跳过 blur 校验时机，直接走一次完整提交 */
async function submitLoginForm() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  try {
    await authStore.login(form)
    ElMessage.success('登录成功')
    router.push('/')
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '登录失败')
  }
}

onBeforeUnmount(cancelLongPress)

// /login?debug=1 开启面板；/login?debug=1&account=student1 直接登录学生端
// 放到 mounted 之后，确保 el-form 已注册、validate() 可用
onMounted(() => {
  if (route.query.debug === '1' || route.query.test === '1') {
    testMode.value = true
    setTestModeEnabled(true)
  }
  if (testMode.value && typeof route.query.account === 'string') {
    const acc = findTestAccount(route.query.account)
    if (acc) {
      loginAs(acc)
    } else {
      ElMessage.warning(`未知测试账号：${route.query.account}`)
    }
  }
})
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  min-height: 100dvh;
  display: grid;
  grid-template-columns: minmax(280px, 1.05fr) minmax(320px, 0.95fr);
  background: var(--bg-secondary);
}

.login-brand {
  position: relative;
  padding: 48px 56px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  background:
    radial-gradient(ellipse 80% 60% at 20% 20%, color-mix(in srgb, var(--color-primary) 22%, transparent), transparent 60%),
    linear-gradient(165deg, #15202b 0%, #1c2730 55%, #0f766e 160%);
  color: var(--text-inverse);
  overflow: hidden;
}

.login-brand::after {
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
  width: 56px;
  height: 56px;
  margin-bottom: 28px;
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
  width: 28px;
  height: 28px;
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
  margin: 0 0 16px;
  font-size: clamp(2rem, 3.2vw, 2.75rem);
  font-weight: 700;
  line-height: 1.2;
}

.brand-copy {
  position: relative;
  z-index: 1;
  margin: 0;
  max-width: 28rem;
  font-family: var(--font-family-sans);
  font-size: 15px;
  line-height: 1.7;
  opacity: 0.82;
}

.login-panel {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px 24px;
  background:
    linear-gradient(180deg, #f7f3ee 0%, #eef1f4 100%);
}

.login-card {
  width: 100%;
  max-width: 400px;
  padding: 36px 32px;
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-xl);
  box-shadow: var(--shadow-md);
  animation: rise 0.45s ease-out;
}

@keyframes rise {
  from {
    opacity: 0;
    transform: translateY(12px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.login-header {
  margin-bottom: 28px;
}

.login-header h2 {
  margin: 0 0 8px;
  font-size: 1.5rem;
}

.subtitle {
  margin: 0;
  font-size: 14px;
  color: var(--text-secondary);
}

.login-form :deep(.el-form-item) {
  margin-bottom: 20px;
}

.login-form :deep(.el-input__wrapper) {
  border-radius: var(--radius-md);
  box-shadow: none;
  border: 1px solid var(--border-base);
  background: var(--bg-muted);
}

.login-form :deep(.el-input__wrapper:hover),
.login-form :deep(.el-input__wrapper.is-focus) {
  border-color: var(--color-primary);
}

.login-form :deep(.el-input__inner) {
  height: 46px;
}

.login-btn {
  width: 100%;
  height: 48px;
  font-size: 15px;
  font-weight: 600;
  border-radius: var(--radius-md);
  letter-spacing: 0.06em;
}

.login-footer {
  text-align: center;
  margin-top: 8px;
  padding-top: 20px;
  border-top: 1px solid var(--border-light);
  color: var(--text-secondary);
  font-size: 14px;
}

.register-link {
  font-weight: 600;
  margin-left: 4px;
}

/* 测试模式面板 */
.brand-mark {
  cursor: default;
  user-select: none;
  -webkit-user-select: none;
  -webkit-touch-callout: none;
  transition: transform 0.15s ease, box-shadow 0.15s ease;
}

.brand-mark:active {
  transform: scale(0.97);
}

.test-panel {
  margin-top: 20px;
  padding: 16px 16px 12px;
  border: 1px dashed var(--color-primary);
  border-radius: var(--radius-md);
  background: color-mix(in srgb, var(--color-primary) 6%, var(--bg-primary));
}

.test-panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.test-badge {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--color-primary);
}

.test-close {
  font-size: 12px;
  color: var(--text-secondary);
}

.test-hint {
  margin: 0 0 12px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--text-secondary);
}

.test-accounts {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.test-account {
  display: grid;
  grid-template-columns: auto 1fr auto;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid var(--border-base);
  border-radius: var(--radius-md);
  background: var(--bg-primary);
  font-family: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}

.test-account:hover:not(:disabled) {
  border-color: var(--color-primary);
  background: color-mix(in srgb, var(--color-primary) 8%, var(--bg-primary));
}

.test-account:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.ta-role {
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11px;
  background: var(--bg-muted);
  color: var(--text-secondary);
}

.ta-role.role-student {
  background: color-mix(in srgb, var(--color-success) 16%, var(--bg-primary));
  color: var(--color-success);
}

.ta-main {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.ta-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.ta-sub {
  font-size: 11px;
  color: var(--text-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ta-pwd {
  font-family: var(--font-family-mono);
  font-size: 11px;
  color: var(--text-secondary);
}

@media (max-width: 900px) {
  .login-page {
    grid-template-columns: 1fr;
  }

  .login-brand {
    padding: 32px 24px 28px;
    min-height: auto;
  }

  .brand-title {
    font-size: 1.75rem;
  }

  .brand-copy {
    display: none;
  }

  .login-panel {
    align-items: flex-start;
    padding: 24px 16px calc(24px + env(safe-area-inset-bottom));
  }

  .login-card {
    padding: 28px 22px;
  }
}
</style>
