<template>
  <el-container class="main-layout" :class="{ 'immersive-episode': isEpisodePage, 'layout--tablet': isTablet }">
    <el-aside v-show="!hideChrome" :width="isCollapsed ? '64px' : '240px'" class="aside">
      <div class="logo-section">
        <div class="logo-icon">
          <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M12 2L2 7L12 12L22 7L12 2Z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
            <path d="M2 17L12 22L22 17" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
            <path d="M2 12L12 17L22 12" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </div>
        <span v-show="!isCollapsed" class="logo-text">
          <strong>墨纸学堂</strong>
          <small>AI LEARNING STUDIO</small>
        </span>
      </div>
      
      <el-menu
        :default-active="activeMenu"
        :collapse="isCollapsed"
        router
        class="sidebar-menu"
      >
        <!-- Superadmin: 显示全部菜单（分组展示） -->
        <template v-if="authStore.isSuperadmin">
          <el-menu-item-group title="系统管理">
            <el-menu-item index="/admin/users">
              <el-icon><User /></el-icon>
              <template #title>用户管理</template>
            </el-menu-item>
            <el-menu-item index="/admin/classes">
              <el-icon><School /></el-icon>
              <template #title>班级管理</template>
            </el-menu-item>
            <el-menu-item index="/admin/knowledge">
              <el-icon><Collection /></el-icon>
              <template #title>知识点管理</template>
            </el-menu-item>
            <el-menu-item index="/admin/textbooks">
              <el-icon><Notebook /></el-icon>
              <template #title>教材管理</template>
            </el-menu-item>
            <el-menu-item index="/admin/knowledge-import">
              <el-icon><Upload /></el-icon>
              <template #title>知识点导入</template>
            </el-menu-item>
            <el-menu-item index="/admin/prerequisites">
              <el-icon><Link /></el-icon>
              <template #title>前置关系</template>
            </el-menu-item>
            <el-menu-item index="/admin/explanations">
              <el-icon><Reading /></el-icon>
              <template #title>讲解管理</template>
            </el-menu-item>
            <el-menu-item index="/admin/math-thinking-cards">
              <el-icon><Collection /></el-icon>
              <template #title>数学思维课程</template>
            </el-menu-item>
            <el-menu-item index="/admin/prompts">
              <el-icon><DocumentCopy /></el-icon>
              <template #title>提示词管理</template>
            </el-menu-item>
            <el-menu-item index="/admin/distill/tasks">
              <el-icon><Film /></el-icon>
              <template #title>知识蒸馏</template>
            </el-menu-item>
            <el-menu-item index="/admin/characters">
              <el-icon><Collection /></el-icon>
              <template #title>字库管理</template>
            </el-menu-item>
          </el-menu-item-group>
          <el-menu-item-group title="教学功能">
            <el-menu-item index="/teacher/questions">
              <el-icon><Document /></el-icon>
              <template #title>题库管理</template>
            </el-menu-item>
            <el-menu-item index="/teacher/question-generate">
              <el-icon><MagicStick /></el-icon>
              <template #title>智能出题</template>
            </el-menu-item>
            <el-menu-item index="/teacher/exams">
              <el-icon><Tickets /></el-icon>
              <template #title>试卷管理</template>
            </el-menu-item>
            <el-menu-item index="/teacher/assignments">
              <el-icon><List /></el-icon>
              <template #title>作业管理</template>
            </el-menu-item>
            <el-menu-item index="/teacher/reports">
              <el-icon><DataLine /></el-icon>
              <template #title>班级报告</template>
            </el-menu-item>
            <el-menu-item index="/teacher/knowledge-graph">
              <el-icon><Share /></el-icon>
              <template #title>班级知识图谱</template>
            </el-menu-item>
            <el-menu-item index="/teacher/literacy">
              <el-icon><Notebook /></el-icon>
              <template #title>识字进度</template>
            </el-menu-item>
          </el-menu-item-group>
          <el-menu-item-group title="学习中心">
            <!-- 学生端导航完全收敛到 mobileNav.ts 单一配置源，手写项与派生项不再共存 -->
            <el-menu-item v-for="item in studentLearningItems" :key="item.key" :index="item.path">
              <el-icon><component :is="item.icon" /></el-icon>
              <template #title>{{ item.label }}</template>
            </el-menu-item>
          </el-menu-item-group>
          <el-menu-item-group title="学情分析">
            <el-menu-item v-for="item in studentInsightItems" :key="item.key" :index="item.path">
              <el-icon><component :is="item.icon" /></el-icon>
              <template #title>{{ item.label }}</template>
            </el-menu-item>
          </el-menu-item-group>
          <el-menu-item-group title="效率工具">
            <el-menu-item v-for="item in studentToolItems" :key="item.key" :index="item.path">
              <el-icon><component :is="item.icon" /></el-icon>
              <template #title>{{ item.label }}</template>
            </el-menu-item>
          </el-menu-item-group>
          <el-menu-item-group title="家长功能">
            <el-menu-item v-for="item in parentFamilyItems" :key="item.key" :index="item.path">
              <el-icon><component :is="item.icon" /></el-icon>
              <template #title>{{ item.label }}</template>
            </el-menu-item>
          </el-menu-item-group>
        </template>
        
        <template v-else-if="authStore.isAdmin">
          <el-menu-item index="/admin/users">
            <el-icon><User /></el-icon>
            <template #title>用户管理</template>
          </el-menu-item>
          <el-menu-item index="/admin/classes">
            <el-icon><School /></el-icon>
            <template #title>班级管理</template>
          </el-menu-item>
          <el-menu-item index="/admin/knowledge">
            <el-icon><Collection /></el-icon>
            <template #title>知识点管理</template>
          </el-menu-item>
          <el-menu-item index="/admin/textbooks">
            <el-icon><Notebook /></el-icon>
            <template #title>教材管理</template>
          </el-menu-item>
          <el-menu-item index="/admin/knowledge-import">
            <el-icon><Upload /></el-icon>
            <template #title>知识点导入</template>
          </el-menu-item>
          <el-menu-item index="/admin/prerequisites">
            <el-icon><Link /></el-icon>
            <template #title>前置关系</template>
          </el-menu-item>
          <el-menu-item index="/admin/explanations">
            <el-icon><Reading /></el-icon>
            <template #title>讲解管理</template>
          </el-menu-item>
          <el-menu-item index="/admin/math-thinking-cards">
            <el-icon><Collection /></el-icon>
            <template #title>数学思维课程</template>
          </el-menu-item>
          <el-menu-item index="/admin/prompts">
            <el-icon><DocumentCopy /></el-icon>
            <template #title>提示词管理</template>
          </el-menu-item>
          <el-menu-item index="/admin/distill/tasks">
            <el-icon><Film /></el-icon>
            <template #title>知识蒸馏</template>
          </el-menu-item>
          <el-menu-item index="/admin/characters">
            <el-icon><Collection /></el-icon>
            <template #title>字库管理</template>
          </el-menu-item>
        </template>
        
        <template v-if="authStore.isTeacher">
          <el-menu-item index="/teacher/questions">
            <el-icon><Document /></el-icon>
            <template #title>题库管理</template>
          </el-menu-item>
          <el-menu-item index="/teacher/question-generate">
            <el-icon><MagicStick /></el-icon>
            <template #title>智能出题</template>
          </el-menu-item>
          <el-menu-item index="/teacher/exams">
            <el-icon><Tickets /></el-icon>
            <template #title>试卷管理</template>
          </el-menu-item>
          <el-menu-item index="/teacher/assignments">
            <el-icon><List /></el-icon>
            <template #title>作业管理</template>
          </el-menu-item>
          <el-menu-item index="/teacher/reports">
            <el-icon><DataLine /></el-icon>
            <template #title>班级报告</template>
          </el-menu-item>
          <el-menu-item index="/teacher/knowledge-graph">
            <el-icon><Share /></el-icon>
            <template #title>班级知识图谱</template>
          </el-menu-item>
          <el-menu-item index="/teacher/literacy">
            <el-icon><Notebook /></el-icon>
            <template #title>识字进度</template>
          </el-menu-item>
        </template>
        
        <template v-if="authStore.isStudent">
          <!-- 学生端桌面导航完全由 mobileNav.ts 派生（学习中心/学情分析/效率工具），
               与移动首页、底部 Tab 同源，不再保留手写菜单项 -->
          <el-menu-item-group title="学习中心">
            <el-menu-item v-for="item in studentLearningItems" :key="item.key" :index="item.path">
              <el-icon><component :is="item.icon" /></el-icon>
              <template #title>{{ item.label }}</template>
            </el-menu-item>
          </el-menu-item-group>
          <el-menu-item-group title="学情分析">
            <el-menu-item v-for="item in studentInsightItems" :key="item.key" :index="item.path">
              <el-icon><component :is="item.icon" /></el-icon>
              <template #title>{{ item.label }}</template>
            </el-menu-item>
          </el-menu-item-group>
          <el-menu-item-group title="效率工具">
            <el-menu-item v-for="item in studentToolItems" :key="item.key" :index="item.path">
              <el-icon><component :is="item.icon" /></el-icon>
              <template #title>{{ item.label }}</template>
            </el-menu-item>
          </el-menu-item-group>
        </template>
        
        <template v-if="authStore.isParent">
          <el-menu-item v-for="item in parentFamilyItems" :key="item.key" :index="item.path">
            <el-icon><component :is="item.icon" /></el-icon>
            <template #title>{{ item.label }}</template>
          </el-menu-item>
        </template>
        
      </el-menu>
      
      <div class="collapse-btn" @click="isCollapsed = !isCollapsed">
        <el-icon :size="18">
          <component :is="isCollapsed ? Expand : Fold" />
        </el-icon>
      </div>
    </el-aside>
    
    <el-container>
      <el-header v-show="!hideChrome && !isImmersive" class="header">
        <div class="header-left">
          <!-- 桌面端全局返回：与移动端顶栏同一口径（页面注册优先，否则回目录上一层） -->
          <button v-if="showBack" class="app-back app-back--icon" aria-label="返回上一级" title="返回上一级" @click="goBack">
            <el-icon><ArrowLeft /></el-icon>
          </button>
          <h2 v-show="!hasContentTitle" class="page-title">{{ pageTitle }}</h2>
        </div>
        <div class="header-right">
          <el-dropdown @command="handleCommand" trigger="click">
            <div class="user-info">
              <el-avatar :size="36" class="user-avatar">
                {{ authStore.user?.username?.charAt(0).toUpperCase() }}
              </el-avatar>
              <div class="user-details">
                <span class="username">{{ authStore.user?.username }}</span>
                <el-tag size="small" :type="roleTagType" class="role-tag">{{ roleLabel }}</el-tag>
              </div>
              <el-icon class="dropdown-icon"><ArrowDown /></el-icon>
            </div>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="profile">
                  <el-icon><User /></el-icon>
                  <span>个人信息</span>
                </el-dropdown-item>
                <el-dropdown-item command="logout" divided>
                  <el-icon><SwitchButton /></el-icon>
                  <span>退出登录</span>
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>
      
      <el-main class="main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { 
  User, School, Document, Tickets, List, 
  DataLine, Link, ArrowDown, ArrowLeft, SwitchButton, Expand, Fold, Collection, Reading, Upload, Notebook, DocumentCopy, MagicStick, Share, Film
} from '@element-plus/icons-vue'
import { useAuthStore } from '@/store/auth'
import { getGroupItems, resolvePageTitle } from '@/config/mobileNav'
import { consumePageBack } from '@/composables/usePageBack'
import { goToParentPage } from '@/composables/useHierarchyBack'
import { hasContentTitle } from '@/composables/useContentTitle'
import { isNativeApp, useDevice } from '@/composables/useDevice'
import { useLandscape } from '@/composables/useLandscape'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const isCollapsed = ref(false)

// ---- P1-6 三档布局：平板/窄桌面（769–1024）自动折叠侧栏，宽桌面展开 ----
const { isTablet } = useDevice()
watch(isTablet, (tablet) => { isCollapsed.value = tablet }, { immediate: true })

// ---- 视频跟读剧集页：横屏时隐藏侧边栏与顶栏，让内容铺满视口（仅网页端，原生 App 不介入） ----
const { isLandscape } = useLandscape()
const isEpisodePage = computed(() => route.path.startsWith('/student/videos/episode/'))
const hideChrome = computed(() => isEpisodePage.value && isLandscape.value && !isNativeApp())
// 沉浸式页（路由 meta.immersive）：页面自管顶栏与返回，隐藏全局顶栏（侧边栏保留）
const isImmersive = computed(() => route.meta.immersive === true)

const activeMenu = computed(() => route.path)

// 桌面端全局返回：门户/工作台/个人信息等根页不显示；行为与移动端顶栏一致（页面注册优先，否则映射表）
const DESKTOP_ROOT_PAGES = ['/portal', '/dashboard', '/profile']
const showBack = computed(() => !DESKTOP_ROOT_PAGES.includes(route.path))

function goBack() {
  if (consumePageBack()) return
  // 与移动端同一条规则：退到导航目录的上一层
  goToParentPage(router, '/portal')
}

// 学生端与家长端桌面菜单：全部由 config/mobileNav.ts 派生（单一配置源），
// 新增功能只改配置即可同时在桌面/移动两端出现，避免菜单漂移与入口重复
const studentLearningItems = computed(() => getGroupItems('learning', authStore.user?.role))
const studentInsightItems = computed(() => getGroupItems('insight', authStore.user?.role))
const studentToolItems = computed(() => getGroupItems('tools', authStore.user?.role))
const parentFamilyItems = computed(() => getGroupItems('family', 'parent'))

// 页面标题由 mobileNav 单一配置解析；若页面自带 PageHeader 主标题，顶栏标题隐藏（见 v-show）
const pageTitle = computed(() => resolvePageTitle(route.path))

const roleLabel = computed(() => {
  const roleMap: Record<string, string> = {
    student: '学生',
    teacher: '教师',
    parent: '家长',
    admin: '管理员',
    superadmin: '超级管理员',
  }
  return roleMap[authStore.user?.role || ''] || '未知'
})

const roleTagType = computed(() => {
  const typeMap: Record<string, 'success' | 'warning' | 'info' | 'danger'> = {
    student: 'success',
    teacher: 'warning',
    parent: 'info',
    admin: 'danger',
    superadmin: 'danger',
  }
  return typeMap[authStore.user?.role || ''] || 'info'
})

function handleCommand(command: string) {
  switch (command) {
    case 'profile':
      router.push('/profile')
      break
    case 'logout':
      authStore.logout()
      router.push('/login')
      break
  }
}
</script>

<style scoped>
.main-layout {
  height: 100vh;
  background: transparent;
}

.aside {
  position: relative;
  background:
    radial-gradient(110% 44% at 0% 0%, color-mix(in srgb, var(--color-primary) 34%, transparent), transparent 70%),
    linear-gradient(180deg, color-mix(in srgb, var(--bg-sidebar) 96%, #000), var(--bg-sidebar));
  border-right: 1px solid color-mix(in srgb, var(--text-inverse) 8%, transparent);
  box-shadow: 14px 0 40px -32px rgb(0 0 0 / 0.7);
  transition: width 0.25s ease;
  display: flex;
  flex-direction: column;
}

.aside::after {
  position: absolute;
  inset: 0;
  pointer-events: none;
  opacity: 0.16;
  background-image: radial-gradient(circle at 1px 1px, rgb(255 255 255 / 0.18) 0.7px, transparent 0);
  background-size: 18px 18px;
  content: '';
}

.logo-section {
  position: relative;
  z-index: 1;
  height: 68px;
  display: flex;
  align-items: center;
  padding: 0 18px;
  gap: 12px;
  border-bottom: 1px solid color-mix(in srgb, var(--text-inverse) 10%, transparent);
}

.logo-icon {
  width: 34px;
  height: 34px;
  padding: 7px;
  background: linear-gradient(145deg, color-mix(in srgb, var(--color-primary) 84%, #fff), var(--color-primary-dark));
  border: 1px solid rgb(255 255 255 / 0.14);
  border-radius: 11px;
  box-shadow: 0 8px 22px -12px color-mix(in srgb, var(--color-primary) 85%, #000);
  color: var(--text-inverse);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.logo-icon svg {
  width: 18px;
  height: 18px;
}

.logo-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  color: var(--text-inverse);
  white-space: nowrap;
}

.logo-text strong {
  font-family: var(--font-family-display);
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.08em;
}

.logo-text small {
  color: color-mix(in srgb, var(--text-inverse) 46%, transparent);
  font-family: var(--font-family-sans);
  font-size: 8px;
  font-weight: 600;
  letter-spacing: 0.14em;
}

.sidebar-menu {
  --el-menu-bg-color: transparent;
  --el-menu-hover-bg-color: var(--bg-sidebar-hover);
  --el-menu-text-color: var(--text-on-sidebar);
  --el-menu-active-color: var(--text-on-sidebar-active);
  flex: 1;
  border-right: none;
  background: transparent;
  position: relative;
  z-index: 1;
  padding: 14px 8px;
  overflow-y: auto;
}

.sidebar-menu :deep(.el-menu-item-group__title) {
  color: color-mix(in srgb, var(--text-inverse) 40%, transparent);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.12em;
  padding: 16px 13px 7px;
}

.sidebar-menu :deep(.el-menu-item) {
  height: 44px;
  line-height: 44px;
  margin: 2px 0;
  border: 1px solid transparent;
  border-radius: 9px;
  color: var(--text-on-sidebar);
  transition: background var(--transition-fast), color var(--transition-fast);
}

.sidebar-menu :deep(.el-menu-item:hover) {
  background: var(--bg-sidebar-hover);
  color: var(--text-on-sidebar-active);
}

.sidebar-menu :deep(.el-menu-item.is-active) {
  background:
    linear-gradient(90deg, color-mix(in srgb, var(--bg-sidebar-active) 92%, #fff), var(--bg-sidebar-active));
  border-color: color-mix(in srgb, var(--text-inverse) 13%, transparent);
  box-shadow: 0 10px 24px -18px color-mix(in srgb, var(--bg-sidebar-active) 90%, #000);
  color: var(--text-on-sidebar-active);
  font-weight: 600;
}

.collapse-btn {
  height: 48px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: color-mix(in srgb, var(--text-inverse) 45%, transparent);
  cursor: pointer;
  transition: color var(--transition-fast), background var(--transition-fast);
  border-top: 1px solid color-mix(in srgb, var(--text-inverse) 10%, transparent);
  position: relative;
  z-index: 1;
}

.collapse-btn:hover {
  color: var(--text-inverse);
  background: color-mix(in srgb, var(--text-inverse) 6%, transparent);
}

.header {
  height: var(--header-height);
  background: color-mix(in srgb, var(--bg-primary) 88%, transparent);
  backdrop-filter: blur(16px) saturate(135%);
  -webkit-backdrop-filter: blur(16px) saturate(135%);
  border-bottom: 1px solid var(--border-light);
  padding: 0 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

/* 返回键样式统一放在 styles/global.css 的 .app-back */

.page-title {
  font-family: var(--font-family-display);
  font-size: 17px;
  font-weight: 600;
  color: var(--text-primary);
  margin: 0;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 12px;
  cursor: pointer;
  padding: 6px 10px;
  border-radius: var(--radius-md);
  transition: background var(--transition-fast);
}

.user-info:hover {
  background: var(--bg-muted);
}

.user-avatar {
  background: var(--color-primary);
  color: var(--text-inverse);
  font-weight: 600;
}

.user-details {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
}

.username {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
}

.role-tag {
  font-size: 11px;
  padding: 0 6px;
  height: 18px;
  line-height: 18px;
}

.dropdown-icon {
  color: var(--text-tertiary);
  transition: transform var(--transition-normal);
}

.user-info:hover .dropdown-icon {
  transform: rotate(180deg);
}

.main {
  background: transparent;
  padding: var(--spacing-5) var(--spacing-6);
  min-height: calc(100vh - var(--header-height));
}

/* P1-6 平板/窄桌面档：紧凑内边距与顶栏，避免内容区拥挤 */
.layout--tablet .main {
  padding: var(--spacing-4) var(--spacing-4);
}
.layout--tablet .header {
  padding: 0 16px;
}

/* 横屏跟读页：el-aside/el-header 为组件库根节点，scoped 属性会继承到子组件根元素，选择器可直接命中 */
@media (orientation: landscape) {
  .main-layout.immersive-episode .aside {
    display: none;
  }
  .main-layout.immersive-episode .header {
    display: none;
  }
  .main-layout.immersive-episode .main {
    padding: 0;
    min-height: 100vh;
  }
}
</style>
