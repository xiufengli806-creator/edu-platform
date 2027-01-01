<template>
  <div class="learning-home english-home" data-subject="english" v-loading="loading">
    <LearningHero
      title="英语乐园"
      subtitle="口语出发站"
      description="每天一点点，稳步积累词汇与表达"
      watermark="💬"
      pattern="bubble"
    >
      <template #icon>
        <el-icon><Trophy /></el-icon>
      </template>
    </LearningHero>

    <LearnFocusCard
      v-bind="focusTask"
      @click="router.push(focusTask.path)"
    />

    <LearningHubSection title="常用学习" eyebrow="START HERE" hint="每天先完成一项">
      <LearnTileGrid :items="primaryEntries" layout="stacked" density="comfortable" :stagger="0" />
    </LearningHubSection>

    <MobileSectionSwitcher :items="[{ key: 'overview', label: '学习概览' }, { key: 'tools', label: '更多学习' }]" initial="tools">
    <template #overview>
    <LearningHubSection title="学习概览" tone="quiet" surface>
      <StatStrip
        :items="[
          { value: dueCards, label: '待复习', tone: 'warning' },
          { value: pendingReviewCount, label: '待复盘', tone: 'danger' },
          { value: weakCount, label: '薄弱点', tone: 'base' },
        ]"
      />
    </LearningHubSection>

    </template>
    <template #tools>
    <LearningHubSection title="更多英语工具" tone="quiet" hint="按需要选择">
      <LearnTileGrid :items="secondaryEntries" layout="list" :stagger="0" />
    </LearningHubSection>
    </template>
    </MobileSectionSwitcher>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  Trophy, Clock, Document, Reading, EditPen,
  Microphone, MapLocation, Headset, Film,
  Notebook, ChatDotRound, Service,
} from '@element-plus/icons-vue'
import { getPracticeOverview } from '@/api/practice'
import type { PracticeOverview } from '@/api/practice'
import { getTodayOverview } from '@/api/wordcards'
import type { TodayOverview } from '@/api/wordcards'
import LearningHero from '@/components/common/LearningHero.vue'
import LearnFocusCard from '@/components/common/LearnFocusCard.vue'
import LearnTileGrid from '@/components/common/LearnTileGrid.vue'
import StatStrip from '@/components/common/StatStrip.vue'
import LearningHubSection from '@/components/common/LearningHubSection.vue'
import MobileSectionSwitcher from '@/components/common/MobileSectionSwitcher.vue'
import type { LearnTileItem } from '@/components/common/learnTile'

const router = useRouter()
const loading = ref(false)
const overview = ref<PracticeOverview | null>(null)
const todayCards = ref<TodayOverview | null>(null)

const dueCards = computed(() => todayCards.value?.due_count ?? 0)
const pendingReviewCount = computed(() => overview.value?.pending_review.length ?? 0)
const weakCount = computed(() => overview.value?.weak_points.length ?? 0)

const focusTask = computed(() => {
  if (pendingReviewCount.value > 0) {
    return {
      icon: Document,
      title: '先完成一次练习复盘',
      description: '看看错在什么地方，再把同类题练扎实。',
      action: '去复盘',
      tag: `待复盘 ${pendingReviewCount.value} 次`,
      path: '/student/english/practice-home',
      accent: 'var(--color-danger)',
    }
  }
  if (dueCards.value > 0) {
    return {
      icon: Clock,
      title: '今天的单词复习等你完成',
      description: '用短时间回顾已学词汇，让记忆更牢。',
      action: '去复习',
      tag: `待复习 ${dueCards.value} 张`,
      path: '/student/english/wordcards/study?mode=review',
      accent: 'var(--color-warning)',
    }
  }
  return {
    icon: EditPen,
    title: '开始一组英语随手练',
    description: '选一个知识点，快速检查今天的理解情况。',
    action: '开始练习',
    tag: '约 5 分钟',
    path: '/student/english/practice-home',
    accent: 'var(--subject-base)',
  }
})

const entries = computed<LearnTileItem[]>(() => [
  { title: '背单词', desc: '完成今天的词汇复习', path: '/student/english/word-learn', color: '#10b981', icon: Reading, badge: dueCards.value },
  { title: '随手练', desc: '做一组知识点短练', path: '/student/english/practice-home', color: '#3b82f6', icon: EditPen, badge: weakCount.value },
  { title: 'Power Up 专项练习', desc: '按级别和单元练习', path: '/student/english/power-up', color: '#2563eb', icon: Notebook },
  { title: '课文角色扮演', desc: '跟读课文对话', path: '/student/english/roleplay', color: '#8b5cf6', icon: Microphone },
  { title: '英语语法', desc: '语法学习与闯关', path: '/student/grammar', color: '#f59e0b', icon: Notebook },
  { title: '情景对话', desc: '在场景中学表达', path: '/student/dialogue', color: '#14b8a6', icon: ChatDotRound },
  { title: '英语听写', desc: '听音辨词练拼写', path: '/student/english/dictation', color: '#f43f5e', icon: Headset },
  { title: '听力练习', desc: '听录音完成练习', path: '/student/english/listening', color: '#6366f1', icon: Service },
  { title: '视频跟读', desc: '看动画逐句跟读', path: '/student/videos', color: '#06b6d4', icon: Film },
  { title: '知识档案', desc: '查看知识掌握情况', path: '/student/knowledge-profile', color: '#0ea5e9', icon: MapLocation },
])

const primaryEntries = computed(() => entries.value.slice(0, 3))
const secondaryEntries = computed(() => entries.value.slice(3))

onMounted(async () => {
  loading.value = true
  // 首页只需角标/横幅数据，走 lite 模式（不下载数百 KB 知识点选单）；
  // 两个接口并行请求，避免串行等待拉长首屏时间
  try {
    const [ov, cards] = await Promise.all([
      getPracticeOverview(true).catch((error) => {
        console.error('Failed to load practice overview:', error)
        return null
      }),
      getTodayOverview().catch((error) => {
        console.error('Failed to load wordcard overview:', error)
        return null
      }),
    ])
    overview.value = ov
    todayCards.value = cards
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.english-home {
  max-width: 680px;
}
</style>
