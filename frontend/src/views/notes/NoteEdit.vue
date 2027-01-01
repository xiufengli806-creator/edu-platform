<template>
  <div class="note-edit-page">
    <!-- ============ 移动端：仿系统笔记详情页（大标题 + 元信息行 + 无工具条正文 + 底部工具条） ============ -->
    <div v-if="isMobile" class="m-edit">
      <input
        ref="titleInputRef"
        v-model="note.title"
        class="m-title"
        placeholder="标题"
        maxlength="200"
        @input="markDirty"
      />

      <div class="m-meta">
        <span>{{ mobileUpdatedAt }}</span>
        <span class="m-meta-dot">·</span>
        <span>共 {{ wordCount }} 字</span>
        <span class="m-meta-dot">·</span>
        <el-popover
          placement="bottom-start"
          :width="220"
          trigger="click"
          popper-class="m-cat-popper"
          :popper-options="POPPER_OPTIONS"
        >
          <template #reference>
            <button class="m-cat" aria-label="选择分类">{{ categoryName }} ▾</button>
          </template>
          <div class="m-cat-pop">
            <div class="m-tools-label">分类</div>
            <div class="m-tools-row">
              <button
                v-for="c in categoryOptions"
                :key="c"
                class="m-chip"
                :class="{ on: c === (note.category || '') }"
                @click="chooseCategory(c)"
              >{{ c || '未分类' }}</button>
            </div>
            <div class="m-cat-new">
              <input
                v-model="newCategory"
                class="m-cat-input"
                placeholder="新分类名称"
                maxlength="20"
                @keyup.enter="addCategory"
              />
              <button class="m-cat-add" :disabled="!newCategory.trim()" @click="addCategory">添加</button>
            </div>
          </div>
        </el-popover>
        <span class="m-meta-dot">·</span>
        <span class="m-save" :class="saveState">{{ saveStatusText }}</span>
      </div>

      <p v-if="recording" class="m-rec-tip">正在录音…说完点一下麦克风</p>
      <p v-else-if="voiceHint" class="m-rec-tip warn">点下方麦克风，说话即可转成文字</p>

      <div class="editor-shell m-shell">
        <div ref="editorRef" class="quill-editor" />
      </div>

      <div class="m-dock">
        <div class="m-dock-pill">
          <button
            class="m-dock-btn"
            :class="{ recording, hint: voiceHint }"
            aria-label="语音录入"
            :disabled="!asrReady || (!recording && recBlockedReason !== null)"
            @click="toggleRecord"
          >
            <el-icon><Microphone /></el-icon>
          </button>
          <button class="m-dock-btn" aria-label="插入图片" @click="pickFile('image')">
            <el-icon><Picture /></el-icon>
          </button>
          <button class="m-dock-btn" aria-label="添加附件" @click="pickFile('document')">
            <el-icon><Paperclip /></el-icon>
          </button>
          <el-popover
            placement="top"
            :width="264"
            trigger="click"
            popper-class="m-tools-popper"
            :popper-options="POPPER_OPTIONS"
          >
            <template #reference>
              <button class="m-dock-btn m-dock-aa" aria-label="文字工具">Aa</button>
            </template>
            <div class="m-tools">
              <div class="m-tools-label">文字</div>
              <div class="m-tools-row">
                <button class="m-chip" @click="applyFormat('bold', !formatActive('bold'))">加粗</button>
                <button class="m-chip" @click="applyFormat('header', formatActive('header') ? false : 2)">标题</button>
                <button class="m-chip" @click="applyFormat('list', 'bullet')">项目符号</button>
                <button class="m-chip" @click="applyFormat('list', 'ordered')">编号</button>
                <button class="m-chip" @click="applyFormat('blockquote', !formatActive('blockquote'))">引用</button>
                <button class="m-chip" @click="clearFormat">清除格式</button>
              </div>
              <div class="m-tools-label">语音识别语言</div>
              <div class="m-tools-row">
                <button
                  v-for="opt in ASR_LANGS"
                  :key="opt.value"
                  class="m-chip"
                  :class="{ on: asrLang === opt.value }"
                  @click="asrLang = opt.value"
                >{{ opt.label }}</button>
              </div>
            </div>
          </el-popover>
        </div>
      </div>
    </div>

    <!-- ============ 桌面端：保留原有面板与 Quill 工具条 ============ -->
    <template v-else>
      <PageHeader :title="note.title || '无标题'" description="编辑中，内容自动保存">
        <template #actions>
          <div class="header-actions">
            <span class="save-status" :class="saveState">
              <el-icon v-if="saveState === 'saving'" class="is-loading"><Loading /></el-icon>
              {{ saveStatusText }}
            </span>
            <el-button :icon="Back" @click="goBack">返回</el-button>
          </div>
        </template>
      </PageHeader>

      <div class="edit-panel">
        <el-input
          v-model="note.title"
          class="title-input"
          placeholder="输入标题"
          maxlength="200"
          @input="markDirty"
        />

        <div class="voice-bar">
          <el-button
            :type="recording ? 'danger' : 'default'"
            :icon="Microphone"
            :disabled="!asrReady || (!recording && recBlockedReason !== null)"
            @click="toggleRecord"
          >
            {{ recording ? '停止录音' : '语音录入' }}
          </el-button>
          <el-select v-model="asrLang" size="small" style="width: 130px" :disabled="recording">
            <el-option label="中文" value="zh-cn" />
            <el-option label="英文" value="en-us" />
            <el-option label="中英混说" value="zh-cn-en" />
          </el-select>
          <span v-if="recording" class="rec-tip"><el-icon class="is-loading"><Loading /></el-icon> 正在录音…</span>
          <span v-else-if="recBlockedReason" class="rec-tip warn">当前环境不支持录音（需 HTTPS 或授权麦克风）</span>
          <span v-else-if="!asrReady" class="rec-tip warn">语音识别服务未就绪</span>
        </div>

        <div class="editor-shell">
          <div ref="editorRef" class="quill-editor" />
        </div>

        <div class="foot-bar">
          <span class="word-count">{{ wordCount }} 字</span>
          <div class="spacer" />
          <el-button :icon="Upload" @click="pickFile('image')">插入图片</el-button>
          <el-button :icon="Document" @click="pickFile('document')">添加附件</el-button>
          <el-button type="primary" :icon="Check" :loading="saveState === 'saving'" @click="manualSave">保存</el-button>
        </div>
      </div>
    </template>

    <input ref="fileInput" type="file" hidden @change="onFileChosen" />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useRoute, useRouter, onBeforeRouteLeave } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Back, Check, Loading, Microphone, Upload, Document, Picture, Paperclip,
} from '@element-plus/icons-vue'
import Quill from 'quill'
import 'quill/dist/quill.snow.css'
import PageHeader from '@/components/common/PageHeader.vue'
import { useDevice } from '@/composables/useDevice'
import {
  getNote, autosaveNote, uploadAttachment, patchNoteMeta, listNotes,
  type NoteDetail, type NoteListItem,
} from '@/api/note'
import { fetchASR, getSpeechStatus } from '@/api/speech'
import { WavRecorder, checkRecorderSupport } from '@/utils/wavRecorder'

const route = useRoute()
const router = useRouter()
const noteId = String(route.params.id || '')
const { isMobile } = useDevice()

const note = reactive<NoteDetail>({
  id: '', title: '无标题', content_html: '', content_delta: null, content_text: '',
  word_count: 0, version: 1, owner_id: '', owner_name: '', is_deleted: false,
  category: '', pinned: false,
  attachment_count: 0, created_at: '', updated_at: '',
})

const editorRef = ref<HTMLElement | null>(null)
const fileInput = ref<HTMLInputElement | null>(null)
const titleInputRef = ref<HTMLInputElement | null>(null)
let quill: Quill | null = null

let baseVersion = 1
let isSetting = false

type SaveState = 'saved' | 'saving' | 'dirty' | 'conflict'
const saveState = ref<SaveState>('saved')
const wordCount = ref(0)

const saveStatusText = computed(() => ({
  saved: '已保存',
  saving: '保存中…',
  dirty: '未保存',
  conflict: '内容有冲突',
}[saveState.value]))

const asrReady = ref(false)
const recording = ref(false)
const asrLang = ref<'zh-cn' | 'en-us' | 'zh-cn-en'>('zh-cn')
let recorder: WavRecorder | null = null
const recBlockedReason = ref<string | null>(null)

/** 移动端工具弹层里的语音语言选项（与桌面端下拉同值） */
const ASR_LANGS: Array<{ label: string; value: 'zh-cn' | 'en-us' | 'zh-cn-en' }> = [
  { label: '中文', value: 'zh-cn' },
  { label: '英文', value: 'en-us' },
  { label: '中英混说', value: 'zh-cn-en' },
]

/** 从列表页「语音速记」进来时，点亮麦克风按钮引导开口 */
const voiceHint = ref(false)

// ─── 移动端：分类下拉（元信息行「未分类 ▾」）───
const categoryName = computed(() => note.category || '未分类')
/** 常用分类 + 本条笔记已有分类；'未分类' 用空串表示 */
const BASE_CATEGORIES = ['', '学习', '作业', '生活', '灵感']
const extraCategories = ref<string[]>([])
const categoryOptions = computed(() => {
  const set = new Set<string>(BASE_CATEGORIES)
  if (note.category) set.add(note.category)
  extraCategories.value.forEach((c) => set.add(c))
  return [...set]
})
const newCategory = ref('')

async function chooseCategory(c: string) {
  if ((note.category || '') === c) return
  try {
    const res = await patchNoteMeta(noteId, { category: c })
    note.category = res.category
    ElMessage.success(c ? `已归入「${c}」` : '已设为未分类')
  } catch {
    ElMessage.error('分类保存失败')
  }
}

async function addCategory() {
  const name = newCategory.value.trim()
  if (!name) return
  await chooseCategory(name)
  newCategory.value = ''
}

/** 拉一次本人笔记，把已存在的分类作为候选（失败不阻断编辑） */
async function loadCategoryCandidates() {
  try {
    const res = await listNotes({ page_size: 100 })
    extraCategories.value = [...new Set(res.items.map((i: NoteListItem) => i.category).filter(Boolean))] as string[]
  } catch {
    /* 忽略：候选仅为锦上添花 */
  }
}

/** 工具弹层贴近屏幕右边时留 12px 安全边距 */
const POPPER_OPTIONS = {
  modifiers: [{ name: 'preventOverflow', options: { padding: 12 } }],
}

let pendingKind: 'image' | 'document' = 'image'

const AUTOSAVE_DELAY = 800
let autosaveTimer: ReturnType<typeof setTimeout> | null = null
let saving = false

/** 字数统计：忽略空白与换行符，按非空白字符计数 */
function countChars(text: string | null | undefined): number {
  return (text || '').replace(/\s+/g, '').length
}

function currentDelta() {
  if (!quill) return null
  try {
    return JSON.parse(JSON.stringify(quill.getContents()))
  } catch {
    return null
  }
}

function markDirty() {
  if (isSetting) return
  saveState.value = 'dirty'
  scheduleAutosave()
}

// ─── 移动端：元信息行与文字工具 ───

/** 后端存的是 naive UTC，补 Z 后按本地时区解析 */
function parseTime(iso: string): Date | null {
  if (!iso) return null
  const d = new Date(iso.endsWith('Z') ? iso : iso + 'Z')
  return isNaN(d.getTime()) ? null : d
}

/** 参考图元信息行的时间：今天 22:26 / 9月15日 / 2025年9月15日 */
const mobileUpdatedAt = computed(() => {
  const d = parseTime(note.updated_at)
  if (!d) return ''
  const hm = `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
  const today = new Date()
  const sameDay = d.toDateString() === today.toDateString()
  if (sameDay) return `今天 ${hm}`
  const yesterday = new Date(today.getTime() - 86400_000)
  if (d.toDateString() === yesterday.toDateString()) return `昨天 ${hm}`
  return d.getFullYear() === today.getFullYear()
    ? `${d.getMonth() + 1}月${d.getDate()}日 ${hm}`
    : `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日`
})

function formatActive(name: string): boolean {
  if (!quill) return false
  const fmt = quill.getFormat()
  return Boolean((fmt as Record<string, unknown>)[name])
}

function applyFormat(name: string, value: unknown) {
  if (!quill) return
  const range = quill.getSelection(true)
  if (!range) return
  if (range.length > 0) {
    quill.formatText(range.index, range.length, { [name]: value }, 'user')
  } else {
    // 光标态：没选文字时设为待输入格式，接着打出去的字就带上粗体/标题
    quill.format(name, value, 'user')
  }
  quill.focus()
  markDirty()
}

function clearFormat() {
  if (!quill) return
  const range = quill.getSelection(true)
  if (!range) return
  if (range.length > 0) quill.removeFormat(range.index, range.length, 'user')
  else ['bold', 'header', 'list', 'blockquote'].forEach((f) => quill?.format(f, false, 'user'))
  quill.focus()
  markDirty()
}

function scheduleAutosave() {
  if (autosaveTimer) clearTimeout(autosaveTimer)
  autosaveTimer = setTimeout(() => { autosaveTimer = null; doAutosave() }, AUTOSAVE_DELAY)
}

function clearAutosaveTimer() {
  if (autosaveTimer) { clearTimeout(autosaveTimer); autosaveTimer = null }
}

async function collectAndSave() {
  return {
    title: note.title || '无标题',
    content_html: quill ? quill.root.innerHTML : note.content_html,
    content_delta: currentDelta(),
    content_text: quill ? quill.getText() : note.content_text,
  }
}

async function doAutosave() {
  if (saving || saveState.value === 'conflict') return
  if (saveState.value === 'saved') return
  saving = true
  saveState.value = 'saving'
  try {
    const payload = await collectAndSave()
    const res = await autosaveNote(noteId, { ...payload, base_version: baseVersion })
    baseVersion = res.version
    wordCount.value = countChars(payload.content_text)
    saveState.value = 'saved'
  } catch (e: any) {
    const status = e?.response?.status
    if (status === 409) {
      await handleConflict(e?.response?.data?.detail)
    } else {
      saveState.value = 'dirty'
    }
  } finally {
    saving = false
    if (saveState.value === 'dirty') scheduleAutosave()
  }
}

async function manualSave() {
  clearAutosaveTimer()
  await doAutosave()
  if (saveState.value === 'saved') ElMessage.success('已保存')
}

async function flushIfDirty() {
  clearAutosaveTimer()
  if (saveState.value === 'dirty' || saveState.value === 'saving') {
    await doAutosave()
  }
}

async function handleConflict(detail: any) {
  saveState.value = 'conflict'
  try {
    await ElMessageBox.confirm(
      '笔记在其它地方被修改过，内容已冲突。选择"加载最新"覆盖本地编辑，或"继续编辑"稍后手动保存（可能再次冲突）。',
      '保存冲突',
      { confirmButtonText: '加载最新', cancelButtonText: '继续编辑', type: 'warning' }
    )
    applyServerContent(detail)
    baseVersion = detail?.version ?? baseVersion
    saveState.value = 'saved'
  } catch {
    saveState.value = 'dirty'
  }
}

function applyServerContent(detail: any) {
  if (!quill || !detail) return
  isSetting = true
  try {
    if (detail.content_delta) {
      quill.setContents(detail.content_delta)
    } else if (detail.content_html) {
      quill.root.innerHTML = detail.content_html
    }
    if (detail.title) note.title = detail.title
  } finally {
    isSetting = false
  }
  wordCount.value = countChars(quill.getText())
}

function goBack() { router.push('/notes') }

async function toggleRecord() {
  voiceHint.value = false
  if (recording.value) {
    await stopAndTranscribe()
    return
  }
  const reason = checkRecorderSupport()
  if (reason) { recBlockedReason.value = reason; ElMessage.warning('当前环境不支持录音'); return }
  try {
    recorder = new WavRecorder()
    await recorder.start()
    recording.value = true
  } catch (e) {
    ElMessage.error('无法访问麦克风，请检查权限')
    recorder = null
  }
}

async function stopAndTranscribe() {
  if (!recorder) return
  recording.value = false
  let wav: Blob
  try {
    wav = await recorder.stop()
  } catch {
    ElMessage.error('录音结束失败')
    return
  } finally {
    recorder = null
  }
  try {
    const res = await fetchASR(wav, asrLang.value as any)
    if (res.success && res.text) {
      insertAtCursor(res.text)
      ElMessage.success('已插入语音转写')
    } else {
      ElMessage.warning('未识别到内容')
    }
  } catch (e: any) {
    if (e?.response?.status === 503) ElMessage.error('语音识别未配置')
    else ElMessage.error('语音识别失败')
  }
}

function insertAtCursor(text: string) {
  if (!quill) return
  const idx = quill.getSelection(true)?.index ?? quill.getLength()
  quill.insertText(idx, text)
  quill.focus()
  markDirty()
}

function pickFile(kind: 'image' | 'document') {
  pendingKind = kind
  if (!fileInput.value) return
  fileInput.value.accept = kind === 'image' ? 'image/*' : ''
  fileInput.value.value = ''
  fileInput.value.click()
}

async function onFileChosen(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  try {
    const res = await uploadAttachment(file, pendingKind, noteId)
    if (pendingKind === 'image') {
      const idx = quill?.getSelection(true)?.index ?? quill?.getLength() ?? 0
      quill?.insertEmbed(idx, 'image', res.url, 'user')
      quill?.focus()
      markDirty()
      ElMessage.success('图片已插入')
    } else {
      const name = res.original_name || '附件'
      const url = window.location.origin + res.url
      const idx = quill?.getSelection(true)?.index ?? quill?.getLength() ?? 0
      quill?.insertText(idx, name, 'user')
      quill?.formatText(idx, name.length, { link: url, color: '#409EFF' }, 'user')
      quill?.focus()
      markDirty()
      ElMessage.success('附件链接已插入')
    }
    note.attachment_count += 1
  } catch (err: any) {
    const detail = err?.response?.data?.detail
    ElMessage.error(typeof detail === 'string' ? detail : '上传失败')
  }
}

async function loadNote() {
  try {
    const data = await getNote(noteId)
    Object.assign(note, data)
    baseVersion = data.version
    note.title = data.title
    wordCount.value = data.word_count
  } catch (e: any) {
    if (e?.response?.status === 404) {
      ElMessage.error('笔记不存在或已删除')
      router.replace('/notes')
    }
  }
}

function initEditor() {
  if (!editorRef.value) return
  quill = new Quill(editorRef.value, {
    theme: 'snow',
    placeholder: '开始记录…',
    modules: {
      // 移动端仿系统笔记：正文区不放工具条，格式由底部「Aa」弹层提供
      toolbar: isMobile.value
        ? false
        : [
            [{ header: [1, 2, 3, false] }],
            ['bold', 'italic', 'underline', 'strike'],
            [{ list: 'ordered' }, { list: 'bullet' }],
            [{ color: [] }, { background: [] }],
            ['blockquote', 'code-block'],
            ['clean'],
          ],
    },
  })

  isSetting = true
  if (note.content_delta) {
    try { quill.setContents(note.content_delta as any) } catch { quill.root.innerHTML = note.content_html || '' }
  } else if (note.content_html) {
    quill.root.innerHTML = note.content_html
  }
  isSetting = false
  wordCount.value = countChars(quill.getText())

  quill.on('text-change', (_d, _r, source) => {
    if (source === 'user') markDirty()
  })
}

async function checkAsr() {
  try {
    const st = await getSpeechStatus()
    asrReady.value = !!st.asr
  } catch {
    asrReady.value = false
  }
  recBlockedReason.value = checkRecorderSupport()
}

onMounted(async () => {
  await loadNote()
  await nextTick()
  initEditor()
  checkAsr()
  if (isMobile.value) void loadCategoryCandidates()

  if (!isMobile.value) return
  const focus = route.query.focus === '1'
  const voice = route.query.voice === '1'
  if (!focus && !voice) return
  if (focus) {
    // 列表页点「＋」新建：选中标题，手一放就能打字
    titleInputRef.value?.focus()
    titleInputRef.value?.select()
  }
  if (voice) voiceHint.value = true
  // 抹掉 query，避免刷新/返回时重复触发
  router.replace({ path: route.path, query: {} })
})

onBeforeRouteLeave(async () => { await flushIfDirty() })
onBeforeUnmount(() => {
  clearAutosaveTimer()
  if (saveState.value === 'dirty') void doAutosave()
})
</script>

<style scoped>
/* ============ 移动端 ============ */
.m-edit {
  display: flex;
  flex-direction: column;
  min-height: calc(100dvh - 52px - env(safe-area-inset-top) + 12px);
  margin: -12px;
  padding: 4px 16px 0;
  background: var(--bg-primary);
}

.m-title {
  width: 100%;
  padding: 10px 0 4px;
  border: none;
  outline: none;
  background: transparent;
  font-family: var(--font-family-display);
  font-size: 26px;
  font-weight: 700;
  line-height: 1.4;
  color: var(--text-primary);
}
.m-title::placeholder { color: var(--border-dark); }

.m-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border-light);
  font-size: 13px;
  color: var(--text-tertiary);
}
.m-meta-dot { opacity: 0.5; }
.m-save.saved { color: var(--color-success); }
.m-save.saving { color: var(--color-primary); }
.m-save.dirty { color: var(--color-warning); }
.m-save.conflict { color: var(--color-danger); }

/* 元信息行的分类按钮（未分类 ▾） */
.m-cat {
  padding: 2px 6px;
  border: none;
  border-radius: var(--radius-sm);
  background: color-mix(in srgb, var(--color-accent) 10%, transparent);
  color: var(--color-accent);
  font-family: inherit;
  font-size: 13px;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}
.m-cat:active { transform: scale(0.96); }
.m-cat-pop { display: flex; flex-direction: column; gap: 8px; }
.m-cat-new { display: flex; gap: 6px; margin-top: 2px; }
.m-cat-input {
  flex: 1;
  min-width: 0;
  height: 36px;
  padding: 0 10px;
  border: 1px solid var(--border-base);
  border-radius: var(--radius-sm);
  background: var(--bg-primary);
  color: var(--text-primary);
  font-family: inherit;
  font-size: 13px;
}
.m-cat-add {
  height: 36px;
  padding: 0 12px;
  border: none;
  border-radius: var(--radius-sm);
  background: var(--color-accent);
  color: var(--text-inverse);
  font-family: inherit;
  font-size: 13px;
  cursor: pointer;
}
.m-cat-add:disabled { opacity: 0.4; }

.m-rec-tip { margin: 10px 0 0; font-size: 13px; color: var(--text-secondary); }
.m-rec-tip.warn { color: var(--color-warning); }

/* 正文：无边框无工具条，只留纸面 */
.m-shell { flex: 1; margin-top: 14px; }
.m-shell :deep(.ql-container) {
  border: none;
  border-radius: 0;
  min-height: 45vh;
  background: transparent;
  font-family: var(--font-family-sans);
}
.m-shell :deep(.ql-editor) {
  min-height: 45vh;
  padding: 0;
  font-size: 17px;
  line-height: 1.9;
  color: var(--text-primary);
}
.m-shell :deep(.ql-editor.ql-blank::before) {
  left: 0;
  font-style: normal;
  color: var(--border-dark);
}

.m-dock {
  position: sticky;
  /* 抵消 .mobile-main 的 12px 下内边距，否则工具条与屏幕底边会留一条缝 */
  bottom: -12px;
  z-index: 20;
  display: flex;
  justify-content: center;
  padding: 10px 0 calc(22px + env(safe-area-inset-bottom));
  margin: 12px -16px 0;
}
/* 参考图里的白色胶囊背板 */
.m-dock-pill {
  display: flex;
  align-items: center;
  gap: 10px;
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
  color: var(--text-secondary);
  font-family: inherit;
  font-size: 17px;
  font-weight: 700;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  transition: transform var(--transition-fast), color var(--transition-fast), background var(--transition-fast);
}
.m-dock-btn:active { transform: scale(0.94); }
.m-dock-btn:disabled { opacity: 0.4; }
.m-dock-btn.recording {
  background: var(--color-danger);
  color: var(--text-inverse);
}
.m-dock-btn.hint {
  color: var(--color-accent);
  background: color-mix(in srgb, var(--color-accent) 12%, transparent);
  animation: m-hint-pulse 1.2s ease-in-out infinite;
}
@keyframes m-hint-pulse {
  0%, 100% { box-shadow: var(--shadow-base); }
  50% { box-shadow: 0 0 0 6px color-mix(in srgb, var(--color-accent) 22%, transparent); }
}
.m-dock-aa { font-size: 16px; letter-spacing: -0.5px; }

.m-tools { display: flex; flex-direction: column; gap: 8px; }
.m-tools-label { font-size: 12px; color: var(--text-tertiary); }
.m-tools-row { display: flex; flex-wrap: wrap; gap: 6px; }
.m-chip {
  min-height: 40px;
  padding: 8px 14px;
  border: 1px solid var(--border-base);
  border-radius: var(--radius-full);
  background: var(--bg-primary);
  color: var(--text-secondary);
  font-family: inherit;
  font-size: 13px;
  cursor: pointer;
}
.m-chip.on {
  background: var(--color-accent);
  border-color: var(--color-accent);
  color: var(--text-inverse);
}

/* ============ 桌面端（原有样式） ============ */
.header-actions { display: flex; align-items: center; gap: 14px; }
.save-status { font-size: 13px; color: var(--el-text-color-secondary); display: inline-flex; align-items: center; gap: 4px; }
.save-status.saved { color: var(--el-color-success); }
.save-status.saving { color: var(--el-color-primary); }
.save-status.dirty { color: var(--el-color-warning); }
.save-status.conflict { color: var(--el-color-danger); }

.edit-panel {
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-light);
  border-radius: 10px;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.title-input :deep(.el-input__wrapper) { box-shadow: none; padding: 0; }
.title-input :deep(.el-input__inner) { font-size: 22px; font-weight: 700; height: 40px; }

.voice-bar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.rec-tip { font-size: 13px; color: var(--el-text-color-secondary); display: inline-flex; align-items: center; gap: 4px; }
.rec-tip.warn { color: var(--el-color-warning); }

.editor-shell { border-radius: 6px; }
.quill-editor { background: #fff; }
:deep(.ql-toolbar) { border-color: var(--el-border-color-light); border-radius: 6px 6px 0 0; }
:deep(.ql-container) {
  border-color: var(--el-border-color-light);
  border-radius: 0 0 6px 6px;
  min-height: 360px;
  font-size: 15px;
  line-height: 1.8;
}
:deep(.ql-editor) { min-height: 360px; }

.foot-bar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; row-gap: 8px; }
.foot-bar .spacer { flex: 1; }
.word-count { font-size: 13px; color: var(--el-text-color-secondary); }

/* 小屏适配：底部操作栏换行 + 按钮转图标，避免「保存」被裁出视口 */
@media (max-width: 480px) {
  .foot-bar { gap: 8px; }
  .foot-bar :deep(.el-button) { margin-left: 0; padding: 8px 12px; }
  .foot-bar :deep(.el-button > span) { display: none; }
}
</style>
