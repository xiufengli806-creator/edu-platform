<template>
  <div class="grammar-home" v-loading="loading">
    <LearnHubHeader title="小学英语语法" description="系统学习语法知识，闯关检验掌握程度">
      <template #icon>
        <span style="font-size: 24px">📖</span>
      </template>
    </LearnHubHeader>

    <!-- 进度概览 -->
    <div class="stats-bar" v-if="progress">
      <div class="stat-item">
        <span class="stat-value">{{ progress.total_topics }}</span>
        <span class="stat-label">知识点</span>
      </div>
      <div class="stat-item">
        <span class="stat-value">{{ progress.mastered }}</span>
        <span class="stat-label">已掌握</span>
      </div>
      <div class="stat-item">
        <span class="stat-value">{{ progress.total_practice }}</span>
        <span class="stat-label">累计答题</span>
      </div>
      <div class="stat-item">
        <span class="stat-value">{{ progress.accuracy }}%</span>
        <span class="stat-label">正确率</span>
      </div>
    </div>

    <!-- 两大入口：与英语乐园同构的双列磁贴 -->
    <LearnTileGrid :items="entries" :layout="isMobile ? 'stacked' : 'row'" :stagger="0" />

    <!-- 知识树 -->
    <div class="tree-section" v-if="tree">
      <div v-for="board in tree.boards" :key="board.code" class="board-block">
        <div class="board-header" :role="isMobile ? 'link' : 'button'" tabindex="0" :aria-expanded="isMobile ? undefined : expandedBoards.has(board.code)" :aria-label="(isMobile ? '进入板块：' : '展开或收起板块：') + board.name"
          @click="toggleBoard(board.code)" @keydown.enter.prevent="toggleBoard(board.code)" @keydown.space.prevent="toggleBoard(board.code)">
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
          <el-icon class="expand-icon" :class="{ expanded: expandedBoards.has(board.code) }">
            <ArrowDown />
          </el-icon>
        </div>

        <div class="board-body" v-show="!isMobile && expandedBoards.has(board.code)">
          <div v-for="cat in board.children" :key="cat.code" class="category-block">
            <div class="category-header">
              <span class="category-name">{{ cat.name }}</span>
              <span class="category-en">{{ cat.name_en }}</span>
            </div>
            <div class="topic-list">
              <div
                v-for="topic in cat.children"
                :key="topic.code"
                class="topic-item"
                :class="'status-' + (topic.status || 'not_started')"
                @click="goToTopic(topic.code)"
              >
                <span class="topic-status-dot"></span>
                <span class="topic-name">{{ topic.name }}</span>
                <span class="topic-status-label">{{ topic.status_label }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { Reading, Trophy, ArrowDown } from '@element-plus/icons-vue'
import { getGrammarTree, getGrammarProgress } from '@/api/grammar'
import type { TreeResponse, GrammarProgress as GrammarProgressType } from '@/api/grammar'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'
import LearnTileGrid from '@/components/common/LearnTileGrid.vue'
import type { LearnTileItem } from '@/components/common/learnTile'
import { useDevice } from '@/composables/useDevice'

const router = useRouter()
const { isMobile } = useDevice()
const loading = ref(false)
const tree = ref<TreeResponse | null>(null)
const progress = ref<GrammarProgressType | null>(null)
const expandedBoards = reactive(new Set<string>())

const entries: LearnTileItem[] = [
  { title: '语法知识介绍', desc: '知识树逐点学，含例句要点', path: '/student/grammar/intro', color: 'var(--color-primary)', icon: Reading },
  { title: '语法闯关', desc: '混合出题，检验掌握程度', path: '/student/grammar/challenge', color: 'var(--color-warning)', icon: Trophy },
]

function toggleBoard(code: string) {
  if (isMobile.value) {
    router.push({ path: '/student/grammar/intro', query: { board: code } })
    return
  }
  if (expandedBoards.has(code)) {
    expandedBoards.delete(code)
  } else {
    expandedBoards.add(code)
  }
}

function boardPercent(board: { mastered_count: number; total_count: number }): number {
  if (!board.total_count) return 0
  return Math.round((board.mastered_count / board.total_count) * 100)
}

function goToTopic(code: string) {
  router.push(`/student/grammar/intro/${code}`)
}

onMounted(async () => {
  loading.value = true
  try {
    const [treeData, progressData] = await Promise.all([
      getGrammarTree().catch(() => null),
      getGrammarProgress().catch(() => null),
    ])
    tree.value = treeData
    progress.value = progressData
    // 默认展开第一个板块
    if (treeData?.boards.length) {
      expandedBoards.add(treeData.boards[0].code)
    }
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.grammar-home {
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

/* 知识树 */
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

.expand-icon {
  color: var(--text-tertiary);
  transition: transform 0.2s;
  flex-shrink: 0;
}

.expand-icon.expanded {
  transform: rotate(180deg);
}

.board-body {
  padding: 0 16px 14px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.category-block {
  border-left: 3px solid var(--color-primary);
  padding-left: 12px;
}

.category-header {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 6px;
}

.category-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.category-en {
  font-size: 12px;
  color: var(--text-tertiary);
}

.topic-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.topic-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: background 0.15s;
}

.topic-item:hover {
  background: var(--bg-secondary);
}

.topic-status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.status-not_started .topic-status-dot {
  background: var(--text-quaternary, #d0d0d0);
}

.status-learning .topic-status-dot {
  background: var(--color-warning);
}

.status-mastered .topic-status-dot {
  background: var(--color-success);
}

.topic-name {
  flex: 1;
  font-size: 13px;
  color: var(--text-primary);
}

.topic-status-label {
  font-size: 11px;
  color: var(--text-tertiary);
  flex-shrink: 0;
}

.status-mastered .topic-status-label {
  color: var(--color-success);
}

@media (max-width: 480px) {
  .stats-bar {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
