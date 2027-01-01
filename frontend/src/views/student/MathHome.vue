<template>
  <div class="learning-home math-home" data-subject="math" v-loading="loading">
    <LearningHero
      title="数学乐园"
      subtitle="思维实验室"
      description="每天练一练，把计算与应用练扎实"
      watermark="📐"
      pattern="grid"
    >
      <template #icon>
        <el-icon><TrendCharts /></el-icon>
      </template>
    </LearningHero>

    <LearnFocusCard
      v-bind="focusTask"
      @click="router.push(focusTask.path)"
    />

    <LearningHubSection title="常用学习" eyebrow="START HERE" hint="计算与思维训练">
      <LearnTileGrid :items="primaryEntries" layout="stacked" density="comfortable" :stagger="0" />
    </LearningHubSection>

    <MobileSectionSwitcher :items="[{ key: 'overview', label: '练习概览' }, { key: 'tools', label: '更多学习' }]" initial="tools">
    <template #overview>
    <LearningHubSection v-if="stats" title="练习概览" tone="quiet" surface>
      <StatStrip
        :items="[
          { value: stats.todayCount, label: '今日练题' },
          { value: stats.todayAccuracy + '%', label: '正确率' },
          { value: stats.totalSessions, label: '累计练习' },
          { value: stats.streakDays, label: '连续打卡', tone: 'success' },
        ]"
      />
    </LearningHubSection>

    </template>
    <template #tools>
    <LearningHubSection title="更多数学工具" tone="quiet" hint="按目标选择">
      <LearnTileGrid :items="secondaryEntries" layout="list" :stagger="0" />
    </LearningHubSection>
    </template>
    </MobileSectionSwitcher>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import {
  TrendCharts, Timer, EditPen, Trophy, Reading, MagicStick,
} from '@element-plus/icons-vue'
import request from '@/utils/request'
import LearningHero from '@/components/common/LearningHero.vue'
import LearnFocusCard from '@/components/common/LearnFocusCard.vue'
import LearnTileGrid from '@/components/common/LearnTileGrid.vue'
import StatStrip from '@/components/common/StatStrip.vue'
import LearningHubSection from '@/components/common/LearningHubSection.vue'
import MobileSectionSwitcher from '@/components/common/MobileSectionSwitcher.vue'
import type { LearnTileItem } from '@/components/common/learnTile'

const router = useRouter()
const loading = ref(false)
const todayCalcDone = ref(false)
const todayAccuracy = ref(0)
const streakDays = ref(0)
const stats = ref<{
  todayCount: number
  todayAccuracy: number
  totalSessions: number
  streakDays: number
} | null>(null)

async function loadStats() {
  loading.value = true
  try {
    const res = await request.get('/api/v1/math/stats/overview')
    const data = res.data
    todayCalcDone.value = data.today_calc_done || false
    todayAccuracy.value = data.today_accuracy || 0
    streakDays.value = data.streak_days || 0
    stats.value = {
      todayCount: data.today_count || 0,
      todayAccuracy: data.today_accuracy || 0,
      totalSessions: data.total_sessions || 0,
      streakDays: data.streak_days || 0,
    }
  } catch (e) {
    console.warn('加载数学统计失败', e)
    stats.value = { todayCount: 0, todayAccuracy: 0, totalSessions: 0, streakDays: 0 }
  } finally {
    loading.value = false
  }
}

onMounted(loadStats)

const focusTask = computed(() => {
  if (!todayCalcDone.value) {
    return {
      icon: Timer,
      title: '先完成今天的口算',
      description: '用一组短练习热身，把计算节奏稳下来。',
      action: '去练习',
      tag: '今日任务',
      path: '/student/math/calc-daily',
      accent: 'var(--color-warning)',
    }
  }
  return {
    icon: EditPen,
    title: '今日口算完成，继续巩固一个知识点',
    description: '选择薄弱知识点做几题，让今天的练习更有收获。',
    action: '继续练习',
    tag: `${todayAccuracy.value}% 正确率`,
    path: '/student/math/practice-home',
    accent: 'var(--color-success)',
  }
})

// 与英语乐园同构的双列磁贴；连续打卡天数走绿色小标签
const primaryEntries = computed<LearnTileItem[]>(() => [
  { title: '口算天天练', desc: '完成今天的限时口算', path: '/student/math/calc-daily', color: 'var(--color-info)', icon: Timer, tag: streakDays.value > 0 ? `连续${streakDays.value}天` : undefined },
  { title: '数学思维方法课', desc: '听讲解，做分层练习', path: '/student/math/thinking/knowledge-course/queue', color: '#c94f3d', icon: Reading, tag: '新版' },
])

const secondaryEntries = computed<LearnTileItem[]>(() => [
  { title: '数学随手练', desc: '知识点短练', path: '/student/math/practice-home', color: 'var(--color-success)', icon: EditPen },
  { title: '数学思维馆', desc: '浏览全部思维主题', path: '/student/math/thinking', color: '#3846a8', icon: MagicStick },
  { title: '数学闯关', desc: '闯关挑战，层层递进', path: '/student/math/challenge', color: 'var(--color-warning)', icon: Trophy },
  { title: '知识讲解', desc: '按单元查看讲解', path: '/student/explanations?from=math', color: 'var(--color-primary)', icon: Reading },
])
</script>

<style scoped>
.math-home {
  max-width: 680px;
}
</style>
