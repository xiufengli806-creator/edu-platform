<template>
  <!-- 教师/管理员在移动端：提示使用电脑端 -->
  <div v-if="isDesktopOnlyRole" class="desktop-only-notice">
    <div class="notice-card">
      <div class="notice-icon">
        <el-icon :size="48"><Monitor /></el-icon>
      </div>
      <h3>请使用电脑端访问</h3>
      <p>教师与管理功能包含复杂的表格与编辑操作，暂不支持移动端，请在电脑浏览器中使用。</p>
      <el-button type="primary" round @click="handleLogout">退出登录</el-button>
    </div>
  </div>

  <div v-else class="mobile-layout" :class="{ 'immersive-episode': isEpisodePage && !isNative }">
    <!-- 顶部标题栏 -->
    <header v-show="!hideChrome" class="mobile-header">
      <div class="header-side left">
        <button v-if="showBack" class="app-back app-back--icon" aria-label="返回上一级" title="返回上一级" @click="goBack">
          <el-icon><ArrowLeft /></el-icon>
        </button>
      </div>
      <div v-show="!hasContentTitle" class="header-title">{{ pageTitle }}</div>
      <div class="header-side right">
        <button class="profile-entry" type="button" aria-label="打开我的页面" @click="router.push('/profile')">
          <el-avatar :size="30" class="user-avatar">
            {{ authStore.user?.username?.charAt(0).toUpperCase() }}
          </el-avatar>
        </button>
      </div>
    </header>

    <!-- 内容区 -->
    <main class="mobile-main">
      <router-view />
    </main>

    <!-- 底部 Tab 栏（详情页/答题页隐藏，避免遮挡页面自身操作栏） -->
    <nav v-if="!showBack" class="mobile-tabbar">
      <button
        v-for="tab in tabs"
        :key="tab.path"
        type="button"
        class="tab-item"
        :class="{ active: isTabActive(tab) }"
        :aria-current="isTabActive(tab) ? 'page' : undefined"
        @click="router.push(tab.path)"
      >
        <el-icon :size="22"><component :is="tab.icon" /></el-icon>
        <span class="tab-label">{{ tab.tabLabel || tab.label }}</span>
      </button>
    </nav>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Monitor, ArrowLeft } from '@element-plus/icons-vue'
import { useAuthStore } from '@/store/auth'
import { getTabs, isNavActive, resolvePageTitle } from '@/config/mobileNav'
import { consumePageBack } from '@/composables/usePageBack'
import { goToParentPage } from '@/composables/useHierarchyBack'
import { isNativeApp } from '@/composables/useDevice'
import { useLandscape } from '@/composables/useLandscape'
import { hasContentTitle } from '@/composables/useContentTitle'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

// 教师/管理员在移动端不提供功能（superadmin 放行以便测试）
const isDesktopOnlyRole = computed(() => {
  const role = authStore.user?.role
  return role === 'teacher' || role === 'admin'
})

// 底部 Tab 与页面标题均由 config/mobileNav.ts 派生，新增功能只需改配置
const tabs = computed(() => getTabs(authStore.user?.role))

function isTabActive(tab: { path: string; matchPrefixes?: string[] }): boolean {
  return isNavActive(tab as any, route.path)
}

// 非根页面时显示返回按钮（返回按钮一出现就隐藏底部 Tab 栏，避开页面自身操作栏）
// 「我的」已从底部 Tab 移出，但仍当作根页：保留 Tab 栏、不显返回箭头（入口为首页欢迎卡与右上角头像）
const rootPages = computed(() => [...tabs.value.map((t) => t.path), '/profile', '/portal', '/dashboard'])
const showBack = computed(() => !rootPages.value.includes(route.path))

function goBack() {
  // 顶栏箭头 = 回目录的上一层（跟安卓物理返回/手势返回不同：后者回真实的上一个动作）
  // 钻取页（语法/情景对话知识树）的层级由数据决定、URL 里不含父级，先由它自己的逐级后退接管
  if (consumePageBack()) return
  goToParentPage(router, tabs.value[0]?.path ?? '/portal')
}

const pageTitle = computed(() => resolvePageTitle(route.path))

// 沉浸式页（路由 meta.immersive）：页面自管顶栏与返回，隐藏全局顶栏，保证一页只有一个返回
// 视频跟读剧集页横屏：隐藏顶栏（页面自带返回/选集栏），内容铺满视口；仅网页端生效
const { isLandscape } = useLandscape()
const isNative = computed(() => isNativeApp())
const isEpisodePage = computed(() => route.path.startsWith('/student/videos/episode/'))
const hideChrome = computed(() =>
  route.meta.immersive === true
  || (isEpisodePage.value && isLandscape.value && !isNative.value)
)

function handleLogout() {
  authStore.logout()
  router.push('/login')
}
</script>

<style scoped>
.mobile-layout {
  display: flex;
  flex-direction: column;
  height: 100dvh;
  background: transparent;
  overflow: hidden;
}

.mobile-header {
  flex-shrink: 0;
  height: 56px;
  padding-top: env(safe-area-inset-top);
  background: color-mix(in srgb, var(--bg-primary) 88%, transparent);
  backdrop-filter: blur(18px) saturate(130%);
  -webkit-backdrop-filter: blur(18px) saturate(130%);
  border-bottom: 1px solid color-mix(in srgb, var(--border-light) 82%, transparent);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-left: 12px;
  padding-right: 12px;
  z-index: 100;
}

.header-side {
  /* 与放大的返回键（44px）对齐，左右等宽保证标题仍居中 */
  width: 56px;
  display: flex;
  align-items: center;
}

.header-side.right {
  justify-content: flex-end;
}

.header-title {
  flex: 1;
  text-align: center;
  font-family: var(--font-family-display);
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.user-avatar {
  background: var(--color-primary);
  color: var(--text-inverse);
  font-weight: 600;
  flex-shrink: 0;
}

.profile-entry {
  display: grid;
  width: 44px;
  height: 44px;
  place-items: center;
  margin-right: -7px;
  padding: 0;
  border: 0;
  border-radius: var(--radius-full);
  background: transparent;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}

.profile-entry:active {
  background: var(--bg-muted);
}

.profile-entry:focus-visible,
.tab-item:focus-visible {
  outline: 3px solid color-mix(in srgb, var(--color-primary) 42%, transparent);
  outline-offset: -3px;
}

.mobile-main {
  flex: 1;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  padding: 14px var(--mobile-page-gutter, 14px) 18px;
}

/* 横屏跟读页：去顶栏与内边距，让页面自身高度等于可视区（页面内 100% 高度才能成立） */
@media (orientation: landscape) {
  .mobile-layout.immersive-episode .mobile-header {
    display: none;
  }
  .mobile-layout.immersive-episode .mobile-main {
    padding: 0;
    overflow: hidden;
  }
}

.mobile-tabbar {
  flex-shrink: 0;
  display: flex;
  margin: 0 var(--mobile-page-gutter, 14px) 8px;
  padding: 5px 4px calc(5px + env(safe-area-inset-bottom));
  background: color-mix(in srgb, var(--bg-primary) 92%, transparent);
  border: 1px solid var(--border-light);
  border-radius: var(--mobile-card-radius, 18px);
  box-shadow: 0 12px 30px -18px rgb(21 32 43 / 0.34);
  backdrop-filter: blur(18px) saturate(140%);
  -webkit-backdrop-filter: blur(18px) saturate(140%);
  z-index: 100;
}

.tab-item {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  position: relative;
  min-height: 52px;
  padding: 6px 0 4px;
  border-radius: 13px;
  border: 0;
  background: transparent;
  color: var(--text-tertiary);
  cursor: pointer;
  transition: color var(--transition-fast);
  -webkit-tap-highlight-color: transparent;
}

.tab-item.active {
  color: var(--color-primary);
  background: color-mix(in srgb, var(--color-primary) 9%, transparent);
}

.tab-item.active::before {
  position: absolute;
  top: 5px;
  width: 5px;
  height: 5px;
  border-radius: 999px;
  background: currentColor;
  content: '';
}

.tab-item:active {
  background: color-mix(in srgb, var(--color-primary) 7%, transparent);
}

.tab-label {
  font-size: 11px;
  font-weight: 600;
  line-height: 1.2;
}

.desktop-only-notice {
  height: 100dvh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--bg-secondary);
  padding: 24px;
}

.notice-card {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-xl);
  padding: 40px 28px;
  text-align: center;
  max-width: 360px;
  box-shadow: var(--shadow-base);
}

.notice-icon {
  color: var(--color-primary);
  margin-bottom: 16px;
}

.notice-card h3 {
  margin: 0 0 12px;
  font-size: 18px;
  color: var(--text-primary);
}

.notice-card p {
  margin: 0 0 24px;
  font-size: 14px;
  color: var(--text-secondary);
  line-height: 1.6;
}
</style>
