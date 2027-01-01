<template>
  <div class="dialogue-home" v-loading="loading">
    <LearnHubHeader title="情景对话" description="走进一个场景，把会用到的话一次学全">
      <template #icon>
        <span style="font-size: 24px">💬</span>
      </template>
    </LearnHubHeader>

    <!-- 进度概览 -->
    <div class="stats-bar" v-if="progress">
      <div class="stat-item">
        <span class="stat-value">{{ progress.total_scenes }}</span>
        <span class="stat-label">场景</span>
      </div>
      <div class="stat-item">
        <span class="stat-value">{{ progress.mastered }}</span>
        <span class="stat-label">已掌握</span>
      </div>
      <div class="stat-item">
        <span class="stat-value">{{ progress.total_practice }}</span>
        <span class="stat-label">练习次数</span>
      </div>
      <div class="stat-item">
        <span class="stat-value">{{ progress.accuracy }}%</span>
        <span class="stat-label">正确率</span>
      </div>
    </div>

    <!-- 两大入口：与英语乐园同构的双列磁贴 -->
    <LearnTileGrid :items="entries" />

    <!-- 板块速览：点卡片直接进板块目录页（场景列表已下沉到 DialogueIntro） -->
    <div class="tree-section" v-if="tree">
      <div class="tree-title">板块速览</div>
      <div v-for="board in tree.boards" :key="board.code" class="board-block">
        <div class="board-header" role="link" tabindex="0" :aria-label="'进入板块：' + board.name"
          @click="goToBoard(board.code)" @keydown.enter.prevent="goToBoard(board.code)" @keydown.space.prevent="goToBoard(board.code)">
          <span class="board-icon">{{ board.icon }}</span>
          <div class="board-info">
            <span class="board-name">{{ board.name }}</span>
            <span class="board-subtitle">{{ board.name_en }}</span>
          </div>
          <div class="board-progress">
            <span class="progress-text">{{ board.mastered_count }}/{{ board.total_count }}</span>
            <div class="progress-bar">
              <div class="progress-fill" :style="{ width: boardPercent(board) + '%' }"></div>
            </div>
          </div>
          <span class="board-enter">进入 ›</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Reading, Trophy } from '@element-plus/icons-vue'
import { getDialogueTree, getDialogueProgress } from '@/api/dialogue'
import type { TreeResponse, DialogueProgress } from '@/api/dialogue'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'
import LearnTileGrid from '@/components/common/LearnTileGrid.vue'
import type { LearnTileItem } from '@/components/common/learnTile'

const router = useRouter()
const loading = ref(false)
const tree = ref<TreeResponse | null>(null)
const progress = ref<DialogueProgress | null>(null)

const entries: LearnTileItem[] = [
  { title: '场景对话学习', desc: '按场景学高频表达', path: '/student/dialogue/intro', color: 'var(--color-primary)', icon: Reading },
  { title: '对话闯关', desc: '情景应答、补全对话', path: '/student/dialogue/challenge', color: 'var(--color-warning)', icon: Trophy },
]

function goToBoard(code: string) {
  router.push(`/student/dialogue/intro/${code}`)
}

function boardPercent(board: { mastered_count: number; total_count: number }): number {
  if (!board.total_count) return 0
  return Math.round((board.mastered_count / board.total_count) * 100)
}

onMounted(async () => {
  loading.value = true
  try {
    const [treeData, progressData] = await Promise.all([
      getDialogueTree().catch(() => null),
      getDialogueProgress().catch(() => null),
    ])
    tree.value = treeData
    progress.value = progressData
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.dialogue-home {
  max-width: 680px;
  margin: 0 auto;
  padding: 4px 0 16px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.stats-bar {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 10px;
}

.stat-item {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  padding: 10px 8px;
  text-align: center;
  display: flex;
  flex-direction: column;
}

.stat-value {
  font-family: var(--font-family-display);
  font-size: 20px;
  font-weight: 700;
  color: var(--color-primary);
}

.stat-label {
  font-size: 11px;
  color: var(--text-tertiary);
  margin-top: 2px;
}

/* 场景树 */
.tree-section {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.board-block {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  overflow: hidden;
}

.board-header {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 16px;
  cursor: pointer;
  transition: background 0.15s;
}

.board-header:hover {
  background: var(--bg-secondary);
}

.board-icon {
  font-size: 24px;
  flex-shrink: 0;
}

.board-info {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.board-name {
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary);
}

.board-subtitle {
  font-size: 12px;
  color: var(--text-tertiary);
}

.board-progress {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
  flex-shrink: 0;
}

.progress-text {
  font-size: 12px;
  color: var(--text-secondary);
  font-weight: 600;
}

.progress-bar {
  width: 60px;
  height: 6px;
  background: var(--bg-secondary);
  border-radius: 3px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: var(--color-success);
  border-radius: 3px;
  transition: width 0.3s;
}

.board-enter {
  font-size: 12px;
  color: var(--color-primary);
  flex-shrink: 0;
}

.tree-title {
  margin: 0 2px 8px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-secondary);
}

@media (max-width: 480px) {
  .stats-bar {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
