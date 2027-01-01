<template>
  <div class="learning-home literacy-home" data-subject="literacy" v-loading="loading">
    <LearningHero
      title="识字乐园"
      subtitle="纸上字工坊"
      description="跟着进度学字、读故事、做小测"
      watermark="文"
      pattern="tianzige"
    >
      <template #icon>
        <el-icon><Collection /></el-icon>
      </template>
    </LearningHero>

    <LearnFocusCard
      v-bind="focusTask"
      @click="openFocusTask"
    />

    <LearningHubSection title="常用学习" eyebrow="START HERE" hint="认字与拼音基础">
      <LearnTileGrid :items="primaryEntries" layout="stacked" density="comfortable" :stagger="0" />
    </LearningHubSection>

    <MobileSectionSwitcher :items="[{ key: 'overview', label: '识字进度' }, { key: 'tools', label: '更多学习' }]" initial="tools">
    <template #overview>
    <LearningHubSection title="识字进度" tone="quiet" surface>
      <div class="overview-card">
        <div class="overview-head">
          <div class="overview-title">总掌握进度</div>
          <div class="overview-rate">{{ overview?.mastery_rate ?? 0 }}%</div>
        </div>
        <ProgressPath :percent="overview?.mastery_rate ?? 0" :show-bar="true" />
      </div>
      <StatStrip
        :items="[
          { value: overview?.mastered ?? 0, label: '已掌握', tone: 'success' },
          { value: overview?.learning ?? 0, label: '学习中', tone: 'warning' },
          { value: `${overview?.story_finished ?? 0}/${overview?.story_total ?? 0}`, label: '故事', tone: 'info' },
          { value: overview?.quiz_count ? (overview.quiz_accuracy + '%') : '-', label: '正确率', tone: 'info' },
        ]"
      />
    </LearningHubSection>

    </template>
    <template #tools>
    <LearningHubSection title="更多识字工具" tone="quiet" hint="故事、复习与闯关">
      <LearnTileGrid :items="secondaryEntries" layout="list" :stagger="0" />
    </LearningHubSection>
    </template>
    </MobileSectionSwitcher>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Reading, Collection, EditPen } from '@element-plus/icons-vue'
import { useAuthStore } from '@/store/auth'
import { getGroupItems } from '@/config/mobileNav'
import { getLiteracyOverview } from '@/api/characters'
import type { LiteracyOverview } from '@/api/characters'
import LearningHero from '@/components/common/LearningHero.vue'
import LearnFocusCard from '@/components/common/LearnFocusCard.vue'
import ProgressPath from '@/components/common/ProgressPath.vue'
import StatStrip from '@/components/common/StatStrip.vue'
import LearnTileGrid from '@/components/common/LearnTileGrid.vue'
import LearningHubSection from '@/components/common/LearningHubSection.vue'
import MobileSectionSwitcher from '@/components/common/MobileSectionSwitcher.vue'
import type { LearnTileItem } from '@/components/common/learnTile'

const router = useRouter()
const authStore = useAuthStore()

const loading = ref(false)
const overview = ref<LiteracyOverview | null>(null)

const literacyItems = computed(() => getGroupItems('literacy', authStore.user?.role))

// 功能入口 → 磁贴：与乐园页共用 LearnTileGrid，主题色走识字 --subject-base
const entryTiles = computed<LearnTileItem[]>(() =>
  literacyItems.value.map((it) => ({
    title: it.label,
    desc: it.description,
    path: it.path,
    icon: it.icon,
    color: 'var(--subject-base)',
    corner: it.corner,
  })),
)

const primaryEntries = computed(() => entryTiles.value.slice(0, 2))
const secondaryEntries = computed(() => entryTiles.value.slice(2))

const focusTask = computed(() => {
  const recent = overview.value?.recent_story
  if (recent && !recent.completed_at) {
    return {
      icon: Reading,
      title: `继续阅读《${recent.title || '未命名故事'}》`,
      description: '读完故事后做一组小测，把认识的字用起来。',
      action: '继续阅读',
      tag: '进行中的故事',
      accent: 'var(--subject-base)',
      storyId: recent.id,
    }
  }
  if ((overview.value?.learning ?? 0) > 0) {
    return {
      icon: EditPen,
      title: '继续巩固正在学习的生字',
      description: '从识字本回顾今天的字、词语和例句。',
      action: '去巩固',
      tag: `学习中 ${overview.value?.learning ?? 0} 个`,
      accent: 'var(--color-warning)',
      path: '/student/character-book',
    }
  }
  return {
    icon: Collection,
    title: '开始今天的识字学习',
    description: '从一个单元开始，把字形、读音和用法连起来。',
    action: '开始学习',
    tag: '今日学习',
    accent: 'var(--subject-base)',
    path: '/student/characters',
  }
})

function openFocusTask() {
  const { storyId, path } = focusTask.value
  if (storyId) {
    openStory(storyId)
    return
  }
  if (path) router.push(path)
}

function openStory(storyId: string) {
  router.push(`/student/story/${storyId}`)
}

async function loadOverview() {
  loading.value = true
  try {
    overview.value = await getLiteracyOverview()
  } catch (error) {
    console.error('Failed to load literacy overview:', error)
  } finally {
    loading.value = false
  }
}

onMounted(loadOverview)
</script>

<style scoped>
.literacy-home {
  max-width: 720px;
}

.overview-card {
  padding: 2px 3px 12px;
}

.overview-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 8px;
}

.overview-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
}

.overview-rate {
  font-family: var(--font-family-display);
  font-size: 24px;
  font-weight: 700;
  color: var(--color-success);
}
</style>
