<template>
  <div class="mobile-home">
    <!-- 欢迎区（整卡可点→「我的」）：与乐园页同源的 LearningHero 场景封面 -->
    <LearningHero
      class="greeting-hero"
      :title="`${greeting}，${displayName}`"
      :subtitle="roleLabel"
      description="保持专注，完成今天的小目标"
      pattern="paper"
      :pattern-opacity="0.12"
      role="button"
      tabindex="0"
      aria-label="打开我的页面，查看账号与设置"
      @click="goProfile"
      @keydown.enter="goProfile"
      @keydown.space.prevent="goProfile"
    >
      <template #extra>
        <div class="greeting-side">
          <el-avatar :size="44" class="greeting-avatar">
            {{ displayName.charAt(0).toUpperCase() }}
          </el-avatar>
          <span class="greeting-hint">个人中心 ›</span>
        </div>
      </template>
    </LearningHero>

    <!-- 待办作业横幅（仅学生可见，无待完成作业时整条隐去）：与桌面 Portal 同组件同文案 -->
    <LearnTodoBanner
      v-if="pendingAssignments > 0"
      tone="warning"
      :icon="Edit"
      :text="`你有 <b>${pendingAssignments}</b> 项作业待完成`"
      @click="router.push('/student/assignments')"
    />

    <DailyLearning
      v-if="authStore.user?.role === 'student' || authStore.user?.role === 'parent'"
      :parent="authStore.user?.role === 'parent'"
    />

    <!-- 功能分组：内容全部来自 config/mobileNav.ts -->
    <template v-for="entry in homeGroups" :key="entry.group.key">
      <!-- 学习中心：双列纵向入口，图标在上，描述拥有完整卡片宽度。 -->
      <section v-if="entry.group.key === 'learning'" class="nav-group nav-group--learning">
        <div class="group-title">{{ entry.group.label }}</div>
        <LearnTileGrid
          :items="toTiles(entry.items)"
          density="comfortable"
          layout="stacked"
          :stagger="0"
        />
      </section>

      <!-- 学情与工具更适合扫描：使用轻量横向列表，不再复制学习中心的大卡形态。 -->
      <section v-else-if="isCompactGroup(entry.group.key)" class="nav-group nav-group--compact">
        <div class="group-title">{{ entry.group.label }}</div>
        <div class="compact-list">
          <button
            v-for="item in entry.items"
            :key="item.key"
            type="button"
            class="compact-item"
            :aria-label="item.description ? `${item.label}，${item.description}` : item.label"
            @click="router.push(item.path)"
          >
            <span class="compact-icon">
              <el-icon :size="20"><component :is="item.icon" /></el-icon>
            </span>
            <span class="compact-copy">
              <strong>{{ item.label }}</strong>
              <small v-if="item.description">{{ item.description }}</small>
            </span>
            <span class="compact-arrow" aria-hidden="true">›</span>
          </button>
        </div>
      </section>

      <!-- 其余分组（如家长功能）：保持中性白卡网格 -->
      <section v-else class="nav-group">
        <div class="group-title">{{ entry.group.label }}</div>
        <div class="group-grid">
          <button
            v-for="item in entry.items"
            :key="item.key"
            type="button"
            class="grid-item"
            :aria-label="item.description ? `${item.label}，${item.description}` : item.label"
            @click="router.push(item.path)"
          >
            <div class="item-icon">
              <el-icon :size="24"><component :is="item.icon" /></el-icon>
            </div>
            <div class="item-label">{{ item.label }}</div>
          </button>
        </div>
      </section>
    </template>

    <EmptyState
      v-if="!homeGroups.length"
      title="暂无可用功能"
      description="当前账号暂时没有可展示的功能入口"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Edit } from '@element-plus/icons-vue'
import { useAuthStore } from '@/store/auth'
import { getHomeGroups, type NavItem } from '@/config/mobileNav'
import { subjects } from '@/styles/tokens'
import { getMyAssignments } from '@/api/submissions'
import LearningHero from '@/components/common/LearningHero.vue'
import LearnTileGrid from '@/components/common/LearnTileGrid.vue'
import DailyLearning from '@/components/home/DailyLearning.vue'
import LearnTodoBanner from '@/components/common/LearnTodoBanner.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import type { LearnTileItem } from '@/components/common/learnTile'

const router = useRouter()
const authStore = useAuthStore()

const homeGroups = computed(() => getHomeGroups(authStore.user?.role))

const COMPACT_GROUPS = new Set(['insight', 'tools'])
function isCompactGroup(key: string) {
  return COMPACT_GROUPS.has(key)
}

/** 学习类条目 → 磁贴：带学科色与纹样角标，点进去即对应乐园页 */
function toTiles(items: NavItem[]): LearnTileItem[] {
  return items.map((it) => ({
    title: it.label,
    desc: it.description,
    path: it.path,
    color: it.subject ? subjects[it.subject].base : undefined,
    corner: it.corner,
    icon: it.icon,
  }))
}

function goProfile() {
  router.push('/profile')
}

// 作业不再占底部 Tab，用待办横幅保住入口（未开始 + 进行中）
const pendingAssignments = ref(0)

onMounted(async () => {
  const role = authStore.user?.role
  if (role !== 'student' && role !== 'superadmin') return
  try {
    const list = await getMyAssignments()
    pendingAssignments.value = list.filter((a) => a.status === 'not_started' || a.status === 'in_progress').length
  } catch (error) {
    // 横幅是锦上添花，接口异常不能影响首页渲染
    console.warn('加载待办作业失败:', error)
  }
})

const displayName = computed(
  () => authStore.user?.real_name || authStore.user?.username || '同学'
)

const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 6) return '夜深了'
  if (hour < 11) return '早上好'
  if (hour < 14) return '中午好'
  if (hour < 18) return '下午好'
  return '晚上好'
})

const roleLabel = computed(() => {
  const labels: Record<string, string> = {
    student: '学生',
    parent: '家长',
    teacher: '教师',
    admin: '管理员',
    superadmin: '超级管理员',
  }
  return labels[authStore.user?.role || ''] || ''
})
</script>

<style scoped>
.mobile-home {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding-bottom: 4px;
}

/* 欢迎卡复用 LearningHero，整卡可点 */
.greeting-hero {
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  transition: transform var(--transition-fast), filter var(--transition-fast);
}

.greeting-hero:active {
  transform: scale(0.99);
  filter: brightness(0.96);
}

.greeting-hero:focus-visible,
.grid-item:focus-visible {
  outline: 3px solid color-mix(in srgb, var(--subject-base) 42%, transparent);
  outline-offset: 3px;
}

.greeting-side {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

.greeting-hint {
  font-size: 10px;
  color: var(--text-tertiary);
}

.greeting-avatar {
  background: color-mix(in srgb, var(--subject-base) 18%, var(--bg-primary));
  color: var(--subject-base);
  font-weight: 600;
}

.nav-group {
  background: var(--bg-primary);
  border-radius: var(--radius-xl);
  padding: 16px 12px;
  border: 1px solid var(--border-light);
  box-shadow: 0 16px 34px -32px rgb(21 32 43 / 0.54);
}

/* 首页分组不再使用“外层大卡套内层卡片”，标题与内容直接落在纸面上。 */
.nav-group--learning,
.nav-group--compact {
  background: transparent;
  padding: 0 1px;
  border: 0;
  box-shadow: none;
}

.group-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-family: var(--font-family-display);
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
  padding: 0 5px 10px;
}

.group-title::before {
  width: 3px;
  height: 14px;
  border-radius: var(--radius-full);
  background: var(--subject-base, var(--color-primary));
  content: '';
}

.nav-group--learning .group-title,
.nav-group--compact .group-title {
  padding-left: 3px;
}

.compact-list {
  overflow: hidden;
  padding: 2px 14px;
  border: 1px solid var(--border-light);
  border-radius: var(--radius-xl);
  background: color-mix(in srgb, var(--bg-primary) 94%, transparent);
  box-shadow: 0 14px 30px -30px rgb(21 32 43 / 0.58);
}

.compact-item {
  display: flex;
  width: 100%;
  min-height: 68px;
  align-items: center;
  gap: 12px;
  padding: 10px 0;
  border: 0;
  border-bottom: 1px solid var(--border-light);
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}

.compact-item:last-child {
  border-bottom: 0;
}

.compact-item:active {
  opacity: 0.68;
}

.compact-item:focus-visible {
  outline: 3px solid color-mix(in srgb, var(--color-primary) 30%, transparent);
  outline-offset: -3px;
  border-radius: var(--radius-md);
}

.compact-icon {
  display: grid;
  width: 40px;
  height: 40px;
  flex: 0 0 40px;
  place-items: center;
  border-radius: 12px;
  background: color-mix(in srgb, var(--color-primary) 9%, var(--bg-primary));
  color: var(--color-primary);
}

.compact-copy {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  gap: 2px;
}

.compact-copy strong {
  overflow: hidden;
  color: var(--text-primary);
  font-size: 14px;
  font-weight: 650;
  line-height: 20px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.compact-copy small {
  overflow: hidden;
  color: var(--text-tertiary);
  font-size: 11px;
  line-height: 17px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.compact-arrow {
  flex: 0 0 auto;
  color: var(--text-tertiary);
  font-size: 20px;
  line-height: 1;
}

.group-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px 4px;
}

.grid-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 10px 2px;
  border: 0;
  border-radius: var(--radius-md);
  background: transparent;
  font: inherit;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  transition: background var(--transition-fast);
  min-height: 80px;
  justify-content: center;
}

.grid-item:active {
  background: var(--bg-muted);
  transform: scale(0.97);
}

.item-icon {
  width: 48px;
  height: 48px;
  border-radius: 15px 15px 15px 5px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: color-mix(in srgb, var(--color-primary) 10%, transparent);
  color: var(--color-primary);
}

.item-label {
  font-size: 12px;
  color: var(--text-primary);
  font-weight: 600;
  text-align: center;
  line-height: 1.3;
}

@media (min-width: 769px) {
  .mobile-home {
    max-width: 560px;
    margin: 0 auto;
  }
}

@media (max-width: 768px) {
  .nav-group--learning :deep(.tile-grid) { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
  .nav-group--learning :deep(.tile) { align-items: center; min-height: 92px; padding: 12px 6px; gap: 8px; text-align: center; }
  .nav-group--learning :deep(.tile-chip) { width: 36px; height: 36px; }
  .nav-group--learning :deep(.tile-desc),
  .nav-group--learning :deep(.tile-corner) { display: none; }
  .nav-group--learning :deep(.tile-title) { font-size: 13px; }
  .compact-list { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 12px; padding: 2px 12px; }
  .compact-item { min-height: 56px; gap: 8px; }
  .compact-item:nth-last-child(-n+2) { border-bottom: 0; }
  .compact-icon { width: 32px; height: 32px; flex-basis: 32px; border-radius: 10px; }
  .compact-copy strong { font-size: 13px; }
  .compact-copy small, .compact-arrow { display: none; }
}
</style>
