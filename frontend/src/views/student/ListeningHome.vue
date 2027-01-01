<template>
  <div class="listening-home" v-loading="loading">
    <LearnHubHeader title="听力练习" description="听录音选答案，练语音辨析与听力理解">
      <template #icon>
        <el-icon><Headset /></el-icon>
      </template>
    </LearnHubHeader>

    <!-- 历史概览 -->
    <div v-if="history.length" class="stats-bar">
      <div class="stat-item">
        <span class="stat-num">{{ history.length }}</span>
        <span class="stat-label">练习次数</span>
      </div>
      <div class="stat-item">
        <span class="stat-num accuracy">{{ avgAccuracy }}%</span>
        <span class="stat-label">平均正确率</span>
      </div>
      <div class="stat-item">
        <span class="stat-num">{{ totalQuestions }}</span>
        <span class="stat-label">累计答题</span>
      </div>
    </div>

    <div class="config-card">
      <!-- 折叠态：一键开练（用上次记住的设置） -->
      <div v-if="!expanded" class="collapsed">
        <div class="summary">
          <span class="sum-item">🎯 {{ directionLabel }}</span>
          <span class="dot">·</span>
          <span class="sum-item">📶 {{ levelLabel }}</span>
          <span class="dot">·</span>
          <span class="sum-item">📏 {{ prefs.count }} 组</span>
        </div>
        <button class="start-btn" :disabled="starting" @click="startPractice">
          {{ starting ? '组卷中...' : '▶ 开始练习' }}
        </button>
        <button class="link-btn" @click="expanded = true">修改设置</button>
        <p class="remember-tip">已记住上次设置，直接开始即可</p>
      </div>

      <!-- 展开态：3 个单选维度 -->
      <div v-else class="expanded">
        <div class="section">
          <h3 class="section-title">练什么方向</h3>
          <div class="chips">
            <button
              v-for="d in DIRECTIONS"
              :key="d.key"
              class="chip"
              :class="{ active: prefs.direction === d.key, disabled: d.key !== 'mix' && skillCount(d.key) === 0 }"
              :disabled="d.key !== 'mix' && skillCount(d.key) === 0"
              @click="setDirection(d.key)"
            >{{ d.label }}</button>
          </div>
          <p class="section-tip">{{ directionDesc }}</p>
        </div>

        <div class="section">
          <h3 class="section-title">难度</h3>
          <div class="chips">
            <button
              class="chip"
              :class="{ active: prefs.level === null }"
              @click="setLevel(null)"
            >全部</button>
            <button
              v-for="lv in tree.levels"
              :key="lv.level"
              class="chip"
              :class="{ active: prefs.level === lv.level, disabled: lv.available_count === 0 }"
              :disabled="lv.available_count === 0"
              @click="setLevel(lv.level)"
            >{{ shortLevelName(lv.name) }}（{{ lv.available_count }}）</button>
          </div>
        </div>

        <div class="section">
          <h3 class="section-title">练习量</h3>
          <div class="chips">
            <button
              v-for="c in COUNTS"
              :key="c.value"
              class="chip"
              :class="{ active: prefs.count === c.value }"
              @click="setCount(c.value)"
            >{{ c.label }}</button>
          </div>
        </div>

        <div class="expanded-foot">
          <button class="start-btn" :disabled="starting" @click="startPractice">
            {{ starting ? '组卷中...' : '▶ 开始练习' }}
          </button>
          <span v-if="justSaved" class="saved-tag">已记住 ✓</span>
          <button v-if="configured" class="link-btn" @click="expanded = false">收起</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Headset } from '@element-plus/icons-vue'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'
import {
  getListeningTree,
  getListeningHistory,
  createListeningSession,
  type ListeningTree,
  type ListeningHistoryItem,
} from '@/api/listening'

const STORE_KEY = 'listening-prefs-v1'

// 「方向」把原 题型+能力 两张多选卡压成一个单选；mix=综合（不带知识点过滤）
const DIRECTIONS = [
  { key: 'mix', code: null as string | null, label: '综合', desc: '不挑方向，混合练习各类听力题' },
  { key: 'phonetics', code: 'LST-SK-phonetics', label: '辨音', desc: '听录音辨单词，重点区分相近发音' },
  { key: 'detail', code: 'LST-SK-detail', label: '句子理解', desc: '听懂句子/对话里的具体信息' },
  { key: 'response', code: 'LST-SK-response', label: '情景应答', desc: '听问句，选出恰当的应答' },
]
const COUNTS = [
  { value: 2, label: '轻松 · 2 组' },
  { value: 4, label: '标准 · 4 组' },
  { value: 6, label: '丰富 · 6 组' },
]

interface Prefs {
  direction: string   // DIRECTIONS.key
  level: number | null
  count: number
}
const DEFAULT_PREFS: Prefs = { direction: 'mix', level: null, count: 4 }

const router = useRouter()
const loading = ref(true)
const starting = ref(false)
const expanded = ref(false)
const configured = ref(false)   // 是否已首次配置过（决定是否默认折叠）
const justSaved = ref(false)
const tree = ref<ListeningTree>({ types: [], skills: [], levels: [] })
const history = ref<ListeningHistoryItem[]>([])
const prefs = reactive<Prefs>({ ...DEFAULT_PREFS })

const directionMeta = computed(() => DIRECTIONS.find((d) => d.key === prefs.direction) || DIRECTIONS[0])
const directionLabel = computed(() => directionMeta.value.label)
const directionDesc = computed(() => directionMeta.value.desc)
const levelLabel = computed(() =>
  prefs.level === null ? '全部难度' : shortLevelName(tree.value.levels.find((l) => l.level === prefs.level)?.name || ''),
)

function shortLevelName(name: string) {
  return (name || '').split('（')[0].trim()
}
function skillCount(code: string | null) {
  if (!code) return 999
  return tree.value.skills.find((s) => s.code === code)?.available_count ?? 0
}

function setDirection(key: string) { prefs.direction = key }
function setLevel(lv: number | null) { prefs.level = lv }
function setCount(n: number) { prefs.count = n }

function readStore(): Prefs | null {
  try {
    const raw = localStorage.getItem(STORE_KEY)
    if (!raw) return null
    const p = JSON.parse(raw)
    return {
      direction: DIRECTIONS.some((d) => d.key === p.direction) ? p.direction : 'mix',
      level: [1, 2, 3].includes(p.level) ? p.level : null,
      count: COUNTS.some((c) => c.value === p.count) ? p.count : 4,
    }
  } catch {
    return null
  }
}
function saveStore() {
  localStorage.setItem(STORE_KEY, JSON.stringify({ direction: prefs.direction, level: prefs.level, count: prefs.count }))
  configured.value = true
  justSaved.value = true
  setTimeout(() => (justSaved.value = false), 1500)
}

// 任一设置变更即自动记住
watch(prefs, () => { if (configured.value) saveStore() }, { deep: true })

const avgAccuracy = computed(() => {
  if (!history.value.length) return 0
  const sum = history.value.reduce((s, h) => s + (h.accuracy || 0), 0)
  return Math.round(sum / history.value.length)
})
const totalQuestions = computed(() => history.value.reduce((s, h) => s + (h.total_count || 0), 0))

async function startPractice() {
  starting.value = true
  try {
    const meta = directionMeta.value
    const kpIds = meta.code ? [tree.value.skills.find((s) => s.code === meta.code)?.id].filter(Boolean) as string[] : []
    const result = await createListeningSession(kpIds, prefs.count, prefs.level)
    saveStore()
    router.push({ path: '/student/english/listening/practice', query: { sessionId: result.session_id } })
  } catch (err) {
    console.error('创建听力会话失败:', err)
  } finally {
    starting.value = false
  }
}

onMounted(async () => {
  loading.value = true
  try {
    const [t, h] = await Promise.all([
      getListeningTree(),
      getListeningHistory().catch(() => ({ sessions: [] })),
    ])
    tree.value = t
    history.value = h.sessions || []
  } catch (err) {
    console.error('加载听力数据失败:', err)
  }
  const saved = readStore()
  if (saved) {
    Object.assign(prefs, saved)
    configured.value = true
    expanded.value = false        // 老用户：默认折叠，一键开练
  } else {
    expanded.value = true         // 首次：自动展开让用户选一次
  }
  loading.value = false
})
</script>

<style scoped>
.listening-home {
  max-width: 680px;
  margin: 0 auto;
  padding: 4px 0 24px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.stats-bar {
  display: flex;
  gap: 12px;
  padding: 14px 16px;
  border-radius: var(--radius-xl);
  background: var(--bg-primary);
  box-shadow: var(--shadow-sm);
}
.stat-item { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 4px; }
.stat-num { font-size: 22px; font-weight: 700; color: var(--color-primary); }
.stat-num.accuracy { color: var(--color-success); }
.stat-label { font-size: 12px; color: var(--text-tertiary); }

.config-card {
  padding: 18px 16px;
  border-radius: var(--radius-xl);
  background: var(--bg-primary);
  box-shadow: var(--shadow-sm);
}

/* 折叠态 */
.collapsed { display: flex; flex-direction: column; align-items: center; gap: 14px; }
.summary { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; justify-content: center; }
.sum-item { font-size: 15px; font-weight: 600; color: var(--text-primary); }
.dot { color: var(--text-tertiary); }

/* 展开态 */
.expanded { display: flex; flex-direction: column; gap: 18px; }
.section { display: flex; flex-direction: column; gap: 10px; }
.section-title { font-size: 15px; font-weight: 600; color: var(--text-primary); margin: 0; padding-left: 2px; }
.section-tip { font-size: 12px; color: var(--text-tertiary); margin: 0; padding-left: 2px; }
.chips { display: flex; gap: 8px; flex-wrap: wrap; }
.chip {
  min-height: var(--touch-target);
  padding: 0 18px; border-radius: var(--radius-full); border: 1.5px solid var(--border-light);
  background: var(--bg-primary); font-size: 14px; font-weight: 500; color: var(--text-secondary);
  cursor: pointer; transition: all 0.2s;
}
.chip.active { border-color: var(--color-primary); background: var(--color-primary); color: #fff; }
.chip.disabled { opacity: 0.45; cursor: not-allowed; }
.expanded-foot { display: flex; align-items: center; gap: 12px; }
.saved-tag { font-size: 13px; font-weight: 600; color: var(--color-success); }

/* 通用按钮 */
.start-btn {
  flex: 1; min-width: 200px; padding: 14px 32px; border-radius: var(--radius-full); border: none;
  background: linear-gradient(135deg, var(--color-primary), var(--color-accent)); color: #fff;
  font-size: 16px; font-weight: 600; cursor: pointer;
}
.collapsed .start-btn { width: 100%; max-width: 320px; }
.start-btn:disabled { opacity: 0.55; cursor: not-allowed; }
.link-btn {
  background: none; border: none; color: var(--color-primary); font-size: 13px; cursor: pointer; padding: 4px 8px;
}
.remember-tip { font-size: 12px; color: var(--text-tertiary); margin: 0; }
</style>
