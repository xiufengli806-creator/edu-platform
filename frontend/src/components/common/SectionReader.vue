<template>
  <div class="sr">
    <!-- 吸顶导航：短列表用目录点，长列表用定位条（95 节的单元摆 95 个 chip 反而没用） -->
    <div v-if="isPaged && items.length > 1" class="sr-page-nav">
      <button type="button" :disabled="activeIdx === 0" @click="scrollTo(activeIdx - 1)">上一节</button>
      <select :value="activeIdx" aria-label="选择讲解小节" @change="scrollTo(Number(($event.target as HTMLSelectElement).value))">
        <option v-for="(item, index) in items" :key="index" :value="index">{{ index + 1 }}/{{ items.length }} · {{ cardTitle(item) || typeMeta(item.type).label }}</option>
      </select>
      <button type="button" :disabled="activeIdx === items.length - 1" @click="scrollTo(activeIdx + 1)">下一节</button>
    </div>
    <div v-else-if="items.length > 1" class="sr-toc">
      <div v-if="items.length > LONG_TOC" class="sr-pos">
        <span class="sr-pos-no">{{ activeIdx + 1 }} / {{ items.length }}</span>
        <span class="sr-pos-title">{{ cardTitle(items[activeIdx]) || typeMeta(items[activeIdx].type).label }}</span>
      </div>
      <template v-else>
        <button
          v-for="(it, i) in items"
          :key="i"
          type="button"
          :class="['sr-toc-chip', { active: activeIdx === i }]"
          :style="{ '--gc': typeColor(it.type) }"
          @click="scrollTo(i)"
        >
          <span class="sr-toc-no">{{ i + 1 }}</span>
          {{ chipTitle(it) }}
        </button>
      </template>
    </div>

    <section
      v-for="(it, i) in items"
      v-show="!isPaged || activeIdx === i"
      :key="i"
      :ref="(el) => setCardRef(i, el as HTMLElement | null)"
      :class="['sr-card', `sr-${it.type}`]"
      :style="{ '--gc': typeColor(it.type) }"
    >
      <header class="sr-head">
        <span class="sr-num">{{ String(i + 1).padStart(2, '0') }}</span>
        <span v-if="showBadge(it)" class="sr-type">
          {{ typeMeta(it.type).icon }} {{ typeMeta(it.type).label }}
        </span>
        <h4 v-if="cardTitle(it)" class="sr-title">{{ cardTitle(it) }}</h4>
        <button v-if="speakable" type="button" class="sr-speak" title="朗读本节" @click="emit('speak', it)">
          🔊
        </button>
      </header>

      <div class="sr-body">
        <template v-for="(b, bi) in it.blocks" :key="bi">
          <!-- 中英对照分组（情景对话·交际规则） -->
          <div v-if="b.kind === 'groups'" class="sr-groups">
            <div v-for="(g, gi) in b.groups" :key="gi" class="sr-group">
              <div v-if="g.title" class="sr-ghead">
                <span class="sr-gno">{{ g.no || gi + 1 }}</span>
                <span class="sr-gtitle" v-html="inlineMd(g.title)"></span>
              </div>
              <div v-if="g.lines.length" class="sr-lines">
                <div v-for="(p, pi) in g.lines" :key="pi" class="sr-line">
                  <span
                    :class="['sr-line-en', { 'sr-playable': isPlayable(p.en), playing: playingKey === `g${i}-${bi}-${gi}-${pi}` }]"
                    v-html="inlineMd(p.en)"
                    @click="speak(p.en, `g${i}-${bi}-${gi}-${pi}`, 0)"
                  ></span>
                  <span v-if="p.zh" class="sr-line-zh" v-html="inlineMd(p.zh)"></span>
                  <span v-if="p.note" class="sr-line-note" v-html="inlineMd(p.note)"></span>
                </div>
              </div>
            </div>
          </div>

          <!-- 角色气泡（情景对话·场景对话） -->
          <div v-else-if="b.kind === 'dialogues'" class="sr-dialogues">
            <div v-for="(d, di) in b.dialogues" :key="di" class="sr-dlg">
              <div v-if="d.title" class="sr-dlg-tag" v-html="inlineMd(d.title)"></div>
              <div
                v-for="(t, ti) in d.turns"
                :key="ti"
                class="sr-turn"
                :class="[`role-${t.role}`, { 'is-last': ti === d.turns.length - 1 }]"
              >
                <span class="sr-avatar">{{ t.initial }}</span>
                <div class="sr-bubble">
                  <span v-if="t.speaker.length > 2" class="sr-who">{{ t.speaker }}</span>
                  <span
                    :class="['sr-said', { 'sr-playable': isPlayable(t.text), playing: playingKey === `d${i}-${bi}-${di}-${ti}` }]"
                    v-html="inlineMd(t.text)"
                    @click="speak(t.text, `d${i}-${bi}-${di}-${ti}`, ti % 2)"
                  ></span>
                </div>
              </div>
            </div>
          </div>

          <!-- 词汇 chip -->
          <div v-else-if="b.kind === 'chips'" class="sr-chips">
            <span v-for="(w, wi) in b.words" :key="wi" class="sr-chip">
              {{ w.word }}<em v-if="w.note" class="sr-chip-note">{{ w.note }}</em>
            </span>
          </div>

          <!-- 速查行：想做什么 › 就说 -->
          <div v-else-if="b.kind === 'says'" class="sr-says">
            <div v-for="(s, si) in b.rows" :key="si" class="sr-say">
              <span class="sr-say-do">{{ s.do }}</span>
              <span class="sr-say-arrow">›</span>
              <span
                :class="['sr-say-say', { 'sr-playable': isPlayable(s.say), playing: playingKey === `s${i}-${bi}-${si}` }]"
                v-html="inlineMd(s.say)"
                @click="speak(s.say, `s${i}-${bi}-${si}`, 0)"
              ></span>
            </div>
          </div>

          <!-- ✗ / ✓ 错误对照 -->
          <div v-else-if="b.kind === 'mistakes'" class="sr-mistakes">
            <div v-for="(m, mi) in b.items" :key="mi" class="sr-mm">
              <div class="sr-mm-row sr-mm-wrong">
                <i class="sr-mm-mark">✗</i><span v-html="inlineMd(m.wrong)"></span>
              </div>
              <div v-if="m.right" class="sr-mm-row sr-mm-right">
                <i class="sr-mm-mark">✓</i><span v-html="inlineMd(m.right)"></span>
              </div>
              <p v-if="m.why" class="sr-mm-why" v-html="inlineMd(m.why)"></p>
            </div>
          </div>

          <!-- 段内小标题（语法讲解） -->
          <h5 v-else-if="b.kind === 'subhead'" class="sr-subhead">
            <span class="sr-subhead-bar"></span>{{ b.text }}
          </h5>

          <!-- 古文/启蒙原文诵读（知识乐园） -->
          <div v-else-if="b.kind === 'verse'" class="sr-verse">
            <div v-for="(l, li) in b.lines" :key="li" class="sr-verse-line">
              <span v-for="(c, ci) in splitVerse(l)" :key="ci" class="sr-verse-cell">{{ c }}</span>
            </div>
          </div>

          <!-- 口诀/ chant 引用块（知识讲解） -->
          <div v-else-if="b.kind === 'chant'" class="sr-chant">
            <span class="sr-chant-mark">🎵</span>
            <div class="sr-chant-body">
              <span v-for="(l, li) in b.lines" :key="li" class="sr-chant-line" v-html="inlineMd(l)"></span>
            </div>
          </div>

          <!-- 表格 -->
          <div v-else-if="b.kind === 'table'" class="sr-table" v-html="b.html"></div>

          <!-- 兜底正文 -->
          <div v-else class="sr-prose" v-html="b.html"></div>
        </template>
      </div>
    </section>
    <div v-if="isPaged && items.length > 1" class="sr-page-nav">
      <button type="button" :disabled="activeIdx === 0" @click="scrollTo(activeIdx - 1)">上一节</button>
      <span>{{ activeIdx + 1 }} / {{ items.length }}</span>
      <button type="button" :disabled="activeIdx === items.length - 1" @click="scrollTo(activeIdx + 1)">下一节</button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, nextTick, onBeforeUnmount } from 'vue'
import { parseSections, inlineMd } from './sectionParser'
import type { Variant, Section, Item } from './sectionParser'
import { useDevice } from '@/composables/useDevice'

const props = withDefaults(defineProps<{ sections: Section[]; variant?: Variant; speakable?: boolean; playable?: boolean; playingKey?: string; mobilePaged?: boolean }>(), {
  variant: 'grammar',
  speakable: false,
  playable: false,
  playingKey: '',
  mobilePaged: false,
})
const { isMobile } = useDevice()
const isPaged = computed(() => props.mobilePaged && isMobile.value)

// speak = 整节朗读（知识乐园的 Item 链路）；play = 逐句发音（情景对话的英文句子），
// 父组件接到 play 后做 TTS，并用回传 key 标记播放中状态。
const emit = defineEmits<{
  (e: 'speak', item: Item): void
  (e: 'play', payload: { text: string; key: string; vi: number }): void
}>()

function isPlayable(text: string): boolean {
  return props.playable && /[A-Za-z]/.test(text || '')
}

/** 去掉 markdown 强调符号，留下适合发音的纯文本 */
function speak(raw: string, key: string, vi: number) {
  if (!isPlayable(raw)) return
  const text = (raw || '').replace(/[*_]/g, '').trim()
  if (!text) return
  emit('play', { text, key, vi })
}

// 超过这个数量就不摆目录点，改用一个定位条（知识乐园最长的单元有 95 节）
const LONG_TOC = 18

// 三个模块对同一组维度的叫法不同，标签随之切换
const LABELS: Record<Variant, Record<string, { icon: string; label: string }>> = {
  grammar: {
    rule: { icon: '📘', label: '规则' },
    example: { icon: '📗', label: '示例' },
    tip: { icon: '💡', label: '技巧' },
    mistake: { icon: '⚠️', label: '易错' },
  },
  dialogue: {
    rule: { icon: '📏', label: '交际规则' },
    example: { icon: '💬', label: '场景对话' },
    tip: { icon: '💡', label: '地道提示' },
    mistake: { icon: '⚠️', label: '常见错误' },
  },
  park: {
    intro: { icon: '🌱', label: '介绍' },
    background: { icon: '🧭', label: '背景讲解' },
    knowledge: { icon: '📚', label: '知识' },
    original: { icon: '📜', label: '原文诵读' },
    translation: { icon: '💬', label: '白话意思' },
    insight: { icon: '💡', label: '道理赏析' },
    fun_fact: { icon: '🎈', label: '你知道吗' },
    table: { icon: '📋', label: '一览' },
  },
  // 知识讲解的类型是从标题关键词推出来的，认不出的统一叫「讲解」
  explanation: {
    body: { icon: '📖', label: '讲解' },
    rule: { icon: '📘', label: '规则' },
    word: { icon: '🔤', label: '词汇' },
    pattern: { icon: '🧩', label: '句型' },
    phonics: { icon: '🔊', label: '拼读' },
    story: { icon: '📄', label: '课文' },
    example: { icon: '💬', label: '例句' },
    tip: { icon: '💡', label: '建议' },
    mistake: { icon: '⚠️', label: '易错' },
    cross: { icon: '🌍', label: '跨学科' },
    lit: { icon: '🏛', label: '文学' },
  },
}

const TYPE_COLOR: Record<string, string> = {
  rule: '#3b82f6',
  example: '#10b981',
  tip: '#f59e0b',
  mistake: '#ef4444',
  // 知识乐园：色相互拉开，并避开学习模式的陶土橙主题色（#c45c26）
  knowledge: '#0f9d76',
  intro: '#7c3aed',
  background: '#2f6fed',
  original: '#b3324f',
  translation: '#0891b2',
  insight: '#db2777',
  fun_fact: '#eab308',
  table: '#64748b',
  // 知识讲解：其余类型复用上面已有的色，只补一个中性「讲解」色
  body: '#5f6caf',
}

function typeMeta(t: string) {
  return LABELS[props.variant][t] || { icon: '📌', label: '讲解' }
}

function typeColor(t: string): string {
  return TYPE_COLOR[t] || 'var(--color-primary)'
}

// 没标题时靠徽章说明类型；标题自己已经把类型名说出来的（“原文诵读（一）：…”）就不再重复摆一个
function showBadge(it: Item): boolean {
  const label = typeMeta(it.type).label
  const title = (it.title || '').trim()
  return !title || !title.startsWith(label)
}

/** 诵读行按句号切成分句块；不用后查——旧 webview 不支持 lookbehind */
function splitVerse(line: string): string[] {
  const parts = line
    .split('。')
    .map((s) => s.trim())
    .filter(Boolean)
  if (!parts.length) return [line]
  return parts.map((p) => p + '。')
}

/** 卡片自己已经编了号，标题里重复的序号（“1. 分封制”、“一、什么是…”）就不再显示 */
function cleanTitle(title: string): string {
  return (title || '').replace(/^\s*(?:[一二三四五六七八九十]+、|\d+\s*[.、)]\s*)/, '').trim()
}

function cardTitle(it: Item | undefined): string {
  return it ? cleanTitle(it.title) : ''
}

/** 目录点已经编了号，没标题的节就直接报类型名（“第 1 节”跟前面的编号是重复信息） */
function chipTitle(it: Item): string {
  const clean = cleanTitle(it.title)
  const text = clean || typeMeta(it.type).label
  return text.length > 10 ? text.slice(0, 10) + '…' : text
}

const items = computed(() => parseSections(props.sections, props.variant))

// ---------- 目录锚点 + 滚动高亮 ----------

const cardRefs = ref<HTMLElement[]>([])
const activeIdx = ref(0)
let scrollTarget: EventTarget | null = null

function setCardRef(i: number, el: HTMLElement | null) {
  if (el) cardRefs.value[i] = el
}

function detach() {
  if (scrollTarget) {
    scrollTarget.removeEventListener('scroll', onScroll as EventListener)
    scrollTarget = null
  }
}

/**
 * 真正的滚动源得往上找：乐园/语法用的是布局的 .mobile-main，
 * 知识讲解用的是自己那块 max-height + overflow 的内容区。
 */
function scrollParent(el: HTMLElement | null): HTMLElement | null {
  let node = el?.parentElement || null
  while (node && node !== document.body) {
    const oy = getComputedStyle(node).overflowY
    if ((oy === 'auto' || oy === 'scroll') && node.scrollHeight > node.clientHeight + 8) return node
    node = node.parentElement
  }
  return null
}

/**
 * 卡片是异步数据到了才渲染的，拿不到容器时重试几次；
 * 不能拿不到就直接把 window 缓存下来，否则监听器永远打不到真实滚动源。
 */
function attach(retry = 5) {
  if (isPaged.value) return
  const el = scrollParent(cardRefs.value[0] || null)
  if (el) {
    scrollTarget = el
    el.addEventListener('scroll', onScroll as EventListener, { passive: true })
    onScroll()
    return
  }
  if (retry > 0) {
    setTimeout(() => attach(retry - 1), 120)
    return
  }
  // 整页滚动的布局兜底挂 window
  scrollTarget = window
  window.addEventListener('scroll', onScroll as EventListener, { passive: true })
  onScroll()
}

function onScroll() {
  if (isPaged.value) return
  const marker = 150
  let idx = 0
  cardRefs.value.forEach((el, i) => {
    if (el && el.getBoundingClientRect().top <= marker) idx = i
  })
  activeIdx.value = idx
}

function scrollTo(i: number) {
  if (i < 0 || i >= items.value.length) return
  activeIdx.value = i
  nextTick(() => cardRefs.value[i]?.scrollIntoView({ behavior: isPaged.value ? 'auto' : 'smooth', block: 'start' }))
}

watch(
  [() => props.sections, isPaged],
  async () => {
    cardRefs.value = []
    activeIdx.value = 0
    detach()
    await nextTick()
    if (items.value.length) attach()
  },
  { immediate: true }
)

onBeforeUnmount(detach)
</script>

<style scoped>
.sr-page-nav { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.sr-page-nav button { min-height: 44px; padding: 8px 10px; border: 1px solid var(--border-light); border-radius: 10px; background: var(--bg-primary); color: var(--color-primary); font: inherit; font-size: 12px; flex-shrink: 0; }
.sr-page-nav button:disabled { color: var(--text-tertiary); opacity: 0.5; }
.sr-page-nav select { width: 100%; min-width: 0; min-height: 44px; border: 1px solid var(--border-base); border-radius: 10px; padding: 6px; background: var(--bg-primary); color: var(--text-primary); font: inherit; font-size: 12px; }
.sr-page-nav span { font-size: 12px; color: var(--text-tertiary); }
.sr {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

/* ---- 吸顶目录 ---- */
.sr-toc {
  position: sticky;
  top: 0;
  z-index: 5;
  display: flex;
  gap: 6px;
  overflow-x: auto;
  padding: 8px 2px;
  margin: -2px -2px 2px;
  background: color-mix(in srgb, var(--bg-secondary, #f2f3f5) 90%, transparent);
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
  scrollbar-width: none;
}

.sr-toc::-webkit-scrollbar {
  display: none;
}

.sr-toc-chip {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 11px;
  border-radius: 14px;
  border: 1px solid var(--border-light);
  background: var(--bg-primary);
  font-size: 12px;
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.15s;
}

.sr-toc-no {
  font-size: 10px;
  font-weight: 800;
  color: var(--text-quaternary, #bbb);
  font-variant-numeric: tabular-nums;
}

.sr-toc-chip.active {
  background: var(--gc);
  border-color: var(--gc);
  color: #fff;
}

.sr-toc-chip.active .sr-toc-no {
  color: rgba(255, 255, 255, 0.7);
}

/* 长列表的定位条：只告诉孩子“读到第几节、是哪一节” */
.sr-pos {
  display: flex;
  align-items: baseline;
  gap: 8px;
  width: 100%;
  padding: 5px 12px;
  border-radius: 14px;
  border: 1px solid var(--border-light);
  background: var(--bg-primary);
  font-size: 12px;
  color: var(--text-secondary);
}

.sr-pos-no {
  flex-shrink: 0;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  color: var(--text-tertiary);
}

.sr-pos-title {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* ---- 卡片：类型色由 --gc 单点控制（内联注入） ---- */
.sr-card {
  --gc: var(--color-primary);
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: 14px;
  overflow: hidden;
  scroll-margin-top: 62px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}

.sr-head {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  background: linear-gradient(
    90deg,
    color-mix(in srgb, var(--gc) 12%, var(--bg-primary)),
    color-mix(in srgb, var(--gc) 3%, var(--bg-primary))
  );
  border-bottom: 1px solid color-mix(in srgb, var(--gc) 18%, transparent);
}

.sr-num {
  font-size: 18px;
  font-weight: 800;
  font-style: italic;
  letter-spacing: 0.5px;
  color: var(--gc);
  opacity: 0.85;
  font-variant-numeric: tabular-nums;
}

.sr-type {
  flex-shrink: 0;
  padding: 2px 8px;
  border-radius: 10px;
  background: color-mix(in srgb, var(--gc) 14%, var(--bg-primary));
  border: 1px solid color-mix(in srgb, var(--gc) 30%, transparent);
  color: var(--gc);
  font-size: 11px;
  font-weight: 600;
}

.sr-title {
  flex: 1;
  min-width: 0;
  margin: 0;
  font-size: 16px;
  font-weight: 700;
  color: var(--text-primary);
  line-height: 1.4;
}

.sr-speak {
  flex-shrink: 0;
  width: 28px;
  height: 28px;
  border: none;
  border-radius: 50%;
  background: color-mix(in srgb, var(--gc) 12%, var(--bg-primary));
  font-size: 14px;
  line-height: 1;
  cursor: pointer;
}

.sr-body {
  padding: 13px 14px 16px;
  font-size: 14px;
  line-height: 1.7;
  color: var(--text-secondary);
  word-break: break-word;
}

/* ================= 中英对照分组 ================= */
.sr-groups {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.sr-ghead {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.sr-gno {
  flex-shrink: 0;
  width: 20px;
  height: 20px;
  border-radius: 6px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--gc);
  color: #fff;
  font-size: 11px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.sr-gtitle {
  font-size: 14.5px;
  font-weight: 700;
  color: var(--text-primary);
  line-height: 1.45;
}

.sr-lines {
  border-left: 2px solid color-mix(in srgb, var(--gc) 22%, transparent);
  padding-left: 12px;
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.sr-line {
  position: relative;
}

.sr-line::before {
  content: '';
  position: absolute;
  left: -17px;
  top: 8px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: color-mix(in srgb, var(--gc) 55%, var(--bg-primary));
}

.sr-line-en {
  display: block;
  font-size: 14.5px;
  font-weight: 600;
  color: var(--text-primary);
  line-height: 1.5;
}

.sr-line-zh {
  display: block;
  margin-top: 1px;
  font-size: 12.5px;
  color: var(--text-tertiary);
  line-height: 1.5;
}

/* 句对后面的用法补充，做成小药丸与释义拉开层级 */
.sr-line-note {
  display: inline-block;
  margin-top: 4px;
  padding: 1px 9px;
  border-radius: 999px;
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--gc);
  background: color-mix(in srgb, var(--gc) 9%, var(--bg-primary));
  border: 1px solid color-mix(in srgb, var(--gc) 18%, transparent);
}

/* 逐句发音（playable）：下划线暗示可点，播完恢复 */
.sr-playable {
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  text-underline-offset: 3px;
  transition: color 0.15s;
}

.sr-playable:hover {
  text-decoration: underline dotted;
  text-decoration-color: color-mix(in srgb, var(--gc) 55%, transparent);
}

.sr-playable:active {
  color: var(--gc);
  opacity: 0.75;
}

.sr-playable.playing {
  color: var(--gc);
  text-decoration: underline solid;
  text-decoration-color: var(--gc);
}

/* ================= 角色气泡 ================= */
.sr-dialogues {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.sr-dlg {
  padding: 10px 10px 12px;
  border-radius: 12px;
  background: color-mix(in srgb, var(--gc) 4%, var(--bg-secondary, #f7f8fa));
  border: 1px solid color-mix(in srgb, var(--gc) 12%, transparent);
}

.sr-dlg-tag {
  display: inline-block;
  margin-bottom: 10px;
  padding: 3px 10px;
  border-radius: 10px;
  background: var(--gc);
  color: #fff;
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.2px;
}

.sr-turn {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin-bottom: 8px;
}

.sr-turn.is-last {
  margin-bottom: 0;
}

.sr-avatar {
  flex-shrink: 0;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 800;
  color: #fff;
  background: var(--gc);
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.15);
}

.sr-bubble {
  max-width: 82%;
  padding: 7px 11px;
  border-radius: 3px 12px 12px 12px;
  background: var(--bg-primary);
  border: 1px solid color-mix(in srgb, var(--gc) 16%, var(--border-light));
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}

.sr-who {
  display: block;
  margin-bottom: 2px;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.3px;
  color: color-mix(in srgb, var(--gc) 70%, var(--text-tertiary));
}

.sr-said {
  display: block;
  font-size: 14px;
  line-height: 1.55;
  color: var(--text-primary);
}

.sr-turn.role-1 {
  flex-direction: row-reverse;
}

.sr-turn.role-1 .sr-bubble {
  border-radius: 12px 3px 12px 12px;
  background: color-mix(in srgb, var(--gc) 9%, var(--bg-primary));
  border-color: color-mix(in srgb, var(--gc) 26%, transparent);
  text-align: right;
}

.sr-turn.role-1 .sr-avatar {
  background: color-mix(in srgb, var(--gc) 72%, #000 4%);
}

.sr-turn.role-2 .sr-avatar {
  background: var(--text-tertiary);
}

.sr-turn.role-2 .sr-bubble {
  border-style: dashed;
  background: color-mix(in srgb, var(--gc) 3%, var(--bg-primary));
}

/* ================= 词汇 chip ================= */
.sr-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 2px 0 4px;
}

.sr-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: 12px;
  background: color-mix(in srgb, var(--gc) 8%, var(--bg-primary));
  border: 1px solid color-mix(in srgb, var(--gc) 22%, transparent);
  color: var(--text-primary);
  font-size: 13px;
  font-weight: 600;
}

.sr-chip-note {
  font-style: normal;
  font-size: 10px;
  font-weight: 600;
  color: var(--gc);
  opacity: 0.85;
}

/* ================= 速查行 ================= */
.sr-says {
  display: flex;
  flex-direction: column;
  margin: 4px 0;
}

.sr-say {
  display: flex;
  align-items: baseline;
  gap: 8px;
  padding: 8px 2px;
  border-bottom: 1px dashed color-mix(in srgb, var(--gc) 18%, var(--border-light));
}

.sr-say:last-child {
  border-bottom: none;
}

.sr-say-do {
  flex-shrink: 0;
  min-width: 74px;
  font-size: 12.5px;
  color: var(--text-tertiary);
}

.sr-say-arrow {
  flex-shrink: 0;
  color: var(--gc);
  font-weight: 800;
}

.sr-say-say {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
  line-height: 1.5;
}

/* ================= ✗ / ✓ 对照 ================= */
.sr-mistakes {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.sr-mm {
  border-radius: 10px;
  overflow: hidden;
  border: 1px solid color-mix(in srgb, var(--gc) 20%, var(--border-light));
}

.sr-mm-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 7px 10px;
  font-size: 13.5px;
  line-height: 1.55;
  color: var(--text-primary);
}

.sr-mm-wrong {
  background: color-mix(in srgb, #ef4444 7%, var(--bg-primary));
}

.sr-mm-wrong span {
  text-decoration: line-through;
  text-decoration-color: color-mix(in srgb, #ef4444 65%, transparent);
  text-decoration-thickness: 1.5px;
}

.sr-mm-right {
  background: color-mix(in srgb, #10b981 8%, var(--bg-primary));
  border-top: 1px dashed color-mix(in srgb, #ef4444 22%, transparent);
  font-weight: 600;
}

.sr-mm-right:last-child {
  border-bottom: none;
}

.sr-mm-mark {
  flex-shrink: 0;
  width: 18px;
  height: 18px;
  margin-top: 2px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-style: normal;
  font-size: 11px;
  font-weight: 800;
  color: #fff;
}

.sr-mm-wrong .sr-mm-mark {
  background: #ef4444;
}

.sr-mm-right .sr-mm-mark {
  background: #10b981;
}

.sr-mm-why {
  margin: 0;
  padding: 6px 10px 7px 36px;
  background: var(--bg-primary);
  border-top: 1px solid var(--border-light);
  font-size: 12px;
  line-height: 1.55;
  color: var(--text-tertiary);
}

/* ================= 原文诵读 ================= */
.sr-verse {
  padding: 14px 12px;
  border-radius: 12px;
  /* 宣纸底：淡色渐层 + 细横纹，把诵读块和正文在视觉上隔开 */
  background: linear-gradient(
      color-mix(in srgb, var(--gc) 5%, transparent),
      color-mix(in srgb, var(--gc) 9%, transparent)
    ),
    repeating-linear-gradient(
      180deg,
      transparent,
      transparent 27px,
      color-mix(in srgb, var(--gc) 9%, transparent) 27px,
      color-mix(in srgb, var(--gc) 9%, transparent) 28px
    );
  border: 1px solid color-mix(in srgb, var(--gc) 18%, transparent);
  text-align: center;
}

.sr-verse-line {
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
  gap: 4px 14px;
  font-family: 'Kaiti SC', 'STKaiti', 'KaiTi', 'Songti SC', 'Noto Serif CJK SC', serif;
  font-size: 17.5px;
  line-height: 28px;
  letter-spacing: 0.05em;
  color: var(--text-primary);
}

.sr-verse-cell + .sr-verse-cell {
  border-left: 1px solid color-mix(in srgb, var(--gc) 20%, transparent);
  padding-left: 14px;
}

/* ================= 口诀 / 顺口溜 ================= */
.sr-chant {
  display: flex;
  gap: 10px;
  margin: 10px 0 2px;
  padding: 11px 13px 12px;
  border-radius: 12px;
  /* 虚线框 + 轻底色：和正文、和诵读块都隔得开，又不跟卡片抢层次 */
  border: 1px dashed color-mix(in srgb, var(--gc) 42%, transparent);
  background: color-mix(in srgb, var(--gc) 5%, var(--bg-primary));
}

.sr-chant-mark {
  font-size: 15px;
  line-height: 1.7;
  opacity: 0.75;
}

.sr-chant-body {
  flex: 1;
  display: flex;
  flex-direction: column;
}

.sr-chant-line {
  font-size: 14.5px;
  line-height: 1.95;
  letter-spacing: 0.02em;
  color: var(--text-primary);
}

.sr-chant-line :deep(strong) {
  color: var(--gc);
}

/* ================= 段内小标题 ================= */
.sr-subhead {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 16px 0 6px;
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
}

.sr-subhead:first-child {
  margin-top: 0;
}

.sr-subhead-bar {
  width: 4px;
  height: 15px;
  border-radius: 2px;
  background: var(--gc);
  flex-shrink: 0;
}

/* ================= 表格 ================= */
.sr-table {
  margin: 10px 0;
  border: 1px solid color-mix(in srgb, var(--gc) 22%, var(--border-light));
  border-radius: 10px;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}

.sr-table :deep(table) {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.sr-table :deep(th) {
  background: color-mix(in srgb, var(--gc) 10%, var(--bg-primary));
  color: var(--text-primary);
  font-weight: 700;
  text-align: left;
  padding: 7px 10px;
  border-bottom: 1px solid color-mix(in srgb, var(--gc) 22%, var(--border-light));
  white-space: nowrap;
}

.sr-table :deep(td) {
  padding: 6px 10px;
  border-bottom: 1px solid var(--border-light);
}

.sr-table :deep(tr:last-child td) {
  border-bottom: none;
}

.sr-table :deep(tbody tr:nth-child(even)) {
  background: color-mix(in srgb, var(--gc) 3%, var(--bg-primary));
}

/* ================= 兜底正文 ================= */
.sr-prose {
  margin: 6px 0;
}

.sr-prose :deep(p) {
  margin: 6px 0;
}

.sr-prose :deep(ul),
.sr-prose :deep(ol) {
  margin: 6px 0;
  padding-left: 22px;
}

.sr-prose :deep(li) {
  margin: 4px 0;
}

.sr-prose :deep(li::marker) {
  color: var(--gc);
  font-weight: 700;
}

.sr-prose :deep(strong) {
  color: var(--text-primary);
  font-weight: 700;
}

.sr-prose :deep(h1),
.sr-prose :deep(h2),
.sr-prose :deep(h3),
.sr-prose :deep(h4) {
  margin: 12px 0 6px;
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
}

.sr-prose :deep(blockquote) {
  margin: 8px 0;
  padding: 6px 12px;
  border-left: 3px solid var(--gc);
  background: color-mix(in srgb, var(--gc) 5%, var(--bg-primary));
  border-radius: 0 8px 8px 0;
  color: var(--text-secondary);
}

.sr-prose :deep(code) {
  padding: 1px 6px;
  background: color-mix(in srgb, var(--gc) 8%, var(--bg-primary));
  color: var(--gc);
  border-radius: 4px;
  font-size: 13px;
}

/* 乐园里的 ``` 围栏是井田格、政权树这类 ASCII 图，要当“图版”而不是一卡代码 */
.sr-prose :deep(pre) {
  margin: 10px 0;
  padding: 10px 12px;
  background: var(--bg-secondary, #f7f8fa);
  border: 1px solid var(--border-light);
  border-radius: 10px;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}

.sr-prose :deep(pre code) {
  padding: 0;
  background: none;
  color: var(--text-primary);
  font-size: 12.5px;
  line-height: 1.5;
  white-space: pre;
  display: block;
}

.sr-prose :deep(hr) {
  display: none;
}

.sr-prose :deep(table) {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
  margin: 8px 0;
}

.sr-prose :deep(th),
.sr-prose :deep(td) {
  padding: 6px 8px;
  border: 1px solid var(--border-light);
  text-align: left;
}
</style>
