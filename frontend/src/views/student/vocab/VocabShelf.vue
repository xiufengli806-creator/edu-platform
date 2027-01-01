<template>
  <div class="vocab-shelf" v-loading="loading">
    <div class="vs-header">
      <h2 class="vs-title">背单词</h2>
      <p class="vs-sub">选一本词书，每天推进一点</p>
    </div>

    <!-- 书架：有哪些词书由后端目录决定，词书数与册数都不固定 -->
    <div class="shelf">
      <div
        v-for="s in series" :key="s.key"
        class="book" :class="`theme-${s.cover_theme || 'slate'}`"
        @click="openBook(s)"
      >
        <div class="book-cover">
          <div class="book-emoji">{{ s.emoji }}</div>
          <div class="book-name">{{ s.name }}</div>
          <div class="book-meta">{{ s.has_content ? `${s.chapter_count} 册 · ${s.word_count} 个词条` : '内容筹备中' }}</div>
        </div>

        <div class="book-body">
          <p class="book-desc">{{ s.description }}</p>

          <template v-if="s.has_content">
            <div class="prog-row">
              <div class="prog-bar"><div class="prog-fill" :style="{ width: masteredPct(s) + '%' }"></div></div>
              <span class="prog-text">掌握 {{ s.mastered }}/{{ s.word_count }}</span>
            </div>

            <div class="tags">
              <span v-if="s.learning" class="tag learning">学习中 {{ s.learning }}</span>
              <span class="tag new">未学 {{ s.new }}</span>
              <span v-if="s.is_finished" class="tag finished">整本学完</span>
            </div>

            <p v-if="s.has_plan" class="plan-line">
              第 {{ s.current_day }} / {{ s.total_days }} 天 · 每天 {{ s.daily_words }} 个
              <span v-if="s.last_chapter_name" class="plan-chapter">正学到 {{ s.last_chapter_name }}</span>
            </p>
            <p v-else class="plan-line idle">还没定计划，设一个每天推进的量</p>

            <div class="book-actions" @click.stop>
              <el-button v-if="s.has_plan" type="primary" round size="small" @click="startToday(s)">今日任务</el-button>
              <el-button round size="small" @click="openPlan(s)">{{ s.has_plan ? '修改计划' : '设置计划' }}</el-button>
              <el-button text round size="small" @click="openBook(s)">选册浏览</el-button>
            </div>
          </template>
          <p v-else class="coming">这本词书还没有词条，词表确认入库后才能定计划。</p>
        </div>
      </div>
    </div>

    <!-- 音效与特效：使用率不高，默认折叠 -->
    <el-collapse class="vs-sound">
      <el-collapse-item title="🔊 音效与特效设置" name="sound">
        <SoundSettings />
      </el-collapse-item>
    </el-collapse>

    <!-- 每日计划（挂在整本上） -->
    <el-dialog v-model="planVisible" :title="`${planTarget?.name || ''} · 每日计划`" width="90%" style="max-width: 360px">
      <p class="dlg-tip">整本书按册顺序连成一条词序，每天推进 {{ planDaily }} 个词条，学完自动进下一册。</p>
      <div class="daily-opts">
        <button
          v-for="n in (usesKetDailyGroups(planTarget?.key) ? [6] : DAILY_OPTIONS)" :key="n"
          class="daily-opt" :class="{ on: planDaily === n }"
          @click="planDaily = n"
        >{{ n }}</button>
      </div>
      <p class="dlg-est">共 {{ planTarget?.word_count ?? 0 }} 个词条，约 {{ planDays }} 天学完整本</p>
      <template #footer>
        <el-button @click="planVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="savePlan">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { KET_CORE_BOOKS, usesKetDailyGroups, getSeriesList, createSeriesPlan, seriesError, type SeriesCard } from '@/api/vocabSeries'
import SoundSettings from '@/components/SoundSettings.vue'

const DAILY_OPTIONS = [6, 5, 10, 15, 20, 30]

const router = useRouter()
const loading = ref(false)
const series = ref<SeriesCard[]>([])

const planVisible = ref(false)
const planTarget = ref<SeriesCard | null>(null)
const planDaily = ref(10)
const saving = ref(false)

const planDays = computed(() => {
  const total = planTarget.value?.word_count ?? 0
  return total ? Math.ceil(total / planDaily.value) : 0
})

function masteredPct(s: SeriesCard): number {
  return s.word_count ? Math.round((s.mastered / s.word_count) * 100) : 0
}

function openBook(s: SeriesCard) {
  router.push({ path: '/student/english/vocab-book', query: { series: s.key } })
}

async function startToday(s: SeriesCard) {
  router.push({ path: '/student/english/word-study', query: { series: s.key, today: '1' } })
}

function openPlan(s: SeriesCard) {
  planTarget.value = s
  planDaily.value = s.daily_words ?? (usesKetDailyGroups(s.key) ? 6 : 10)
  planVisible.value = true
}

async function savePlan() {
  if (!planTarget.value) return
  saving.value = true
  try {
    await createSeriesPlan(planTarget.value.key, planDaily.value)
    ElMessage.success(`已设置每天 ${planDaily.value} 个词条`)
    planVisible.value = false
    await load()
  } catch (e: any) {
    ElMessage.error(seriesError(e, '设置失败'))
  } finally {
    saving.value = false
  }
}

async function load() {
  loading.value = true
  try {
    const data = await getSeriesList()
    const priority = [...KET_CORE_BOOKS, 'ket-frequency', 'ket']
    const rank = (key: string) => { const i = priority.indexOf(key); return i < 0 ? priority.length : i }
    series.value = [...data.series].sort((a, b) => rank(a.key) - rank(b.key))
  } catch (e: any) {
    console.error('Failed to load vocab series:', e)
    ElMessage.error(seriesError(e, '加载词书失败'))
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.vocab-shelf { max-width: 560px; margin: 0 auto; padding: 12px 16px 40px; min-height: 80vh; }

.vs-header { margin-bottom: 14px; }
.vs-title { margin: 0; font-size: 20px; font-weight: 800; color: var(--text-primary); }
.vs-sub { margin: 4px 0 0; font-size: 13px; color: var(--text-tertiary); }

.shelf { display: grid; grid-template-columns: 1fr; gap: 10px; }

/* 词书卡：左侧封面块 + 右侧信息块（紧凑版） */
.book {
  display: flex; gap: 10px; padding: 10px; min-width: 0;
  background: var(--bg-primary); border-radius: 14px;
  border: 1.5px solid var(--border-light);
  box-shadow: 0 3px 8px rgba(0, 0, 0, 0.05);
  cursor: pointer; transition: all 0.2s;
}
.book:hover { border-color: var(--color-primary); box-shadow: 0 5px 12px rgba(0, 0, 0, 0.08); }

.book-cover {
  width: 64px; flex-shrink: 0; padding: 10px 6px;
  border-radius: 8px; text-align: center; color: white;
  display: flex; flex-direction: column; justify-content: center; gap: 3px;
}
/* 封面主题色按目录的 cover_theme 取，新增词书不必再改样式表 */
.theme-green .book-cover { background: linear-gradient(150deg, #10b981, #059669); }
.theme-blue .book-cover { background: linear-gradient(150deg, #0ea5e9, #6366f1); }
.theme-amber .book-cover { background: linear-gradient(150deg, #f59e0b, #d97706); }
.theme-purple .book-cover { background: linear-gradient(150deg, #a855f7, #7c3aed); }
.theme-pink .book-cover { background: linear-gradient(150deg, #ec4899, #db2777); }
.theme-indigo .book-cover { background: linear-gradient(150deg, #6366f1, #4338ca); }
.theme-teal .book-cover { background: linear-gradient(150deg, #14b8a6, #0f766e); }
.theme-rose .book-cover { background: linear-gradient(150deg, #f43f5e, #e11d48); }
.theme-slate .book-cover { background: linear-gradient(150deg, #64748b, #475569); }
.book-emoji { font-size: 22px; line-height: 1; }
.book-name { font-size: 13px; font-weight: 800; }
.book-meta { font-size: 10px; opacity: 0.85; }

.book-body { flex: 1; min-width: 0; }
.book-desc {
  margin: 0 0 6px; font-size: 12px; color: var(--text-tertiary); line-height: 1.4;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}

.prog-row { display: flex; align-items: center; gap: 8px; }
.prog-bar { flex: 1; height: 6px; background: var(--bg-secondary); border-radius: 3px; overflow: hidden; }
.prog-fill { height: 100%; background: linear-gradient(90deg, #67c23a, #85ce61); border-radius: 3px; transition: width 0.3s; }
.prog-text { font-size: 11px; color: var(--text-tertiary); white-space: nowrap; }

.tags { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
.tag {
  padding: 2px 8px; border-radius: 10px; font-size: 11px;
  background: var(--bg-secondary); color: var(--text-secondary);
}
.tag.learning { background: #fdf6ec; color: #b88230; }
.tag.finished { background: #f0f9eb; color: #529b2e; }

.plan-line { margin: 8px 0 0; font-size: 12px; color: var(--text-secondary); }
.plan-line.idle { color: var(--text-tertiary); }
.plan-chapter { margin-left: 6px; color: var(--color-primary); }

.coming {
  margin: 8px 0 0; padding: 8px 10px; border-radius: 8px;
  background: var(--bg-secondary); color: var(--text-tertiary);
  font-size: 12px; line-height: 1.5;
}

.book-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }

/* 词书变多后：桌面两列，移动端仍是一列 */
@media (min-width: 768px) {
  .vocab-shelf { max-width: 880px; }
  .shelf { grid-template-columns: 1fr 1fr; gap: 12px; }
}

.vs-sound { margin-top: 16px; }

.dlg-tip { margin: 0 0 12px; font-size: 13px; color: var(--text-secondary); line-height: 1.6; }
.daily-opts { display: flex; gap: 8px; justify-content: center; margin-bottom: 10px; }
.daily-opt {
  min-width: 46px; padding: 8px 0; border-radius: 12px;
  border: 1.5px solid var(--border-light); background: white;
  font-size: 15px; font-weight: 700; color: var(--text-secondary); cursor: pointer;
}
.daily-opt.on { border-color: var(--color-primary); background: var(--color-primary); color: white; }
.dlg-est { text-align: center; font-size: 12px; color: var(--text-tertiary); margin: 0; }
</style>
