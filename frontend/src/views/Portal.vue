<template>
  <MobileHome v-if="isMobile" />

  <div v-else class="portal">
    <section class="welcome-banner">
      <div class="welcome-content">
        <p class="welcome-eyebrow">今日概览</p>
        <h1>{{ greeting }}，{{ authStore.user?.real_name || authStore.user?.username }}</h1>
        <p class="welcome-subtitle">{{ welcomeMessage }}</p>
        <div class="user-info-tags">
          <el-tag :type="roleTagType" size="large" effect="plain">{{ roleLabel }}</el-tag>
          <el-tag v-if="authStore.isSuperadmin" type="danger" effect="dark" size="large">
            超级管理员
          </el-tag>
        </div>
      </div>
      <div class="welcome-ornament" aria-hidden="true">
        <strong>墨</strong>
        <span>ZI</span>
      </div>
    </section>

    <!-- 待办横幅（P1-1）：任务优先于统计，文案与移动端 MobileHome 同源；无待办时不占位 -->
    <LearnTodoBanner
      v-if="authStore.isStudent && pendingAssignments > 0"
      class="portal-todo"
      tone="warning"
      :icon="Edit"
      :text="`你有 <b>${pendingAssignments}</b> 项作业待完成`"
      @click="router.push('/student/assignments')"
    />

    <DailyLearning
      v-if="authStore.user?.role === 'student' || authStore.user?.role === 'parent'" class="daily-learning-panel"
      :parent="authStore.user?.role === 'parent'"
    />

    <div class="stats-grid">
      <StatCard
        v-for="stat in stats"
        :key="stat.title"
        :title="stat.title"
        :value="stat.value"
        :desc="stat.desc"
        :tone="stat.tone"
      >
        <template #icon>
          <component :is="stat.icon" />
        </template>
      </StatCard>
    </div>

    <div class="portal-content">
      <section class="panel">
        <div class="panel-heading">
          <span>QUICK ACCESS</span>
          <h2>快速操作</h2>
        </div>
        <div class="actions-grid">
          <button
            v-for="action in quickActions"
            :key="action.title"
            type="button"
            class="action-card"
            @click="handleAction(action.route)"
          >
            <div class="action-icon">
              <component :is="action.icon" />
            </div>
            <div class="action-content">
              <h4>{{ action.title }}</h4>
              <p>{{ action.desc }}</p>
            </div>
            <el-icon class="action-arrow"><ArrowRight /></el-icon>
          </button>
        </div>
      </section>

      <section class="panel">
        <div class="panel-heading">
          <span>RECENT</span>
          <h2>最近活动</h2>
        </div>
        <div class="activities-list" v-if="activities.length > 0">
          <div class="activity-item" v-for="(activity, index) in activities" :key="index">
            <div class="activity-icon" :class="activity.type">
              <el-icon v-if="activity.type === 'user_created'"><User /></el-icon>
              <el-icon v-else-if="activity.type === 'question_created'"><Document /></el-icon>
              <el-icon v-else><Bell /></el-icon>
            </div>
            <div class="activity-content">
              <h4>{{ activity.title }}</h4>
              <p>{{ activity.description }}</p>
            </div>
            <div class="activity-time" v-if="activity.time">
              {{ formatTime(activity.time) }}
            </div>
          </div>
        </div>
        <div v-else class="no-activities">
          <EmptyState title="暂无活动记录" description="新的操作与学习动态会显示在这里" />
        </div>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, h, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/store/auth'
import { getPortalStats, getRecentActivities } from '@/api/portal'
import type { PortalStats, Activity } from '@/api/portal'
import { useDevice } from '@/composables/useDevice'
import { getGroupItems } from '@/config/mobileNav'
import MobileHome from '@/views/MobileHome.vue'
import StatCard from '@/components/common/StatCard.vue'
import DailyLearning from '@/components/home/DailyLearning.vue'
import LearnTodoBanner from '@/components/common/LearnTodoBanner.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import {
  Document, Edit, DataLine, User, School, Tickets,
  List, Warning, ArrowRight, Collection, Notebook,
  Reading, Bell,
} from '@element-plus/icons-vue'

type StatTone = 'primary' | 'accent' | 'success' | 'warning' | 'info' | 'ink'

const router = useRouter()
const authStore = useAuthStore()
const { isMobile } = useDevice()

const stats = ref<{ title: string; value: string | number; desc: string; icon: any; tone: StatTone }[]>([])
const activities = ref<Activity[]>([])
// 待完成作业数（接口口径与 /submissions/my-assignments 一致，驱动顶部待办横幅）
const pendingAssignments = ref(0)

const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 6) return '夜深了'
  if (hour < 12) return '早上好'
  if (hour < 14) return '中午好'
  if (hour < 18) return '下午好'
  return '晚上好'
})

const welcomeMessage = computed(() => {
  if (authStore.isSuperadmin) {
    return '系统运行正常，可从下方快捷入口进入管理与教学模块。'
  }
  if (authStore.isAdmin) {
    return '今天系统运行良好，按需处理用户与资源管理即可。'
  }
  if (authStore.isTeacher) {
    return '准备好出题、组卷与跟进班级学习进展了吗？'
  }
  if (authStore.isStudent) {
    return '今天也是适合专注学习的一天，从作业或错题开始。'
  }
  return '欢迎回来。'
})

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

const quickActions = computed(() => {
  if (authStore.isSuperadmin) {
    return [
      { title: '用户管理', desc: '管理系统用户', icon: h(User), route: '/admin/users' },
      { title: '班级管理', desc: '管理班级信息', icon: h(School), route: '/admin/classes' },
      { title: '题库管理', desc: '管理题目资源', icon: h(Document), route: '/teacher/questions' },
      { title: '知识点管理', desc: '管理知识体系', icon: h(Collection), route: '/admin/knowledge' },
      { title: '教材管理', desc: '管理教材资源', icon: h(Notebook), route: '/admin/textbooks' },
      { title: '讲解管理', desc: '管理知识讲解', icon: h(Reading), route: '/admin/explanations' },
      { title: '思维课程', desc: '制作与发布讲解、例题和练习', icon: h(Collection), route: '/admin/math-thinking-cards' },
      { title: '思维课学生端预览', desc: '查看新版排队问题方法课', icon: h(Reading), route: '/student/math/thinking/knowledge-course/queue' },
    ]
  }
  if (authStore.isAdmin) {
    return [
      { title: '用户管理', desc: '管理系统用户', icon: h(User), route: '/admin/users' },
      { title: '班级管理', desc: '管理班级信息', icon: h(School), route: '/admin/classes' },
      { title: '知识点管理', desc: '管理知识体系', icon: h(Collection), route: '/admin/knowledge' },
      { title: '思维课程', desc: '制作与发布讲解、例题和练习', icon: h(Collection), route: '/admin/math-thinking-cards' },
      { title: '思维课学生端预览', desc: '查看新版排队问题方法课', icon: h(Reading), route: '/student/math/thinking/knowledge-course/queue' },
    ]
  }
  if (authStore.isTeacher) {
    return [
      { title: '录入题目', desc: '添加新题目到题库', icon: h(Document), route: '/teacher/questions' },
      { title: '创建试卷', desc: '手动或自动组卷', icon: h(Tickets), route: '/teacher/exams' },
      { title: '布置作业', desc: '发布新作业', icon: h(List), route: '/teacher/assignments' },
    ]
  }
  if (authStore.isStudent) {
    // 三大乐园（英语/识字/数学）与闯关入口与移动端同源（mobileNav.ts learning 分组），
    // 避免桌面版缺少数学/识字等菜单
    return [
      { title: '背单词', desc: '完成今天的词汇复习', icon: h(Reading), route: '/student/english/word-learn' },
      { title: '开始作业', desc: '查看待完成的作业', icon: h(Edit), route: '/student/assignments' },
      { title: '复习错题', desc: '巩固薄弱知识点', icon: h(Warning), route: '/student/mistakes' },
      { title: '学习方法库', desc: '查看人物画像与访谈', icon: h(Warning), route: '/student/learning-methods' },
      { title: '数学思维方法课', desc: '讲解、做题、记录与反馈', icon: h(Reading), route: '/student/math/thinking/knowledge-course/queue' },
      ...getGroupItems('learning', authStore.user?.role).map((item) => ({
        title: item.label,
        desc: item.description || '',
        icon: h(item.icon),
        route: item.path,
      })),
    ]
  }
  return [
    { title: '查看报告', desc: '了解孩子学习情况', icon: h(DataLine), route: '/parent/reports' },
    { title: '绑定学生', desc: '添加新的学生', icon: h(User), route: '/parent/bind' },
  ]
})

async function loadStats() {
  try {
    const data = await getPortalStats()
    stats.value = buildStats(data)
    pendingAssignments.value = data.pending_assignments || 0
  } catch (error) {
    console.error('Failed to load stats:', error)
    stats.value = buildStats({})
    pendingAssignments.value = 0
  }
}

function buildStats(data: PortalStats) {
  if (authStore.isSuperadmin || authStore.isAdmin) {
    return [
      { title: '用户总数', value: data.user_count || 0, desc: '注册用户', icon: h(User), tone: 'primary' as StatTone },
      { title: '班级数量', value: data.class_count || 0, desc: '已创建班级', icon: h(School), tone: 'accent' as StatTone },
      { title: '题目数量', value: data.question_count || 0, desc: '题库总数', icon: h(Document), tone: 'info' as StatTone },
      { title: '知识点', value: data.knowledge_count || 0, desc: '知识体系', icon: h(Collection), tone: 'success' as StatTone },
      { title: '教材数量', value: data.textbook_count || 0, desc: '已录入教材', icon: h(Notebook), tone: 'warning' as StatTone },
      { title: '今日活跃', value: data.today_active || 0, desc: '活跃用户', icon: h(DataLine), tone: 'ink' as StatTone },
    ]
  }
  if (authStore.isTeacher) {
    return [
      { title: '题库数量', value: data.question_count || 0, desc: '已录入题目', icon: h(Document), tone: 'primary' as StatTone },
      { title: '待批改', value: data.pending_submissions || 0, desc: '份作业', icon: h(Edit), tone: 'warning' as StatTone },
      { title: '班级数量', value: data.class_count || 0, desc: '管理班级', icon: h(School), tone: 'info' as StatTone },
      { title: '作业数量', value: data.assignment_count || 0, desc: '已布置作业', icon: h(List), tone: 'success' as StatTone },
    ]
  }
  if (authStore.isStudent) {
    return [
      { title: '待完成作业', value: data.pending_assignments || 0, desc: '需要完成', icon: h(Edit), tone: 'accent' as StatTone },
      { title: '已完成', value: data.completed_submissions || 0, desc: '份作业', icon: h(Document), tone: 'success' as StatTone },
    ]
  }
  return [
    { title: '绑定学生', value: data.bound_students || 0, desc: '已绑定', icon: h(User), tone: 'primary' as StatTone },
  ]
}

async function loadActivities() {
  try {
    activities.value = await getRecentActivities()
  } catch (error) {
    console.error('Failed to load activities:', error)
    activities.value = []
  }
}

function formatTime(timeStr: string) {
  const date = new Date(timeStr)
  const now = new Date()
  const diff = now.getTime() - date.getTime()
  const minutes = Math.floor(diff / 60000)
  const hours = Math.floor(diff / 3600000)
  const days = Math.floor(diff / 86400000)

  if (minutes < 1) return '刚刚'
  if (minutes < 60) return `${minutes}分钟前`
  if (hours < 24) return `${hours}小时前`
  if (days < 7) return `${days}天前`
  return date.toLocaleDateString()
}

function handleAction(route: string) {
  router.push(route)
}

onMounted(() => {
  loadStats()
  loadActivities()
})
</script>

<style scoped>
.daily-learning-panel {
  margin-bottom: 20px;
}

.portal {
  max-width: 1280px;
  margin: 0 auto;
  padding-bottom: 32px;
}

.welcome-banner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 24px;
  margin-bottom: 20px;
  min-height: 190px;
  padding: 34px 38px;
  border-radius: var(--radius-xl);
  background:
    linear-gradient(100deg, color-mix(in srgb, var(--color-primary) 11%, var(--bg-primary)) 0%, var(--bg-primary) 62%),
    radial-gradient(circle at 1px 1px, color-mix(in srgb, var(--text-primary) 5%, transparent) 0.7px, transparent 0),
    var(--bg-primary);
  background-size: 100% 100%, 18px 18px, 100% 100%;
  border: 1px solid var(--border-light);
  box-shadow: 0 24px 50px -42px rgb(21 32 43 / 0.65);
  position: relative;
  overflow: hidden;
}

.welcome-banner::before {
  content: '';
  position: absolute;
  left: 0;
  top: 32px;
  bottom: 32px;
  width: 4px;
  border-radius: 0 4px 4px 0;
  background: var(--color-primary);
  pointer-events: none;
}

.welcome-eyebrow {
  margin: 0 0 8px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--color-primary);
}

.welcome-content h1 {
  margin: 0 0 10px;
  font-size: clamp(1.65rem, 3vw, 2.1rem);
  line-height: 1.25;
  letter-spacing: 0.01em;
  color: var(--text-primary);
}

.welcome-subtitle {
  margin: 0 0 14px;
  font-family: var(--font-family-sans);
  font-size: 15px;
  color: var(--text-secondary);
  max-width: 36rem;
}

.user-info-tags {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.welcome-ornament {
  width: 84px;
  height: 84px;
  border-radius: 20px 20px 20px 6px;
  color: var(--color-accent);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  flex-direction: column;
  background: color-mix(in srgb, var(--color-accent) 7%, var(--bg-primary));
  border: 1px solid color-mix(in srgb, var(--color-accent) 28%, var(--border-light));
  box-shadow: inset 0 0 0 5px var(--bg-primary), inset 0 0 0 6px color-mix(in srgb, var(--color-accent) 18%, transparent);
  transform: rotate(3deg);
}

.welcome-ornament strong {
  font-family: var(--font-family-display);
  font-size: 30px;
  line-height: 1;
}

.welcome-ornament span {
  margin-top: 5px;
  font-size: 8px;
  font-weight: 700;
  letter-spacing: 0.22em;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 14px;
  margin-bottom: 20px;
}

.portal-todo {
  margin-bottom: 16px;
}

.portal-content {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(340px, 0.85fr);
  gap: 16px;
}

.panel {
  position: relative;
  background: var(--bg-primary);
  border-radius: var(--radius-xl);
  padding: 24px;
  border: 1px solid var(--border-light);
  box-shadow: 0 18px 42px -38px rgb(21 32 43 / 0.62);
}

.panel-heading {
  margin-bottom: 18px;
}

.panel-heading span {
  display: block;
  margin-bottom: 3px;
  color: var(--color-primary);
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.18em;
}

.panel-heading h2 {
  margin: 0;
  font-size: 1.08rem;
}

.actions-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.action-card {
  display: flex;
  align-items: center;
  gap: 14px;
  width: 100%;
  min-height: 84px;
  padding: 14px;
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  background: var(--bg-primary);
  cursor: pointer;
  text-align: left;
  font: inherit;
  color: inherit;
  box-shadow: none;
  transition: box-shadow var(--transition-fast), transform var(--transition-fast);
}

.action-card:hover {
  border-color: color-mix(in srgb, var(--color-primary) 28%, var(--border-light));
  background: color-mix(in srgb, var(--color-primary) 3%, var(--bg-primary));
  box-shadow: 0 12px 24px -22px color-mix(in srgb, var(--color-primary) 70%, #000);
  transform: translateY(-1px);
}

.action-icon {
  width: 44px;
  height: 44px;
  border-radius: 13px 13px 13px 4px;
  background: color-mix(in srgb, var(--color-primary) 10%, transparent);
  color: var(--color-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.action-icon :deep(svg) {
  width: 22px;
  height: 22px;
}

.action-content {
  flex: 1;
  min-width: 0;
}

.action-content h4 {
  margin: 0 0 2px;
  font-family: var(--font-family-sans);
  font-size: 15px;
  font-weight: 600;
}

.action-content p {
  margin: 0;
  font-size: 12px;
  color: var(--text-tertiary);
}

.action-arrow {
  color: var(--text-tertiary);
  flex-shrink: 0;
}

.activities-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.activity-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 4px;
  background: var(--bg-primary);
  border-radius: var(--radius-lg);
  border-radius: 0;
  border-bottom: 1px solid var(--border-light);
  box-shadow: none;
}

.activity-item:last-child { border-bottom: 0; }

.activity-icon {
  width: 40px;
  height: 40px;
  border-radius: var(--radius-full);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  background: color-mix(in srgb, var(--color-primary) 10%, transparent);
  color: var(--color-primary);
}

.activity-icon.question_created {
  background: color-mix(in srgb, var(--color-info) 10%, transparent);
  color: var(--color-info);
}

.activity-content {
  flex: 1;
  min-width: 0;
}

.activity-content h4 {
  margin: 0 0 2px;
  font-family: var(--font-family-sans);
  font-size: 14px;
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.activity-content p {
  margin: 0;
  font-size: 12px;
  color: var(--text-tertiary);
}

.activity-time {
  font-size: 12px;
  color: var(--text-tertiary);
  white-space: nowrap;
}

.no-activities {
  margin: -8px 0 -12px;
}

.no-activities :deep(.empty-state-view) {
  min-height: 190px;
}

@media (max-width: 1024px) {
  .portal-content {
    grid-template-columns: 1fr;
  }

  .actions-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 768px) {
  .welcome-banner {
    padding: 20px;
    min-height: 0;
  }

  .welcome-ornament {
    display: none;
  }

  .welcome-content h1 {
    font-size: 1.25rem;
  }

  .stats-grid {
    grid-template-columns: repeat(2, 1fr);
  }

  .actions-grid {
    grid-template-columns: 1fr;
  }
}
</style>
