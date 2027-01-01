<template>
  <div class="note-list-page">
    <!-- ============ 移动端：仿系统笔记（问候条 + 日期分组 + 底部悬浮工具条） ============ -->
    <div v-if="isMobile" class="m-notes">
      <div class="m-greet">
        {{ greeting }}<span v-if="greetingMoon" class="m-moon">🌙</span>，已记录
        <b>{{ total }}</b> 条笔记～
      </div>

      <div class="m-search">
        <el-icon class="m-search-icon"><Search /></el-icon>
        <input
          v-model="keyword"
          class="m-search-input"
          type="text"
          placeholder="搜索标题或内容"
          @keyup.enter="reload"
        />
        <button v-if="keyword" class="m-search-clear" aria-label="清空搜索" @click="keyword = ''">
          <el-icon><CircleClose /></el-icon>
        </button>
      </div>

      <div v-if="trashMode" class="m-trash-bar">
        <span>回收站中的笔记可恢复或彻底删除</span>
        <button class="m-link" @click="exitTrash">返回笔记</button>
      </div>

      <div v-loading="loading" class="m-body">
        <div v-if="!loading && items.length === 0" class="m-empty">
          <el-icon class="m-empty-icon"><Document /></el-icon>
          <p class="m-empty-text">{{ trashMode ? '回收站是空的' : '还没有笔记' }}</p>
          <p v-if="!trashMode" class="m-empty-hint">点下方 ＋ 记一条</p>
        </div>

        <section v-for="group in groups" :key="group.label" class="m-group">
          <h3 class="m-group-title">{{ group.label }}</h3>
          <article
            v-for="note in group.items"
            :key="note.id"
            class="m-card"
            :class="{ pinned: note.pinned }"
            @click="openNote(note)"
          >
            <div class="m-card-main">
              <div class="m-card-title">
                <el-icon v-if="note.pinned" class="m-pin-flag"><Top /></el-icon>
                {{ note.title || '无标题' }}
              </div>
              <div class="m-card-sub">
                <span class="m-card-time">{{ formatMobileTime(note.updated_at) }}</span>
                <span class="m-card-preview">{{ previewOf(note) }}</span>
              </div>
            </div>
            <div class="m-card-side" @click.stop>
              <template v-if="trashMode">
                <button class="m-icon-btn" aria-label="恢复" @click="onRestore(note)">
                  <el-icon><RefreshLeft /></el-icon>
                </button>
                <button class="m-icon-btn danger" aria-label="彻底删除" @click="onPermanentDelete(note)">
                  <el-icon><Delete /></el-icon>
                </button>
              </template>
              <template v-else>
                <button
                  class="m-icon-btn"
                  :class="{ on: note.pinned }"
                  :aria-label="note.pinned ? '取消置顶' : '置顶'"
                  @click="togglePin(note)"
                >
                  <el-icon><Top /></el-icon>
                </button>
                <button class="m-icon-btn" aria-label="删除" @click="onSoftDelete(note)">
                  <el-icon><Delete /></el-icon>
                </button>
              </template>
            </div>
          </article>
        </section>

        <!-- 触底自动续拉；拉不动时还有「加载更多」兜底 -->
        <div ref="sentinelRef" class="m-sentinel" />
        <div v-if="hasMore && !loading" class="m-more">
          <button class="m-link" @click="loadMore">加载更多</button>
        </div>
      </div>

      <div class="m-dock">
        <div class="m-dock-pill">
          <button
            class="m-dock-btn"
            :class="{ active: trashMode }"
            aria-label="回收站"
            @click="toggleTrash"
          >
            <el-icon><FolderDelete /></el-icon>
          </button>
          <button class="m-dock-add" aria-label="新建笔记" @click="handleCreate">
            <el-icon><Plus /></el-icon>
          </button>
          <button class="m-dock-btn" aria-label="语音速记" @click="handleVoiceCreate">
            <el-icon><Microphone /></el-icon>
          </button>
        </div>
      </div>
    </div>

    <!-- ============ 桌面端：保留原有网格布局 ============ -->
    <template v-else>
      <PageHeader title="记事本" description="随手记录，自动保存">
        <template #actions>
          <el-button v-if="!trashMode" type="primary" :icon="Plus" @click="handleCreate">新建笔记</el-button>
          <el-button v-else :icon="Back" @click="exitTrash">返回笔记</el-button>
        </template>
      </PageHeader>

      <!-- 工具栏 -->
      <div class="toolbar">
        <el-input
          v-model="keyword"
          placeholder="搜索标题或内容"
          clearable
          :prefix-icon="Search"
          style="max-width: 320px"
          @keyup.enter="reload"
          @clear="reload"
        />
        <el-select v-if="!trashMode" v-model="sort" style="width: 150px" @change="reload">
          <el-option label="最近更新" value="updated_at" />
          <el-option label="最近创建" value="created_at" />
          <el-option label="标题" value="title" />
        </el-select>
        <div class="spacer" />
        <el-button v-if="!trashMode" text :icon="Delete" @click="enterTrash">回收站</el-button>
      </div>

      <el-alert
        v-if="trashMode"
        type="info"
        :closable="false"
        show-icon
        title="回收站中的笔记可恢复或彻底删除"
        style="margin-bottom: 12px"
      />

      <!-- 列表 -->
      <div v-loading="loading" class="notes-wrap">
        <el-empty v-if="!loading && items.length === 0" :description="trashMode ? '回收站是空的' : '还没有笔记，点击右上角新建'" />
        <div v-else class="notes-grid">
          <el-card
            v-for="note in items"
            :key="note.id"
            class="note-card"
            shadow="hover"
            @click="openNote(note)"
          >
            <div class="note-title">{{ note.title || '无标题' }}</div>
            <div class="note-summary">{{ note.summary || '（暂无内容）' }}</div>
            <div class="note-meta">
              <span>{{ note.word_count }} 字</span>
              <span v-if="note.attachment_count" class="dot">·</span>
              <span v-if="note.attachment_count">{{ note.attachment_count }} 附件</span>
              <span class="flex-spacer" />
              <span>{{ formatTime(note.updated_at) }}</span>
            </div>
            <div class="note-actions" @click.stop>
              <template v-if="trashMode">
                <el-button size="small" type="primary" text :icon="RefreshLeft" @click="onRestore(note)">恢复</el-button>
                <el-button size="small" type="danger" text :icon="Delete" @click="onPermanentDelete(note)">彻底删除</el-button>
              </template>
              <template v-else>
                <el-button size="small" type="danger" text :icon="Delete" @click="onSoftDelete(note)">删除</el-button>
              </template>
            </div>
          </el-card>
        </div>
      </div>

      <el-pagination
        v-if="total > pageSize"
        class="pager"
        layout="prev, pager, next"
        :total="total"
        :page-size="pageSize"
        :current-page="page"
        @current-change="onPageChange"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Plus, Search, Delete, Back, RefreshLeft, Document, FolderDelete, Microphone, CircleClose, Top,
} from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import { useDevice } from '@/composables/useDevice'
import {
  listNotes, listTrash, createNote, deleteNote, restoreNote, patchNoteMeta,
  type NoteListItem,
} from '@/api/note'

const router = useRouter()
const { isMobile } = useDevice()

const items = ref<NoteListItem[]>([])
const loading = ref(false)
const keyword = ref('')
const sort = ref<'updated_at' | 'created_at' | 'title'>('updated_at')
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)
const trashMode = ref(false)

/** 移动端一次拉更多，配合触底续拉，减少分组被分页切断的概率 */
const MOBILE_PAGE_SIZE = 50
const sentinelRef = ref<HTMLElement | null>(null)
let observer: IntersectionObserver | null = null

const hasMore = computed(() => items.value.length < total.value)

// ─── 时间 ───

/** 后端存的是 naive UTC，补 Z 后按本地时区解析 */
function parseTime(iso: string): Date | null {
  if (!iso) return null
  const d = new Date(iso.endsWith('Z') ? iso : iso + 'Z')
  return isNaN(d.getTime()) ? null : d
}

function startOfDay(t: number): number {
  const d = new Date(t)
  d.setHours(0, 0, 0, 0)
  return d.getTime()
}

function formatTime(iso: string): string {
  const d = parseTime(iso)
  if (!d) return iso || ''
  const diff = Date.now() - d.getTime()
  if (diff < 60_000) return '刚刚'
  if (diff < 3600_000) return `${Math.floor(diff / 60_000)} 分钟前`
  if (diff < 86400_000) return `${Math.floor(diff / 3600_000)} 小时前`
  if (diff < 7 * 86400_000) return `${Math.floor(diff / 86400_000)} 天前`
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

const MONTH_CN = ['一月', '二月', '三月', '四月', '五月', '六月', '七月', '八月', '九月', '十月', '十一月', '十二月']

/** 卡片上的时间：近处用相对时间，远处退到「9月15日 / 2025年9月15日」 */
function formatMobileTime(iso: string): string {
  const d = parseTime(iso)
  if (!d) return ''
  const diff = Date.now() - d.getTime()
  if (diff < 60_000) return '刚刚'
  if (diff < 3600_000) return `${Math.floor(diff / 60_000)} 分钟前`
  if (diff < 86400_000) return `${Math.floor(diff / 3600_000)} 小时前`
  const dayDiff = Math.round((startOfDay(Date.now()) - startOfDay(d.getTime())) / 86400_000)
  const hm = `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
  if (dayDiff === 1) return `昨天 ${hm}`
  if (d.getFullYear() === new Date().getFullYear()) return `${d.getMonth() + 1}月${d.getDate()}日`
  return `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日`
}

/** 分组标题：今天 / 昨天 / 最近 7 天 / 九月 / 2025年九月（超过一周就按月归拢，跟参考图一致） */
function groupLabelOf(iso: string): string {
  const d = parseTime(iso)
  if (!d) return '更早'
  const dayDiff = Math.round((startOfDay(Date.now()) - startOfDay(d.getTime())) / 86400_000)
  if (dayDiff <= 0) return '今天'
  if (dayDiff === 1) return '昨天'
  if (dayDiff < 7) return '最近 7 天'
  return d.getFullYear() === new Date().getFullYear()
    ? MONTH_CN[d.getMonth()]
    : `${d.getFullYear()}年${MONTH_CN[d.getMonth()]}`
}

const groups = computed(() => {
  const list = items.value
  const result: { label: string; items: NoteListItem[] }[] = []
  // 置顶区（仅非回收站）：置顶笔记抽出来单独成组，排在最前
  if (!trashMode.value) {
    const pinned = list.filter((n) => n.pinned)
    if (pinned.length) result.push({ label: '置顶', items: pinned })
  }
  const map = new Map<string, NoteListItem[]>()
  for (const note of list) {
    if (!trashMode.value && note.pinned) continue
    const label = groupLabelOf(note.updated_at)
    const bucket = map.get(label)
    if (bucket) bucket.push(note)
    else map.set(label, [note])
  }
  for (const [label, bucket] of map) result.push({ label, items: bucket })
  return result
})

/** 摘要：正文首行折叠成一行，空内容给占位文案 */
function previewOf(note: NoteListItem): string {
  const text = (note.summary || '').replace(/\s+/g, ' ').trim()
  return text || '无附加文本'
}

const nowStamp = ref(Date.now())
const greeting = computed(() => {
  const h = new Date(nowStamp.value).getHours()
  if (h < 5) return '夜深了'
  if (h < 11) return '早上好'
  if (h < 13) return '中午好'
  if (h < 18) return '下午好'
  return '晚上好'
})
const greetingMoon = computed(() => {
  const h = new Date(nowStamp.value).getHours()
  return h >= 18 || h < 6
})

// ─── 数据加载 ───

async function load(append = false) {
  loading.value = true
  try {
    const size = isMobile.value ? MOBILE_PAGE_SIZE : pageSize.value
    const params = { keyword: keyword.value || undefined, page: page.value, page_size: size }
    const res = trashMode.value
      ? await listTrash(params)
      : await listNotes({ ...params, sort: sort.value })
    items.value = append ? items.value.concat(res.items) : res.items
    total.value = res.total
  } catch (e) {
    // 错误提示由全局拦截器处理
  } finally {
    loading.value = false
  }
}

function reload() {
  page.value = 1
  load()
}

/** 移动端边打边搜（防抖），桌面端保持回车/清空触发 */
let searchTimer: ReturnType<typeof setTimeout> | null = null
watch(keyword, () => {
  if (!isMobile.value) return
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    searchTimer = null
    reload()
  }, 320)
})

async function loadMore() {
  if (loading.value || !hasMore.value) return
  page.value += 1
  await load(true)
}

function onPageChange(p: number) {
  page.value = p
  load()
}

/** 移动端删/恢复后就地摘除，避免整表重拉把已加载的分组清空 */
function dropLocal(note: NoteListItem) {
  items.value = items.value.filter((i) => i.id !== note.id)
  if (total.value > 0) total.value -= 1
}

async function afterMutate(note: NoteListItem) {
  if (isMobile.value) dropLocal(note)
  else await load()
}

// ─── 操作 ───

/** 新建：进编辑页后自动聚焦并选中默认标题，直接打字就能覆盖 */
async function handleCreate() {
  try {
    const note = await createNote({ title: '无标题', content_html: '', content_text: '' })
    router.push(`/notes/${note.id}?focus=1`)
  } catch (e) {
    /* handled */
  }
}

/** 语音速记：先建笔记，进编辑页后高亮语音按钮提示从哪儿开口 */
async function handleVoiceCreate() {
  try {
    const note = await createNote({ title: '无标题', content_html: '', content_text: '' })
    router.push(`/notes/${note.id}?voice=1`)
  } catch (e) {
    /* handled */
  }
}

function openNote(note: NoteListItem) {
  if (trashMode.value) return
  router.push(`/notes/${note.id}`)
}

/** 置顶/取消置顶：轻量接口不碰正文，就地翻转标志位，分组会自动重排 */
async function togglePin(note: NoteListItem) {
  try {
    const res = await patchNoteMeta(note.id, { pinned: !note.pinned })
    note.pinned = res.pinned
    ElMessage.success(res.pinned ? '已置顶' : '已取消置顶')
  } catch (e) {
    /* 错误由全局拦截器提示 */
  }
}

async function onSoftDelete(note: NoteListItem) {
  try {
    await ElMessageBox.confirm(`将「${note.title || '无标题'}」移入回收站？`, '删除', {
      type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消',
    })
  } catch { return }
  await deleteNote(note.id, false)
  ElMessage.success('已移入回收站')
  afterMutate(note)
}

async function onPermanentDelete(note: NoteListItem) {
  try {
    await ElMessageBox.confirm(`彻底删除「${note.title || '无标题'}」？此操作不可恢复。`, '彻底删除', {
      type: 'error', confirmButtonText: '彻底删除', cancelButtonText: '取消',
    })
  } catch { return }
  await deleteNote(note.id, true)
  ElMessage.success('已彻底删除')
  afterMutate(note)
}

async function onRestore(note: NoteListItem) {
  await restoreNote(note.id)
  ElMessage.success('已恢复')
  afterMutate(note)
}

function enterTrash() {
  trashMode.value = true
  reload()
}

function exitTrash() {
  trashMode.value = false
  reload()
}

function toggleTrash() {
  if (trashMode.value) exitTrash()
  else enterTrash()
}

// ─── 触底续拉 ───

async function setupObserver() {
  await nextTick()
  if (!isMobile.value || typeof IntersectionObserver === 'undefined') return
  observer?.disconnect()
  const el = sentinelRef.value
  if (!el) return
  observer = new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting)) void loadMore()
  }, { rootMargin: '120px' })
  observer.observe(el)
}

onMounted(() => {
  load()
  setupObserver()
})

onBeforeUnmount(() => {
  observer?.disconnect()
  observer = null
  if (searchTimer) clearTimeout(searchTimer)
})
</script>

<style scoped>
/* ============ 移动端 ============ */
.m-notes {
  display: flex;
  flex-direction: column;
  /* 顶栏 52px 之外铺满，再多吃掉 .mobile-main 的 12px 下内边距，保证工具条贴住屏幕底边 */
  min-height: calc(100dvh - 52px - env(safe-area-inset-top) + 12px);
  margin: -12px;
  padding: 0 12px;
}

.m-greet {
  padding: 6px 2px 14px;
  font-size: 15px;
  color: var(--text-secondary);
}
.m-greet b {
  color: var(--color-accent);
  font-size: 17px;
  font-weight: 700;
  margin: 0 2px;
}
.m-moon { margin: 0 2px; }

.m-search {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 40px;
  padding: 0 12px;
  margin-bottom: 14px;
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-full);
  box-shadow: var(--shadow-sm);
}
.m-search-icon { color: var(--text-tertiary); font-size: 16px; flex-shrink: 0; }
.m-search-input {
  flex: 1;
  min-width: 0;
  border: none;
  outline: none;
  background: transparent;
  font-family: inherit;
  font-size: 15px;
  color: var(--text-primary);
}
.m-search-input::placeholder { color: var(--text-tertiary); }
.m-search-clear {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  margin: -12px -12px -12px 0;
  border: none;
  background: transparent;
  color: var(--text-tertiary);
  font-size: 16px;
  cursor: pointer;
  flex-shrink: 0;
}

.m-trash-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 12px;
  margin-bottom: 10px;
  font-size: 13px;
  color: var(--text-secondary);
  background: var(--bg-tertiary);
  border-radius: var(--radius-md);
}

.m-body { flex: 1; padding-bottom: 8px; }

.m-group { margin-bottom: 18px; }
.m-group-title {
  margin: 0 0 8px 2px;
  font-family: var(--font-family-sans);
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
}

.m-card {
  position: relative;
  display: flex;
  align-items: flex-start;
  gap: 6px;
  padding: 13px 10px 13px 14px;
  margin-bottom: 10px;
  background: var(--bg-primary);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}
.m-card:active { transform: scale(0.99); opacity: 0.9; }
/* 参考图的橙色左条 */
.m-card::before {
  content: '';
  flex-shrink: 0;
  width: 3px;
  align-self: stretch;
  margin-right: 10px;
  margin-left: -4px;
  border-radius: 2px;
  background: var(--color-accent);
}
.m-card-main { flex: 1; min-width: 0; }
.m-card-title {
  font-size: 17px;
  font-weight: 700;
  line-height: 1.4;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.m-card-sub {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-top: 5px;
  font-size: 13px;
  color: var(--text-tertiary);
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.m-card-time { flex-shrink: 0; }
.m-card-preview { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.m-card-side {
  display: flex;
  align-items: center;
  flex-shrink: 0;
  gap: 2px;
  margin: -6px -4px -6px 0;
}
.m-icon-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  border: none;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--text-tertiary);
  font-size: 17px;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}
.m-icon-btn:active { background: var(--bg-tertiary); }
.m-icon-btn.danger { color: var(--color-danger); }
.m-icon-btn.on { color: var(--color-accent); }

/* 置顶卡：阴影强调 + 标题前的置顶小标 */
.m-card.pinned { box-shadow: var(--shadow-md); }
.m-pin-flag {
  vertical-align: -2px;
  margin-right: 3px;
  color: var(--color-accent);
  font-size: 15px;
}

.m-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 64px 20px;
  color: var(--text-tertiary);
}
.m-empty-icon { font-size: 44px; opacity: 0.35; }
.m-empty-text { margin: 0; font-size: 15px; }
.m-empty-hint { margin: 0; font-size: 13px; opacity: 0.8; }

.m-sentinel { height: 1px; }
.m-more { text-align: center; padding: 4px 0 8px; }

.m-link {
  border: none;
  background: transparent;
  color: var(--color-primary);
  font-family: inherit;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  padding: 6px 8px;
}

/* 底部悬浮工具条：sticky 而非 fixed，键盘弹起时不会被顶出屏幕 */
.m-dock {
  position: sticky;
  /* 抵消 .mobile-main 的 12px 下内边距，否则工具条与屏幕底边会留一条缝 */
  bottom: -12px;
  z-index: 20;
  display: flex;
  justify-content: center;
  padding: 10px 0 calc(22px + env(safe-area-inset-bottom));
  margin: 12px -12px 0;
}
/* 参考图里的白色胶囊背板，避免正文从按钮之间穿过去 */
.m-dock-pill {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 5px 8px;
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-full);
  box-shadow: var(--shadow-md);
}
.m-dock-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 46px;
  height: 46px;
  border: none;
  border-radius: var(--radius-full);
  background: transparent;
  color: var(--color-accent);
  font-size: 20px;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  transition: transform var(--transition-fast), background var(--transition-fast);
}
.m-dock-btn:active { transform: scale(0.94); }
.m-dock-btn.active {
  background: color-mix(in srgb, var(--color-accent) 14%, transparent);
}
.m-dock-add {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 56px;
  height: 56px;
  border: none;
  border-radius: var(--radius-full);
  background: var(--color-accent);
  color: var(--text-inverse);
  font-size: 26px;
  cursor: pointer;
  box-shadow: 0 4px 12px -2px rgba(196, 92, 38, 0.5);
  -webkit-tap-highlight-color: transparent;
  transition: transform var(--transition-fast);
}
.m-dock-add:active { transform: scale(0.94); }

/* ============ 桌面端（原有样式） ============ */
.toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
  flex-wrap: wrap;
}
.spacer { flex: 1; }

.notes-wrap { min-height: 200px; }

.notes-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 16px;
}

.note-card {
  cursor: pointer;
  transition: transform 0.12s ease;
}
.note-card:hover { transform: translateY(-2px); }

.note-title {
  font-size: 16px;
  font-weight: 600;
  color: var(--el-text-color-primary);
  margin-bottom: 8px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.note-summary {
  font-size: 13px;
  color: var(--el-text-color-regular);
  line-height: 1.6;
  min-height: 42px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.note-meta {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-top: 10px;
}
.flex-spacer { flex: 1; }
.dot { opacity: 0.5; }

.note-actions {
  display: flex;
  justify-content: flex-end;
  gap: 4px;
  margin-top: 6px;
}

.pager {
  margin-top: 20px;
  justify-content: center;
}
</style>
