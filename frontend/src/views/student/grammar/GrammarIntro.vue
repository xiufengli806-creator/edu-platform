<template>
  <div class="grammar-intro" v-loading="loading">
    <!-- 知识点列表模式（无 code 参数时） -->
    <template v-if="!topicCode">
      <LearnHubHeader title="语法知识介绍" description="点击知识点查看讲解内容">
        <template #icon><el-icon><Reading /></el-icon></template>
      </LearnHubHeader>

      <MobileTreeFilter v-if="isMobile && tree" :boards="tree.boards" :categories="scopeBoard?.children || []" :board="scopeBoard?.code" :category="scopeCategory?.code" @update:board="boardCode = $event" @update:category="categoryCode = $event" />
      <div v-if="tree" class="intro-tree">
        <div v-for="board in visibleBoards" :key="board.code" class="board-section">
          <h3 class="board-title">{{ board.icon }} {{ board.name }}</h3>
          <div v-for="cat in board.children" :key="cat.code" class="cat-group">
            <div class="cat-name">
              {{ cat.name }} <span class="cat-en">{{ cat.name_en }}</span>
            </div>
            <div class="cat-topics">
              <button
                v-for="topic in cat.children"
                :key="topic.code"
                type="button"
                class="topic-btn"
                :class="{
                  mastered: topic.status === 'mastered',
                  learning: topic.status === 'learning',
                }"
                @click="router.push('/student/grammar/intro/' + topic.code)"
              >
                {{ topic.name }}
              </button>
            </div>
          </div>
        </div>
      </div>
      <el-pagination v-if="isMobile && topicTotal > 6" v-model:current-page="catalogPage" :total="topicTotal" :page-size="6" layout="prev, pager, next" />
    </template>

    <!-- 详情模式（有 code 参数时） -->
    <template v-else>
      <div v-if="detail" class="topic-detail">
        <!-- 章节头：面包屑 + 大标题 + 状态 -->
        <div class="detail-hero">
          <div class="detail-breadcrumb">
            <span class="crumb crumb-link" @click="router.push('/student/grammar/intro')">
              {{ detail.board_label }}
            </span>
            <template v-if="ctx?.parent">
              <span class="crumb-sep">›</span>
              <span class="crumb crumb-link" @click="goTopic(ctx.parent.code)">
                {{ ctx.parent.name }}
              </span>
            </template>
            <span class="crumb-sep">›</span>
            <span class="crumb crumb-current">{{ detail.name }}</span>
          </div>

          <div class="hero-main">
            <div class="hero-text">
              <h2 class="detail-title">{{ detail.name }}</h2>
              <p class="detail-subtitle" v-if="detail.name_en">{{ detail.name_en }}</p>
            </div>
            <span v-if="!isCategory" class="status-pill" :class="'st-' + detail.status">
              {{ statusText }}
            </span>
          </div>
          <p class="detail-desc" v-if="detail.description">{{ detail.description }}</p>
        </div>

        <!-- 大类（level≤2）：本节知识点目录卡片 -->
        <div v-if="isCategory" class="cat-cards">
          <h3 class="area-title">
            本类知识点 <span class="area-count">{{ categoryChildren.length }} 个</span>
          </h3>
          <button
            v-for="(child, i) in categoryChildren"
            :key="child.code"
            type="button"
            class="cat-card"
            @click="goTopic(child.code)"
          >
            <span class="cat-card-no">{{ String(i + 1).padStart(2, '0') }}</span>
            <span class="cat-card-body">
              <span class="cat-card-name">
                {{ child.name }}
                <em v-if="child.name_en" class="cat-card-en">{{ child.name_en }}</em>
              </span>
              <span v-if="child.description" class="cat-card-desc">{{ child.description }}</span>
            </span>
            <span class="cat-card-dot" :class="'st-' + (child.status || 'not_started')"></span>
          </button>
        </div>

        <!-- 子知识点（level 3）：分层讲解 -->
        <template v-else>
          <div v-if="!detail.sections || detail.sections.length === 0" class="no-explain">
            <p>暂无讲解内容</p>
          </div>
          <SectionReader v-else :sections="detail.sections" variant="grammar" mobile-paged />
        </template>

        <!-- 底部：上一节 / 本节闯关 / 下一节 -->
        <div v-if="!isCategory" class="detail-footer">
          <button type="button" class="foot-btn" :disabled="!prevTopic" @click="prevTopic && goTopic(prevTopic.code)">
            <span class="foot-dir">← 上一节</span>
            <span class="foot-name">{{ prevTopic ? prevTopic.name : '已经是第一节了' }}</span>
          </button>
          <el-button type="primary" class="foot-challenge" @click="goChallenge">
            <el-icon><Trophy /></el-icon> 去闯关
          </el-button>
          <button type="button" class="foot-btn foot-next" :disabled="!nextTopic" @click="nextTopic && goTopic(nextTopic.code)">
            <span class="foot-dir">下一节 →</span>
            <span class="foot-name">{{ nextTopic ? nextTopic.name : '已经是最后一节了' }}</span>
          </button>
        </div>
        <div v-else class="detail-footer footer-cat">
          <el-button type="primary" plain class="foot-challenge" @click="goChallenge">
            <el-icon><Trophy /></el-icon> 闯关「{{ detail.name }}」全部知识点
          </el-button>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed, nextTick, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Reading, Trophy } from '@element-plus/icons-vue'
import { getGrammarTree, getTopicDetail } from '@/api/grammar'
import type { TreeResponse, TopicDetail, TopicNode, BoardSummary } from '@/api/grammar'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'
import SectionReader from '@/components/common/SectionReader.vue'
import MobileTreeFilter from '@/components/common/MobileTreeFilter.vue'
import { useMobileTreeScope } from '@/composables/useMobileTreeScope'
import { registerPageBack, unregisterPageBack } from '@/composables/usePageBack'

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const tree = ref<TreeResponse | null>(null)
const detail = ref<TopicDetail | null>(null)
const { isMobile, boardCode, categoryCode, page: catalogPage, board: scopeBoard, category: scopeCategory, total: topicTotal, visibleBoards } = useMobileTreeScope(computed(() => tree.value?.boards || []), String(route.query.board || ''))

const topicCode = computed(() => (route.params.code as string) || '')

const STATUS_TEXT: Record<string, string> = {
  not_started: '未开始',
  learning: '学习中',
  mastered: '已掌握',
}

const statusText = computed(() => STATUS_TEXT[detail.value?.status || 'not_started'])

// ---------- 知识树定位：面包屑 / 兄弟节点 / 大类子节点 ----------

interface NodeRef {
  node: TopicNode
  parent?: TopicNode
  siblings: TopicNode[]
  board: BoardSummary
}

function findNode(code: string): NodeRef | null {
  for (const board of tree.value?.boards || []) {
    for (const cat of board.children) {
      if (cat.code === code) return { node: cat, siblings: board.children, board }
      for (const t of cat.children || []) {
        if (t.code === code) return { node: t, parent: cat, siblings: cat.children || [], board }
      }
    }
  }
  return null
}

const ctx = computed(() => (topicCode.value ? findNode(topicCode.value) : null))

/** level≤2 且树上有子节点 → 大类章节页（列子知识点），否则为叶子讲解页 */
const isCategory = computed(() => {
  const d = detail.value
  if (!d || d.level > 2) return false
  return (ctx.value?.node.children?.length || 0) > 0
})

const categoryChildren = computed(() => ctx.value?.node.children || [])

const neighborIdx = computed(() => {
  const idx = ctx.value?.siblings.findIndex((s) => s.code === topicCode.value) ?? -1
  return idx
})

const prevTopic = computed(() => {
  const sib = ctx.value?.siblings || []
  return neighborIdx.value > 0 ? sib[neighborIdx.value - 1] : null
})

const nextTopic = computed(() => {
  const sib = ctx.value?.siblings || []
  return neighborIdx.value >= 0 && neighborIdx.value < sib.length - 1 ? sib[neighborIdx.value + 1] : null
})

// ---------- 导航 ----------

function goTopic(code: string) {
  router.push('/student/grammar/intro/' + code)
}

/**
 * 逐级后退（供全局 Android 返回键调用）：语法层级由数据决定、URL 不含父级，
 * 故不能靠路径截断。规则：叶子→所属大类，大类→介绍列表，列表→语法首页。
 * 返回 true 表示本次后退已被消费。
 */
function handleBack(): boolean {
  if (!topicCode.value) {
    // 介绍列表 → 语法首页
    router.push('/student/grammar')
    return true
  }
  if (isCategory.value) {
    // 大类（level≤2）→ 介绍列表
    router.push('/student/grammar/intro')
    return true
  }
  // 叶子（level 3）→ 所属大类；父级未知时回落到介绍列表
  const parent = ctx.value?.parent
  router.push(parent ? '/student/grammar/intro/' + parent.code : '/student/grammar/intro')
  return true
}

/** 去闯关：叶子带当前 code，大类带其全部子知识点 code */
function goChallenge() {
  const codes = isCategory.value
    ? categoryChildren.value.map((c) => c.code).join(',')
    : topicCode.value
  router.push({ path: '/student/grammar/challenge', query: { topics: codes } })
}

function scrollTop() {
  nextTick(() => {
    const container = document.querySelector('.mobile-main')
    if (container) container.scrollTo(0, 0)
    window.scrollTo(0, 0)
  })
}

// ---------- 数据加载 ----------

async function loadData() {
  loading.value = true
  try {
    if (topicCode.value) {
      // 列表内点击知识点会复用同一组件实例，需随 code 变化重新拉取
      detail.value = null
      detail.value = await getTopicDetail(topicCode.value)
      // 详情页需要 面包屑/上下节/大类子列表，补载知识树（失败不阻塞讲解展示）
      if (!tree.value) tree.value = await getGrammarTree().catch(() => null)
      scrollTop()
    } else {
      if (!tree.value) tree.value = await getGrammarTree()
    }
  } finally {
    loading.value = false
  }
}

// 监听路由参数：/intro(列表) 与 /intro/:code(详情) 复用同一组件，
// 仅在 code 变化时重新加载，否则详情会一直是空白的。
watch(topicCode, loadData, { immediate: true })

// 注册/注销逐级后退：本组件覆盖 列表/大类/叶子 三态，handleBack 内部按当前状态判断，
// 故只需挂载时注册一次、卸载时注销（切到其它模块组件即恢复默认返回逻辑）。
onMounted(() => registerPageBack(handleBack))
onUnmounted(() => unregisterPageBack(handleBack))
</script>

<style scoped>
.grammar-intro {
  max-width: 680px;
  margin: 0 auto;
  padding: 4px 0 16px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

/* ================= 列表模式 ================= */
.intro-tree {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.board-section {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  padding: 16px;
}

.board-title {
  margin: 0 0 12px;
  font-size: 16px;
  color: var(--text-primary);
}

.cat-group {
  margin-bottom: 12px;
}

.cat-group:last-child {
  margin-bottom: 0;
}

.cat-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 6px;
}

.cat-en {
  font-size: 12px;
  font-weight: 400;
  color: var(--text-tertiary);
}

.cat-topics {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.topic-btn {
  min-height: var(--touch-target);
  padding: 0 12px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-light);
  background: var(--bg-primary);
  font-size: 13px;
  color: var(--text-primary);
  cursor: pointer;
  transition: all 0.15s;
}

.topic-btn:hover {
  border-color: var(--color-primary);
  color: var(--color-primary);
}

.topic-btn.mastered {
  background: color-mix(in srgb, var(--color-success) 12%, var(--bg-primary));
  border-color: color-mix(in srgb, var(--color-success) 40%, transparent);
  color: var(--color-success);
}

.topic-btn.learning {
  background: color-mix(in srgb, var(--color-warning) 12%, var(--bg-primary));
  border-color: color-mix(in srgb, var(--color-warning) 40%, transparent);
  color: var(--color-warning);
}

/* ================= 详情：章节头 ================= */
.detail-hero {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: 16px;
  padding: 14px 16px 16px;
  position: relative;
  overflow: hidden;
}

/* 顶部一条板块色装饰带 */
.detail-hero::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 4px;
  background: linear-gradient(
    90deg,
    var(--color-primary),
    color-mix(in srgb, var(--color-primary) 40%, var(--color-success))
  );
}

.detail-breadcrumb {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--text-tertiary);
  margin: 4px 0 10px;
  flex-wrap: wrap;
}

.crumb {
  white-space: nowrap;
}

.crumb-link {
  color: var(--color-primary);
  cursor: pointer;
}

.crumb-link:hover {
  text-decoration: underline;
}

.crumb-sep {
  color: var(--text-quaternary, #ccc);
}

.crumb-current {
  color: var(--text-secondary);
}

.hero-main {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.detail-title {
  margin: 0 0 4px;
  font-size: 22px;
  font-weight: 800;
  color: var(--text-primary);
  line-height: 1.3;
}

.detail-subtitle {
  margin: 0;
  font-size: 14px;
  font-style: italic;
  color: var(--text-tertiary);
}

.detail-desc {
  margin: 10px 0 0;
  font-size: 14px;
  color: var(--text-secondary);
  line-height: 1.6;
}

.status-pill {
  flex-shrink: 0;
  margin-top: 4px;
  padding: 3px 10px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 600;
}

.status-pill.st-not_started {
  background: var(--bg-secondary, #f2f3f5);
  color: var(--text-tertiary);
}

.status-pill.st-learning {
  background: color-mix(in srgb, var(--color-warning) 14%, var(--bg-primary));
  color: var(--color-warning);
}

.status-pill.st-mastered {
  background: color-mix(in srgb, var(--color-success) 14%, var(--bg-primary));
  color: var(--color-success);
}

/* ================= 详情：大类章节页 ================= */
.cat-cards {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.area-title {
  margin: 4px 2px 0;
  font-size: 15px;
  color: var(--text-primary);
}

.area-count {
  font-size: 12px;
  font-weight: 400;
  color: var(--text-tertiary);
  margin-left: 4px;
}

.cat-card {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  text-align: left;
  padding: 13px 14px;
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: 14px;
  cursor: pointer;
  transition: all 0.15s;
}

.cat-card:hover {
  border-color: var(--color-primary);
  transform: translateY(-1px);
}

.cat-card-no {
  font-size: 17px;
  font-weight: 800;
  font-style: italic;
  color: color-mix(in srgb, var(--color-primary) 45%, transparent);
  font-variant-numeric: tabular-nums;
  flex-shrink: 0;
}

.cat-card-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.cat-card-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
}

.cat-card-en {
  font-size: 12px;
  font-weight: 400;
  font-style: italic;
  color: var(--text-tertiary);
  margin-left: 6px;
}

.cat-card-desc {
  font-size: 12.5px;
  color: var(--text-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.cat-card-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  flex-shrink: 0;
}

.cat-card-dot.st-learning {
  background: var(--color-warning);
}

.cat-card-dot.st-mastered {
  background: var(--color-success);
}

.cat-card-dot.st-not_started {
  background: var(--border-light, #dcdfe6);
}

/* ================= 详情：叶子讲解页 ================= */
.no-explain {
  text-align: center;
  padding: 40px 20px;
  color: var(--text-tertiary);
  background: var(--bg-primary);
  border: 1px dashed var(--border-light);
  border-radius: var(--radius-lg);
}

/* ================= 详情：底部导航 ================= */
.detail-footer {
  display: flex;
  align-items: stretch;
  gap: 10px;
  margin-top: 4px;
}

.detail-footer.footer-cat {
  justify-content: center;
}

.foot-btn {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 10px 12px;
  border-radius: 12px;
  border: 1px solid var(--border-light);
  background: var(--bg-primary);
  cursor: pointer;
  transition: all 0.15s;
}

.foot-btn:disabled {
  opacity: 0.45;
  cursor: default;
}

.foot-btn:not(:disabled):hover {
  border-color: var(--color-primary);
}

.foot-next {
  text-align: right;
  align-items: flex-end;
}

.foot-dir {
  font-size: 11px;
  color: var(--text-tertiary);
}

.foot-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
}

.foot-challenge {
  flex-shrink: 0;
  align-self: center;
}
</style>
