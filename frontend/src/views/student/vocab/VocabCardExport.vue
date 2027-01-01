<template>
  <el-dialog :model-value="true" :title="preview.length ? '单词卡预览' : '生成单词卡'" width="min(94vw, 820px)" @close="$emit('close')">
    <p class="export-note">当前主题 {{ chapter.name }}</p>
    <p v-if="error" role="alert" class="export-note">{{ error }}</p>
    <template v-if="preview.length">
      <div class="export-tools">
        <el-button @click="preview = []">返回调整</el-button>
        <span class="spacer"></span>
        <el-button :loading="exporting" @click="exportWord">导出 Word</el-button>
        <el-button type="primary" @click="printPdf">导出 PDF</el-button>
      </div>
      <p class="export-note">导出 PDF 时，在打印对话框选择「另存为 PDF」。</p>
      <iframe class="paper-preview" title="单词卡 HTML 预览" :srcdoc="paperHtml([preview[page]], page)" />
      <div class="export-tools pager">
        <el-button :disabled="page === 0" @click="page--">上一张</el-button>
        <span>{{ page + 1 }} / {{ preview.length }}</span>
        <el-button :disabled="page + 1 === preview.length" @click="page++">下一张</el-button>
      </div>
    </template>
    <template v-else>
      <el-radio-group v-model="strategy" class="strategy">
        <el-radio-button label="book">按词书页</el-radio-button>
        <el-radio-button label="mistake">从错词本选词</el-radio-button>
      </el-radio-group>
      <p v-if="loading">正在加载…</p>
      <el-button v-else-if="loadFailed" @click="load">重试</el-button>
      <template v-else-if="strategy === 'book'">
        <p class="export-note">每张包含三个学习日。可选择不连续的页。</p>
        <div class="choice-list">
          <label v-for="item in bookPages" :key="item.number" class="choice">
            <input v-model="selectedPages" type="checkbox" :value="item.number">
            第{{ item.number }}张 · 第{{ item.first }}–{{ item.last }}天
          </label>
        </div>
        <p v-if="!bookPages.length">词书暂无可用词条。</p>
      </template>
      <template v-else>
        <p>当前错词 <strong>{{ pending.length }}</strong> 个 · 每页最多 {{ capacity }} 词</p>
        <div class="export-tools">
          <label>收录日期 <el-select v-model="recentDays" style="width:125px">
            <el-option v-for="n in [0, 1, 3, 7, 14, 30]" :key="n" :value="n" :label="n ? '近' + n + '天' : '全部日期'" />
          </el-select></label>
          <label v-if="eligible.length < capacity"><input v-model="fillHistory" type="checkbox"> 用已掌握的历史错词补齐</label>
        </div>
        <p class="export-note">符合筛选 {{ eligible.length }} 个 · 已选 {{ picked.length }} 个 · 历史补入 {{ supplement.length }} 个</p>
        <p v-if="picked.length > capacity" role="alert">请缩小日期范围或取消勾选，直到一页放得下。</p>
        <details :open="picked.length > capacity || undefined">
          <summary>查看本页词单</summary>
          <div class="choice-list">
            <label v-for="word in eligible" :key="word.id" class="choice">
              <input v-model="excluded" type="checkbox" :value="word.id">
              <span>排除</span><b>{{ word.en }}</b><span>{{ word.prompt }}</span>
            </label>
            <div v-for="word in supplement" :key="word.id" class="choice"><b>{{ word.en }}</b><span>{{ word.prompt }}</span><small>历史</small></div>
          </div>
        </details>
      </template>
      <div class="export-tools footer">
        <strong>{{ strategy === 'book' ? '已选 ' + selectedPages.length + ' 张' : '本页 ' + (picked.length + supplement.length) + ' / ' + capacity + ' 词' }}</strong>
        <el-button type="primary" :disabled="loading || loadFailed || !canPreview" @click="makePreview">生成预览</el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { getSeriesWords, getSeriesMistakes, seriesError, type MistakeState, type SeriesChapter, type SeriesWord } from '@/api/vocabSeries'

const props = defineProps<{ series: string; name: string; chapter: SeriesChapter }>()
defineEmits<{ close: [] }>()
type Sheet = { label: string; groups: string[][] }
const capacity = 36
const sheetName = computed(() => [props.name, props.chapter.name].filter(Boolean).join(' · '))
const words = ref<SeriesWord[]>([])
const mistakes = ref<MistakeState>({})
const loading = ref(false), exporting = ref(false), loadFailed = ref(false), error = ref('')
const strategy = ref<'book' | 'mistake'>('book')
const selectedPages = ref<number[]>([])
const recentDays = ref(0), excluded = ref<string[]>([]), fillHistory = ref(false)
const preview = ref<Sheet[]>([]), page = ref(0)
const totalDays = computed(() => Math.ceil(words.value.length / 6))
const bookPages = computed(() => Array.from({ length: Math.ceil(totalDays.value / 3) }, (_, i) => ({
  number: i + 1, first: i * 3 + 1, last: Math.min(i * 3 + 3, totalDays.value),
})))
const records = computed(() => mistakes.value.mistakes ?? {})
const topicIds = computed(() => new Set(words.value.map(word => word.entry_id)))
const pending = computed(() => Object.values(mistakes.value.pending ?? {}).filter(word => topicIds.value.has(word.id)).sort((a, b) =>
  (records.value[b.id]?.added_on ?? '').localeCompare(records.value[a.id]?.added_on ?? '')))
const dateFormat = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai', dateStyle: 'short' })
const eligible = computed(() => {
  if (!recentDays.value) return pending.value
  const since = dateFormat.format(new Date(Date.now() - (recentDays.value - 1) * 86_400_000))
  return pending.value.filter(word => (records.value[word.id]?.added_on ?? '') >= since)
})
watch(recentDays, () => { excluded.value = [] })
const picked = computed(() => eligible.value.filter(word => !excluded.value.includes(word.id)))
const supplement = computed(() => {
  if (!fillHistory.value || eligible.value.length >= capacity) return []
  const active = new Set(pending.value.map(word => word.id))
  return Object.values(records.value)
    .filter(record => record.mastered_on && topicIds.value.has(record.word.id) && !active.has(record.word.id))
    .sort((a,b) => (b.added_on ?? '').localeCompare(a.added_on ?? ''))
    .slice(0, Math.max(0, capacity - picked.value.length))
    .map(record => record.word)
})
const canPreview = computed(() => strategy.value === 'book' ? selectedPages.value.length > 0 :
  picked.value.length <= capacity && picked.value.length + supplement.value.length > 0)

async function load() {
  loading.value = true
  loadFailed.value = false
  error.value = ''
  try {
    const [batch, state] = await Promise.all([
      getSeriesWords(props.series, props.chapter.id, 'all'),
      getSeriesMistakes(props.series),
    ])
    words.value = batch.words.sort((a,b) => a.global_index - b.global_index)
    mistakes.value = state
    selectedPages.value = bookPages.value.slice(0, 1).map(item => item.number)
  } catch (e) {
    loadFailed.value = true
    error.value = seriesError(e, '单词卡数据加载失败')
  } finally {
    loading.value = false
  }
}
onMounted(load)

function makePreview() {
  if (!canPreview.value) return
  error.value = ''
  page.value = 0
  if (strategy.value === 'book') {
    preview.value = bookPages.value.filter(item => selectedPages.value.includes(item.number)).map(item => ({
      label: `第${item.first}–${item.last}天`,
      groups: Array.from({ length: item.last - item.first + 1 }, (_, index) => {
        const day = item.first + index
        return words.value.slice(Math.max(0, (day - 2) * 6), day * 6)
          .map(word => [word.senses?.[0]?.pos, word.meaning].filter(Boolean).join(' '))
      }),
    }))
  } else {
    const prompts = [...picked.value, ...supplement.value].map(word =>
      [word.senses?.[0]?.pos, word.prompt].filter(Boolean).join(' '))
    preview.value = [{ label: '错词复习', groups: [0, 12, 24].map(start => prompts.slice(start, start + 12)).filter(group => group.length) }]
  }
}

const escape = (value: string) => value.replace(/[&<>"']/g, character =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[character] ?? character)

function fileTitle(sheets: Sheet[]) {
  const labels = sheets.map(sheet => sheet.label)
  const scope = labels.length <= 3 ? labels.join('_') : labels[0] + '等' + labels.length + '张'
  return [sheetName.value, '单词卡', scope].filter(Boolean).join('-').replace(/[\/:*?"<>|]/g, '-')
}

function paperHtml(sheets: Sheet[], offset = 0) {
  return `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>${escape(fileTitle(sheets))}</title>
  <style>
  @page{size:A4 portrait;margin:0}
  *{box-sizing:border-box}body{margin:0;background:#eef1f0;color:#171717;font-family:"Songti SC","SimSun",serif}
  article{position:relative;width:210mm;height:296mm;margin:0 auto;padding:5mm 5mm 6mm;background:#fff;break-after:page}
  article:last-child{break-after:auto}header{height:27mm;display:flex;align-items:center;justify-content:space-between;gap:3mm;padding-top:4mm}
  header b{font-size:22pt;font-weight:750}header span{font-size:12pt;white-space:nowrap}
  .page-number{position:absolute;top:5mm;right:5mm;font-size:10pt}
  section{border-top:.25mm solid #999;padding:4mm 0}
  ol{display:grid;grid-auto-flow:column;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 5mm;margin:0;padding:0;list-style:none}
  li{display:grid;grid-template-columns:7mm minmax(0,1fr) 49mm;gap:1.6mm;align-items:center;font-size:12.5pt}
  .prompt{line-height:1.17;overflow-wrap:anywhere}.grid{height:9.6mm;display:flex;flex-direction:column;justify-content:space-between}
  .grid i{border-top:.29mm solid #222}.grid i:nth-child(2),.grid i:nth-child(3){border-top-style:dashed;border-color:#555}
  @media print{body{background:#fff}article{margin:0}}
  </style><body>${sheets.map((item, index) => {
    const rows = item.groups.reduce((count, group) => count + Math.ceil(group.length / 2), 0)
    const rowHeight = Math.min(15.3, (257 - item.groups.length * 8.25) / rows)
    return `<article>
    <small class="page-number">${offset + index + 1} / ${preview.value.length}</small>
    <header><b>${escape(props.name)}</b><span>姓名 __________　日期 __________</span></header>
    ${item.groups.map(group => `<section><ol style="grid-template-rows:repeat(${Math.ceil(group.length / 2)},${rowHeight}mm)">
      ${group.map((prompt, i) => `<li><strong>${i + 1}.</strong><span class="prompt">${escape(prompt)}</span><span class="grid"><i></i><i></i><i></i><i></i></span></li>`).join('')}
    </ol></section>`).join('')}
  </article>`
  }).join('')}</body></html>`

}

function printPdf() {
  const frame = document.createElement('iframe')
  frame.style.cssText = 'position:fixed;width:1px;height:1px;opacity:0;border:0;pointer-events:none'
  frame.onload = () => {
    const win = frame.contentWindow
    if (!win) { frame.remove(); return }
    const previousTitle = document.title
    const title = fileTitle(preview.value)
    document.title = title
    frame.contentDocument!.title = title
    const cleanup = () => {
      if (document.title === title) document.title = previousTitle
      frame.remove()
    }
    win.addEventListener('afterprint', cleanup, { once: true })
    win.focus()
    try {
      win.print()
    } catch {
      cleanup()
      error.value = '无法打开打印对话框'
    }
  }
  frame.srcdoc = paperHtml(preview.value)
  document.body.appendChild(frame)
}

async function exportWord() {
  exporting.value = true
  error.value = ''
  try {
    const { exportVocabCardDocx } = await import('./vocabCardDocx')
    await exportVocabCardDocx(sheetName.value, preview.value)
  } catch (e) {
    error.value = seriesError(e, 'Word 导出失败，请重试')
  } finally {
    exporting.value = false
  }
}
</script>

<style scoped>
.export-tools { display:flex; align-items:center; flex-wrap:wrap; gap:12px; }
.export-tools label { display:flex; align-items:center; gap:6px; }
.export-note { color:var(--el-text-color-secondary); }
.strategy { margin-bottom:8px; }
.choice-list { max-height:265px; overflow:auto; display:grid; gap:6px; margin:8px 0; }
.choice { display:flex; gap:8px; align-items:center; padding:9px; border:1px solid var(--el-border-color); border-radius:8px; }
.choice small { color:var(--el-color-success); }
.footer { justify-content:space-between; border-top:1px solid var(--el-border-color); padding-top:12px; margin-top:14px; }
.paper-preview { display:block; width:100%; height:62vh; border:1px solid var(--el-border-color); margin-top:12px; background:#eef1f0; }
.spacer { flex:1; }
.pager { justify-content:center; margin-top:10px; }
</style>
