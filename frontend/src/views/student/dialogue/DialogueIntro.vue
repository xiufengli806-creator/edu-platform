<template>
  <div class="dialogue-intro" v-loading="loading">

    <!-- ================= 状态一：场景总览（无 code） ================= -->
    <template v-if="!sceneCode">
      <LearnHubHeader title="场景对话学习" description="按板块进入，逐个拿下高频表达与对话">
        <template #icon><el-icon><Reading /></el-icon></template>
      </LearnHubHeader>

      <div v-if="tree" class="tree-summary">
        <span class="ts-label">整体进度</span>
        <div class="ts-bar">
          <div class="ts-fill" :style="{ width: overallPct + '%' }"></div>
        </div>
        <span class="ts-num">{{ tree.total_mastered }}/{{ tree.total_scenes }} 已掌握</span>
      </div>

      <div v-if="tree" class="intro-tree">
        <div
          v-for="board in tree.boards"
          :key="board.code"
          class="board-section"
          :style="{ '--board-c': boardTint(board.code) }"
        >
          <div class="board-head" @click="goBoard(board.code)">
            <span class="board-icon">{{ board.icon }}</span>
            <div class="board-meta">
              <span class="board-name">
                {{ board.name }}<span v-if="board.name_en" class="board-en">{{ board.name_en }}</span>
              </span>
              <div class="board-prog">
                <div class="mini-bar"><div class="mini-fill" :style="{ width: boardPct(board) + '%' }"></div></div>
                <span class="mini-num">{{ board.mastered_count }}/{{ board.total_count }}</span>
              </div>
            </div>
            <span class="board-enter">进入 ›</span>
          </div>

          <div v-if="!isMobile" class="scene-chips">
            <button
              v-for="scene in board.children"
              :key="scene.code"
              type="button"
              class="scene-btn"
              :class="{
                mastered: scene.status === 'mastered',
                learning: scene.status === 'learning',
              }"
              @click="goTopic(scene.code)"
            >
              {{ scene.name }}
            </button>
          </div>
        </div>
      </div>
    </template>

    <!-- ================= 状态二 / 三：板块页 与 场景讲解页 ================= -->
    <template v-else>
      <div v-if="detail" class="scene-detail" :style="heroStyle">
        <!-- 章节封面：面包屑 + 层级定位 + 大标题 + 板块场景点阵 -->
        <div class="detail-hero" :class="{ 'is-board': isBoard }">
          <span class="hero-watermark" aria-hidden="true">{{ boardIcon }}</span>
          <div class="detail-breadcrumb">
            <span class="crumb crumb-link" @click="router.push('/student/dialogue/intro')">场景对话学习</span>
            <span class="crumb-sep">›</span>
            <span
              class="crumb"
              :class="isBoard ? 'crumb-current' : 'crumb-link'"
              @click="!isBoard && goBoard(currentBoardCode)"
            >
              {{ detail.board_label }}
            </span>
            <template v-if="!isBoard">
              <span class="crumb-sep">›</span>
              <span class="crumb crumb-current">{{ detail.name }}</span>
            </template>
          </div>

          <div class="hero-main">
            <div class="hero-text">
              <p class="hero-kicker">
                <template v-if="!isBoard && boardScenes.length">
                  第 {{ neighborIdx + 1 }} / {{ boardScenes.length }} 个场景
                </template>
                <template v-else-if="isBoard">本板块场景目录</template>
              </p>
              <h2 class="detail-title">{{ detail.name }}</h2>
              <p class="detail-subtitle" v-if="detail.name_en">{{ detail.name_en }}</p>
            </div>
            <span v-if="!isBoard" class="status-pill" :class="'st-' + detail.status">{{ statusText }}</span>
            <span v-else class="status-pill st-count">
              {{ currentBoard?.mastered_count ?? 0 }}/{{ currentBoard?.total_count ?? 0 }} 已掌握
            </span>
          </div>
          <p class="detail-desc" v-if="detail.description">{{ detail.description }}</p>

          <!-- 板块内场景跳板：状态着色，当前位置描边，横向可滑 -->
          <div v-if="!isBoard && boardScenes.length > 1" class="scene-dots">
            <button
              v-for="(s, si) in boardScenes"
              :key="s.code"
              type="button"
              class="sd"
              :class="['st-' + (s.status || 'not_started'), { current: si === neighborIdx }]"
              :title="s.name"
              :aria-label="`第 ${si + 1} 个场景：${s.name}`"
              @click="goTopic(s.code)"
            >
              {{ si + 1 }}
            </button>
          </div>

          <div v-if="isBoard && currentBoard" class="hero-prog">
            <div class="mini-bar"><div class="mini-fill" :style="{ width: boardPct(currentBoard) + '%' }"></div></div>
          </div>
        </div>

        <!-- 板块层：本板块场景目录卡片 -->
        <div v-if="isBoard" class="cat-cards">
          <h3 class="area-title">
            本板块场景 <span class="area-count">{{ boardScenes.length }} 个</span>
          </h3>
          <button
            v-for="(scene, i) in visibleScenes"
            :key="scene.code"
            type="button"
            class="cat-card"
            @click="goTopic(scene.code)"
          >
            <span class="cat-card-no">{{ String(i + 1 + (isMobile ? (scenePage - 1) * 6 : 0)).padStart(2, '0') }}</span>
            <span class="cat-card-body">
              <span class="cat-card-name">
                {{ scene.name }}
                <em v-if="scene.name_en" class="cat-card-en">{{ scene.name_en }}</em>
              </span>
              <span v-if="scene.description" class="cat-card-desc">{{ scene.description }}</span>
            </span>
            <span class="cat-card-dot" :class="'st-' + (scene.status || 'not_started')"></span>
          </button>
          <el-pagination v-if="isMobile && boardScenes.length > 6" v-model:current-page="scenePage" :total="boardScenes.length" :page-size="6" layout="prev, pager, next" />
        </div>

        <!-- 场景层：四维讲解（各维版式由共用阅读器按形态分派） -->
        <template v-else>
          <div class="sections-area">
            <div v-if="!detail.sections || detail.sections.length === 0" class="no-explain">
              <p>该场景内容整理中，敬请期待</p>
            </div>
            <SectionReader
              mobile-paged
              v-else
              :sections="detail.sections"
              variant="dialogue"
              playable
              :playing-key="playingKey"
              @play="onPlayLine"
            />
          </div>
        </template>

        <!-- 底部：上一/下一 + 闯关 -->
        <div v-if="!isBoard" class="detail-footer">
          <button type="button" class="foot-btn" :disabled="!prevScene" @click="prevScene && goTopic(prevScene.code)">
            <span class="foot-dir">← 上一场景</span>
            <span class="foot-name">{{ prevScene ? prevScene.name : '已经是第一个了' }}</span>
          </button>
          <el-button type="primary" class="foot-challenge" @click="goChallenge">
            <el-icon><Trophy /></el-icon> 去闯关
          </el-button>
          <button type="button" class="foot-btn foot-next" :disabled="!nextScene" @click="nextScene && goTopic(nextScene.code)">
            <span class="foot-dir">下一场景 →</span>
            <span class="foot-name">{{ nextScene ? nextScene.name : '已经是最后一个了' }}</span>
          </button>
        </div>
        <div v-else class="detail-footer">
          <button type="button" class="foot-btn" :disabled="!prevBoard" @click="prevBoard && goBoard(prevBoard.code)">
            <span class="foot-dir">← 上一板块</span>
            <span class="foot-name">{{ prevBoard ? prevBoard.name : '已经是第一个了' }}</span>
          </button>
          <el-button type="primary" plain class="foot-challenge" @click="goChallenge">
            <el-icon><Trophy /></el-icon> 闯关「{{ detail.name }}」全部场景
          </el-button>
          <button type="button" class="foot-btn foot-next" :disabled="!nextBoard" @click="nextBoard && goBoard(nextBoard.code)">
            <span class="foot-dir">下一板块 →</span>
            <span class="foot-name">{{ nextBoard ? nextBoard.name : '已经是最后一个了' }}</span>
          </button>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed, nextTick, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Reading, Trophy } from '@element-plus/icons-vue'
import { getDialogueTree, getSceneDetail } from '@/api/dialogue'
import type { TreeResponse, SceneDetail, SceneNode, BoardSummary } from '@/api/dialogue'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'
import SectionReader from '@/components/common/SectionReader.vue'
import { useDevice } from '@/composables/useDevice'
import { fetchTTS } from '@/api/speech'
import { registerPageBack, unregisterPageBack } from '@/composables/usePageBack'

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const tree = ref<TreeResponse | null>(null)
const { isMobile } = useDevice()
const scenePage = ref(1)
const visibleScenes = computed(() => isMobile.value ? boardScenes.value.slice((scenePage.value - 1) * 6, scenePage.value * 6) : boardScenes.value)
watch(() => route.params.code, () => { scenePage.value = 1 })
const detail = ref<SceneDetail | null>(null)

const sceneCode = computed(() => (route.params.code as string) || '')

const STATUS_TEXT: Record<string, string> = {
  not_started: '未开始',
  learning: '学习中',
  mastered: '已掌握',
}

const statusText = computed(() => STATUS_TEXT[detail.value?.status || 'not_started'])

// ---------- 层级定位：面包屑 / 兄弟节点 / 板块场景 ----------

/** level≤1 且树里有该板块 → 板块目录页；否则为场景讲解页 */
const isBoard = computed(() => (detail.value?.level ?? 99) <= 1)

const currentBoard = computed<BoardSummary | null>(() => {
  const boards = tree.value?.boards || []
  if (isBoard.value) return boards.find((b) => b.code === sceneCode.value) || null
  const code = detail.value?.code || sceneCode.value
  return boards.find((b) => b.children.some((s) => s.code === code)) || null
})

const currentBoardCode = computed(() => currentBoard.value?.code || detail.value?.board || '')

const boardScenes = computed<SceneNode[]>(() => currentBoard.value?.children || [])

const overallPct = computed(() => {
  const t = tree.value
  if (!t || !t.total_scenes) return 0
  return Math.round((t.total_mastered / t.total_scenes) * 100)
})

function boardPct(board: { mastered_count: number; total_count: number }): number {
  if (!board.total_count) return 0
  return Math.round((board.mastered_count / board.total_count) * 100)
}

const neighborIdx = computed(() =>
  boardScenes.value.findIndex((s) => s.code === sceneCode.value)
)

const prevScene = computed(() =>
  neighborIdx.value > 0 ? boardScenes.value[neighborIdx.value - 1] : null
)

const nextScene = computed(() =>
  neighborIdx.value >= 0 && neighborIdx.value < boardScenes.value.length - 1
    ? boardScenes.value[neighborIdx.value + 1]
    : null
)

const boardIdx = computed(() =>
  (tree.value?.boards || []).findIndex((b) => b.code === sceneCode.value)
)

const prevBoard = computed(() =>
  boardIdx.value > 0 ? (tree.value?.boards || [])[boardIdx.value - 1] : null
)

const nextBoard = computed(() => {
  const boards = tree.value?.boards || []
  return boardIdx.value >= 0 && boardIdx.value < boards.length - 1 ? boards[boardIdx.value + 1] : null
})

// ---------- 板块主题：封面用板块色与图标建立层级识别 ----------

// 五个板块主色：色相互拉开，且避开学习模式的陶土橙主题色（#c45c26）
const BOARD_TINT: Record<string, string> = {
  home: '#b3324f',
  school: '#2f6fed',
  public_places: '#0f9d76',
  travel: '#0891b2',
  social: '#7c3aed',
}

const FALLBACK_TINT = ['#b3324f', '#2f6fed', '#0f9d76', '#0891b2', '#7c3aed', '#be185d']

const boardIcon = computed(() => currentBoard.value?.icon || '💬')

/** 板块→主色：总览卡与详情页封面用同一色，颜色即层级位置 */
function boardTint(code: string): string {
  const idx = (tree.value?.boards || []).findIndex((b) => b.code === code)
  return BOARD_TINT[code] || FALLBACK_TINT[Math.max(idx, 0) % FALLBACK_TINT.length]
}

/** 注入 --board-c 供封面、装饰带、目录卡共用 */
const heroStyle = computed(() => ({
  '--board-c': boardTint(currentBoardCode.value || detail.value?.board || ''),
}) as Record<string, string>)

// ---------- 逐句发音：英文句子点击即播，同一对话内两个角色分女/男声 ----------

// NLS 实测可用英文音色（与听力模块一致）
const VOICE_FEMALE = 'Abby'
const VOICE_MALE = 'Eric'

const playingKey = ref('')
let lineAudio: HTMLAudioElement | null = null

async function onPlayLine(payload: { text: string; key: string; vi: number }) {
  if (lineAudio) { try { lineAudio.pause() } catch { /* ignore */ } }
  playingKey.value = payload.key
  const voice = payload.vi % 2 === 1 ? VOICE_MALE : VOICE_FEMALE
  try {
    const url = await fetchTTS(payload.text, 'en_word', voice)
    const audio = new Audio(url)
    lineAudio = audio
    audio.onended = () => {
      URL.revokeObjectURL(url)
      if (playingKey.value === payload.key) playingKey.value = ''
    }
    audio.onerror = () => {
      URL.revokeObjectURL(url)
      if (playingKey.value === payload.key) playingKey.value = ''
    }
    await audio.play().catch(() => {
      URL.revokeObjectURL(url)
      if (playingKey.value === payload.key) playingKey.value = ''
    })
  } catch (e) {
    console.warn('sentence TTS failed:', e)
    if (playingKey.value === payload.key) playingKey.value = ''
  }
}

function stopLineAudio() {
  if (lineAudio) { try { lineAudio.pause() } catch { /* ignore */ } }
  lineAudio = null
  playingKey.value = ''
}

// ---------- 导航 ----------

function goTopic(code: string) {
  router.push('/student/dialogue/intro/' + code)
}

function goBoard(code: string) {
  router.push('/student/dialogue/intro/' + code)
}

/** 去闯关：场景页只练当前场景，板块页练本板块全部场景 */
function goChallenge() {
  const codes = isBoard.value ? boardScenes.value.map((s) => s.code).join(',') : sceneCode.value
  const label = detail.value?.name || ''
  router.push({ path: '/student/dialogue/challenge', query: { scenes: codes, label } })
}

/**
 * 逐级后退（供全局 Android 返回键调用）：
 * 场景 → 所属板块，板块 → 场景总览，总览 → 情景对话首页。
 * 返回 true 表示本次后退已被消费。
 */
function handleBack(): boolean {
  if (!sceneCode.value) {
    router.push('/student/dialogue')
    return true
  }
  if (isBoard.value) {
    router.push('/student/dialogue/intro')
    return true
  }
  const parent = currentBoardCode.value
  router.push(parent ? '/student/dialogue/intro/' + parent : '/student/dialogue/intro')
  return true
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
    if (sceneCode.value) {
      // 列表内点击场景会复用同一组件实例，需随 code 变化重新拉取
      detail.value = null
      detail.value = await getSceneDetail(sceneCode.value)
      // 详情页需要 面包屑/上下场景/板块列表，补载场景树（失败不阻塞讲解展示）
      if (!tree.value) tree.value = await getDialogueTree().catch(() => null)
      scrollTop()
    } else {
      if (!tree.value) tree.value = await getDialogueTree()
    }
  } finally {
    loading.value = false
  }
}

// 监听路由参数：/intro(总览) 与 /intro/:code(板块/场景) 复用同一组件，
// 仅在 code 变化时重新加载，否则详情会一直是空白的。
watch(sceneCode, loadData, { immediate: true })

// 注册/注销逐级后退：本组件覆盖 总览/板块/场景 三态，handleBack 内部按当前状态判断，
// 故只需挂载时注册一次、卸载时注销（切到其它模块组件即恢复默认返回逻辑）。
onMounted(() => registerPageBack(handleBack))
onUnmounted(() => {
  unregisterPageBack(handleBack)
  stopLineAudio()
})
</script>

<style scoped>
.dialogue-intro {
  max-width: 680px;
  margin: 0 auto;
  padding: 4px 0 16px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

/* ================= 总览模式 ================= */
.tree-summary {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
}

.ts-label {
  font-size: 12px;
  color: var(--text-tertiary);
  flex-shrink: 0;
}

.ts-bar {
  flex: 1;
  height: 6px;
  border-radius: 3px;
  background: var(--bg-secondary, #f2f3f5);
  overflow: hidden;
}

.ts-fill {
  height: 100%;
  border-radius: 3px;
  background: linear-gradient(
    90deg,
    var(--color-primary),
    color-mix(in srgb, var(--color-primary) 40%, var(--color-success))
  );
  transition: width 0.4s ease;
}

.ts-num {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
  flex-shrink: 0;
  font-variant-numeric: tabular-nums;
}

.intro-tree {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.board-section {
  position: relative;
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  padding: 14px 16px 16px;
  overflow: hidden;
}

/* 左侧板块色细带：不依赖文字就能分组 */
.board-section::before {
  content: '';
  position: absolute;
  top: 0;
  bottom: 0;
  left: 0;
  width: 3px;
  background: linear-gradient(
    180deg,
    var(--board-c),
    color-mix(in srgb, var(--board-c) 35%, transparent)
  );
}

.board-head {
  display: flex;
  align-items: center;
  gap: 12px;
  cursor: pointer;
}

.board-icon {
  font-size: 20px;
  line-height: 1;
  flex-shrink: 0;
  width: 34px;
  height: 34px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 10px;
  background: color-mix(in srgb, var(--board-c, var(--color-primary)) 12%, var(--bg-primary));
  border: 1px solid color-mix(in srgb, var(--board-c, var(--color-primary)) 22%, transparent);
}

.board-meta {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.board-name {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-primary);
}

.board-en {
  font-size: 12px;
  font-weight: 400;
  font-style: italic;
  color: var(--text-tertiary);
  margin-left: 6px;
}

.board-prog {
  display: flex;
  align-items: center;
  gap: 8px;
}

.mini-bar {
  flex: 1;
  height: 5px;
  border-radius: 3px;
  background: var(--bg-secondary, #f2f3f5);
  overflow: hidden;
}

.mini-fill {
  height: 100%;
  border-radius: 3px;
  background: var(--color-success);
  transition: width 0.4s ease;
}

.mini-num {
  font-size: 11.5px;
  color: var(--text-tertiary);
  font-variant-numeric: tabular-nums;
  flex-shrink: 0;
}

.board-enter {
  font-size: 12px;
  font-weight: 600;
  color: var(--board-c, var(--color-primary));
  flex-shrink: 0;
}

.board-head:hover .board-name {
  color: var(--board-c, var(--color-primary));
}

.scene-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px dashed var(--border-light);
}

.scene-btn {
  padding: 6px 12px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-light);
  background: var(--bg-primary);
  font-size: 13px;
  color: var(--text-primary);
  cursor: pointer;
  transition: all 0.15s;
}

.scene-btn:hover {
  border-color: var(--color-primary);
  color: var(--color-primary);
}

.scene-btn.mastered {
  background: color-mix(in srgb, var(--color-success) 12%, var(--bg-primary));
  border-color: color-mix(in srgb, var(--color-success) 40%, transparent);
  color: var(--color-success);
}

.scene-btn.learning {
  background: color-mix(in srgb, var(--color-warning) 12%, var(--bg-primary));
  border-color: color-mix(in srgb, var(--color-warning) 40%, transparent);
  color: var(--color-warning);
}

/* ================= 详情：章节头 ================= */
.scene-detail {
  --board-c: var(--color-primary);
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

/* 页面底：从封面往下渐隐的板块色，拉开“底”与“卡”的空间层次 */
.scene-detail::before {
  content: '';
  position: absolute;
  top: -18px;
  left: -16px;
  right: -16px;
  height: 260px;
  z-index: -1;
  background: radial-gradient(
    90% 100% at 78% 0%,
    color-mix(in srgb, var(--board-c) 20%, transparent) 0%,
    transparent 70%
  );
  pointer-events: none;
}

.detail-hero {
  position: relative;
  overflow: hidden;
  padding: 15px 16px 17px;
  border-radius: 18px;
  border: 1px solid color-mix(in srgb, var(--board-c) 22%, var(--border-light));
  background:
    radial-gradient(
      120% 88% at 100% 0%,
      color-mix(in srgb, var(--board-c) 15%, transparent) 0%,
      transparent 60%
    ),
    linear-gradient(
      180deg,
      color-mix(in srgb, var(--board-c) 6%, var(--bg-primary)),
      var(--bg-primary) 55%
    );
  box-shadow: 0 10px 26px -18px color-mix(in srgb, var(--board-c) 80%, transparent);
}

/* 顶部板块色装饰带 */
.detail-hero::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 5px;
  background: linear-gradient(
    90deg,
    var(--board-c),
    color-mix(in srgb, var(--board-c) 55%, #ffffff) 55%,
    color-mix(in srgb, var(--board-c) 70%, var(--color-success))
  );
}

/* 板块图标水印：给封面一个记忆点，不抢文字 */
.hero-watermark {
  position: absolute;
  top: 44px;
  right: -4px;
  font-size: 84px;
  line-height: 1;
  opacity: 0.1;
  transform: rotate(-8deg);
  pointer-events: none;
  user-select: none;
}

.hero-kicker {
  margin: 0 0 5px;
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.4px;
  color: color-mix(in srgb, var(--board-c) 75%, var(--text-secondary));
}

.detail-breadcrumb {
  position: relative;
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--text-tertiary);
  margin: 4px 0 12px;
  flex-wrap: wrap;
}

.crumb {
  white-space: nowrap;
}

.crumb-link {
  padding: 2px 8px;
  border-radius: 9px;
  background: color-mix(in srgb, var(--board-c) 9%, transparent);
  color: color-mix(in srgb, var(--board-c) 85%, var(--text-primary));
  cursor: pointer;
}

.crumb-link:hover {
  background: color-mix(in srgb, var(--board-c) 16%, transparent);
}

.crumb-sep {
  color: var(--text-quaternary, #ccc);
}

.crumb-current {
  color: var(--text-secondary);
}

.hero-main {
  position: relative;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.detail-title {
  margin: 0 0 4px;
  font-size: 24px;
  font-weight: 800;
  letter-spacing: -0.3px;
  color: var(--text-primary);
  line-height: 1.25;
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

.hero-prog {
  margin-top: 12px;
}

/* 板块内场景跳板 */
.scene-dots {
  position: relative;
  display: flex;
  /* 间距 10px + 节点 34px = 44px 节距，相邻节点的 44px 命中区刚好相接不重叠（审计 F12） */
  gap: 10px;
  margin-top: 14px;
  /* 上下左右留 6px，让 44px 命中区不被本滚动容器裁掉（5px 时上边仍差 1px） */
  padding: 6px;
  overflow-x: auto;
  scrollbar-width: none;
}

.scene-dots::-webkit-scrollbar {
  display: none;
}

.sd {
  position: relative;
  flex-shrink: 0;
  width: 34px;
  height: 34px;
  border-radius: 8px;
  border: 1px solid var(--border-light);
  background: var(--bg-secondary, #f4f5f7);
  color: var(--text-tertiary);
  font-size: 13px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  cursor: pointer;
  transition: all 0.15s;
}

/* 节号圆点保持紧凑，点击区外扩到 44px（审计 F12） */
.sd::after {
  /* 节号视觉 34px，命中区补到 44×44（审计 F12）；相邻节点间距 6px，刚好不打架 */
  content: '';
  position: absolute;
  left: 50%;
  top: 50%;
  width: var(--touch-target);
  height: var(--touch-target);
  transform: translate(-50%, -50%);
}

.sd.st-learning {
  background: color-mix(in srgb, var(--color-warning) 16%, var(--bg-primary));
  border-color: color-mix(in srgb, var(--color-warning) 34%, transparent);
  color: var(--color-warning);
}

.sd.st-mastered {
  background: color-mix(in srgb, var(--color-success) 16%, var(--bg-primary));
  border-color: color-mix(in srgb, var(--color-success) 34%, transparent);
  color: var(--color-success);
}

.sd.current {
  background: var(--board-c);
  border-color: var(--board-c);
  color: #fff;
  transform: translateY(-2px);
  box-shadow: 0 4px 10px -4px color-mix(in srgb, var(--board-c) 90%, transparent);
}

.sd:not(.current):active {
  transform: scale(0.92);
}

.status-pill {
  position: relative;
  z-index: 1;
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

.status-pill.st-count {
  background: color-mix(in srgb, var(--board-c, var(--color-primary)) 12%, var(--bg-primary));
  border: 1px solid color-mix(in srgb, var(--board-c, var(--color-primary)) 26%, transparent);
  color: var(--board-c, var(--color-primary));
}

/* ================= 详情：板块目录页 ================= */
.cat-cards {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.area-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 4px 2px 0;
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
}

/* 目录标题带板块色小标，与封面同一主题色贯通 */
.area-title::before {
  content: '';
  width: 4px;
  height: 15px;
  border-radius: 2px;
  background: var(--board-c, var(--color-primary));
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
  border-color: var(--board-c, var(--color-primary));
  transform: translateY(-1px);
}

.cat-card-no {
  font-size: 17px;
  font-weight: 800;
  font-style: italic;
  color: color-mix(in srgb, var(--board-c, var(--color-primary)) 45%, transparent);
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

/* ================= 详情：场景讲解（版式在共用 SectionReader） ================= */
.sections-area {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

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

@media (max-width: 768px) {
  .scene-detail::before { left: 0; right: 0; }
}

@media (max-width: 420px) {
  .detail-footer { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .foot-challenge { grid-column: 1 / -1; grid-row: 1; width: 100%; min-width: 0; white-space: normal; height: auto; padding: 10px; }
  .hero-text { min-width: 0; }
  .detail-title { overflow-wrap: anywhere; }
  .foot-name {
    font-size: 12px;
  }

  .detail-title {
    font-size: 20px;
  }
}
</style>
