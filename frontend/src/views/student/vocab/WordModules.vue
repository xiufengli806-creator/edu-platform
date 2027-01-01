<template>
  <div class="word-modules" :class="{ compact }">
    <!-- ① 自然拼读 -->
    <div class="module-card module-phonics" v-if="detail.phonics">
      <div class="mod-header" @click="toggle('phonics')">
        <span class="mod-icon">📏</span>
        <span class="mod-title">自然拼读</span>
        <span class="mod-badge" v-if="detail.phonics.syllable_type">{{ detail.phonics.syllable_type }}</span>
        <el-icon class="mod-arrow" :class="{ open: open.phonics }"><ArrowDown /></el-icon>
      </div>
      <div class="mod-body" v-show="open.phonics">
        <div class="syllable-display">{{ detail.phonics.syllable_display }}</div>
        <div class="decode-steps">
          <div v-for="(step, i) in detail.phonics.decode_steps" :key="i" class="decode-step">
            <span class="ds-letters">{{ step.letters }}</span>
            <span class="ds-arrow">→</span>
            <span class="ds-sound">{{ step.sound }}</span>
            <span class="ds-hint">{{ step.hint }}</span>
          </div>
        </div>
        <div class="phonics-rules" v-if="detail.phonics.rules?.length">
          <div v-for="(r, i) in detail.phonics.rules" :key="i" class="phonics-rule">
            <span class="pr-name">{{ r.rule }}</span>
            <span class="pr-explain">{{ r.explain }}</span>
            <span class="pr-examples" v-if="r.examples?.length">例：{{ r.examples.join(', ') }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- ② 词性与多义 -->
    <div class="module-card module-pos" v-if="detail.pos_info?.length">
      <div class="mod-header" @click="toggle('pos')">
        <span class="mod-icon">📖</span>
        <span class="mod-title">词性与释义</span>
        <el-icon class="mod-arrow" :class="{ open: open.pos }"><ArrowDown /></el-icon>
      </div>
      <div class="mod-body" v-show="open.pos">
        <div v-for="(p, i) in detail.pos_info" :key="i" class="pos-item">
          <el-tag size="small" type="info">{{ p.pos }}</el-tag>
          <span class="pos-meaning">{{ p.meaning }}</span>
          <div class="pos-example" v-if="p.example">
            <span class="example-en">{{ p.example }}</span><button v-if="compact" type="button" class="detail-audio" aria-label="播放用法" @click="emit('play', p.example)">🔊</button>
          </div>
        </div>
      </div>
    </div>

    <!-- ③ 常用短语 -->
    <div class="module-card module-phrases" v-if="detail.phrases?.length">
      <div class="mod-header" @click="toggle('phrases')">
        <span class="mod-icon">💬</span>
        <span class="mod-title">常用短语</span>
        <el-icon class="mod-arrow" :class="{ open: open.phrases }"><ArrowDown /></el-icon>
      </div>
      <div class="mod-body" v-show="open.phrases">
        <div v-for="(ph, i) in detail.phrases" :key="i" class="phrase-item">
          <div class="ph-phrase">{{ ph.phrase }}<button v-if="compact" type="button" class="detail-audio" aria-label="播放短语" @click="emit('play', ph.phrase)">🔊</button></div>
          <div class="ph-meaning">{{ ph.meaning }}</div>
          <div class="ph-example" v-if="ph.example">{{ ph.example }}</div>
        </div>
      </div>
    </div>

    <!-- ④ 例句造句 -->
    <div class="module-card module-sentences" v-if="detail.sentences?.length">
      <div class="mod-header" @click="toggle('sentences')">
        <span class="mod-icon">📝</span>
        <span class="mod-title">例句造句</span>
        <el-icon class="mod-arrow" :class="{ open: open.sentences }"><ArrowDown /></el-icon>
      </div>
      <div class="mod-body" v-show="open.sentences">
        <div v-for="(s, i) in detail.sentences" :key="i" class="sentence-item">
          <div class="sent-en">{{ s.en }}<button v-if="compact" type="button" class="detail-audio" aria-label="播放例句" @click="emit('play', s.en)">🔊</button></div>
          <div class="sent-zh">{{ s.zh }}</div>
        </div>
      </div>
    </div>

    <!-- ⑤ 词族串联 -->
    <div class="module-card" v-if="detail.word_family">
      <div class="mod-header" @click="toggle('family')">
        <span class="mod-icon">🎵</span>
        <span class="mod-title">词族串联</span>
        <span class="mod-badge">-{{ detail.word_family.pattern }}</span>
        <el-icon class="mod-arrow" :class="{ open: open.family }"><ArrowDown /></el-icon>
      </div>
      <div class="mod-body" v-show="open.family">
        <div class="family-words">
          <span v-for="(fw, i) in detail.word_family.family_words" :key="i" class="fw-item">
            <b>{{ fw.word }}</b> {{ fw.meaning }}
          </span>
        </div>
        <div class="rhyme-sentence" v-if="detail.word_family.rhyme_sentence">
          🎶 {{ detail.word_family.rhyme_sentence }}
        </div>
      </div>
    </div>

    <!-- ⑥ 易混辨析 -->
    <div class="module-card" v-if="detail.confusion_pairs?.length">
      <div class="mod-header" @click="toggle('confusion')">
        <span class="mod-icon">🔍</span>
        <span class="mod-title">易混辨析</span>
        <el-icon class="mod-arrow" :class="{ open: open.confusion }"><ArrowDown /></el-icon>
      </div>
      <div class="mod-body" v-show="open.confusion">
        <div v-for="(cp, i) in detail.confusion_pairs" :key="i" class="confusion-item">
          <div class="cf-vs">
            <span class="cf-word">{{ detail.text }}</span>
            <span class="cf-sep">VS</span>
            <span class="cf-word">{{ cp.confuse_with }}</span>
          </div>
          <div class="cf-compare">{{ cp.compare }}</div>
          <div class="cf-trick" v-if="cp.trick">💡 {{ cp.trick }}</div>
        </div>
      </div>
    </div>

    <!-- ⑦ 词根词缀 -->
    <div class="module-card" v-if="detail.word_parts">
      <div class="mod-header" @click="toggle('parts')">
        <span class="mod-icon">🧩</span>
        <span class="mod-title">词根词缀</span>
        <el-icon class="mod-arrow" :class="{ open: open.parts }"><ArrowDown /></el-icon>
      </div>
      <div class="mod-body" v-show="open.parts">
        <div class="parts-visual">
          <span v-if="detail.word_parts.prefix" class="part prefix">
            <small>前缀</small>{{ detail.word_parts.prefix }}
          </span>
          <span v-if="detail.word_parts.root" class="part root">
            <small>词根</small>{{ detail.word_parts.root }}
          </span>
          <span v-if="detail.word_parts.suffix" class="part suffix">
            <small>后缀</small>{{ detail.word_parts.suffix }}
          </span>
        </div>
        <div class="parts-explain">{{ detail.word_parts.explain }}</div>
      </div>
    </div>

    <!-- ⑧ 助记 -->
    <div class="module-card" v-if="detail.memory_tip">
      <div class="mod-header" @click="toggle('memory')">
        <span class="mod-icon">💡</span>
        <span class="mod-title">趣味助记</span>
        <el-icon class="mod-arrow" :class="{ open: open.memory }"><ArrowDown /></el-icon>
      </div>
      <div class="mod-body" v-show="open.memory">
        <div class="memory-tip">{{ detail.memory_tip }}</div>
      </div>
    </div>

    <div class="no-data" v-if="!hasAnyModule">
      <p>该单词暂无丰富学习内容</p>
      <p class="no-data-hint">正在生成中，请稍后刷新查看</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, watch } from 'vue'
import { ArrowDown } from '@element-plus/icons-vue'
import type { WordDetail } from '@/api/vocab'

const props = defineProps<{ detail: WordDetail; compact?: boolean }>()
const emit = defineEmits<{ play: [text: string] }>()

type ModKey = 'phonics' | 'pos' | 'phrases' | 'sentences' | 'family' | 'confusion' | 'parts' | 'memory'

// 默认全部折叠，仅展开首屏第一个可用模块（解决"下拉看全部"）
const open = reactive<Record<ModKey, boolean>>({
  phonics: false, pos: false, phrases: false, sentences: false,
  family: false, confusion: false, parts: false, memory: false,
})

function availableKeys(d: WordDetail): ModKey[] {
  const keys: ModKey[] = []
  if (d.phonics) keys.push('phonics')
  if (d.pos_info?.length) keys.push('pos')
  if (d.phrases?.length) keys.push('phrases')
  if (d.sentences?.length) keys.push('sentences')
  if (d.word_family) keys.push('family')
  if (d.confusion_pairs?.length) keys.push('confusion')
  if (d.word_parts) keys.push('parts')
  if (d.memory_tip) keys.push('memory')
  return keys
}

const hasAnyModule = computed(() => availableKeys(props.detail).length > 0)

// 切换单词时重置为"只展开第一个可用模块"
watch(
  () => props.detail?.text,
  () => {
    for (const k of Object.keys(open) as ModKey[]) open[k] = false
    const first = availableKeys(props.detail)[0]
    if (props.compact) { for (const k of ['pos', 'phrases', 'sentences'] as ModKey[]) open[k] = true }
    else if (first) open[first] = true
  },
  { immediate: true },
)

function toggle(key: ModKey) {
  open[key] = !open[key]
}
</script>

<style scoped>
.word-modules { display: flex; flex-direction: column; gap: 12px; }
.module-card {
  background: var(--bg-primary); border-radius: 16px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04); overflow: hidden;
}
.mod-header {
  display: flex; align-items: center; gap: 8px; padding: 14px 16px;
  cursor: pointer; user-select: none;
}
.mod-header:hover { background: rgba(0, 0, 0, 0.02); }
.mod-icon { font-size: 18px; }
.mod-title { font-size: 15px; font-weight: 600; color: var(--text-primary); flex: 1; }
.mod-badge {
  font-size: 11px; padding: 2px 8px; border-radius: 10px;
  background: #f0f5ff; color: var(--color-primary);
}
.mod-arrow { transition: transform 0.2s; color: var(--text-tertiary); }
.mod-arrow.open { transform: rotate(180deg); }
.mod-body { padding: 0 16px 16px; }

/* ① 自然拼读 */
.syllable-display {
  font-size: 28px; font-weight: 700; text-align: center;
  color: var(--color-primary); letter-spacing: 2px; margin-bottom: 12px;
}
.decode-steps { display: flex; flex-direction: column; gap: 8px; margin-bottom: 12px; }
.decode-step {
  display: flex; align-items: center; gap: 8px; padding: 8px 12px;
  background: #f8f9ff; border-radius: 10px; font-size: 14px;
}
.ds-letters { font-weight: 700; color: #409eff; min-width: 40px; }
.ds-arrow { color: var(--text-tertiary); }
.ds-sound { font-weight: 600; color: var(--text-primary); min-width: 40px; }
.ds-hint { color: var(--text-secondary); font-size: 13px; }
.phonics-rules { display: flex; flex-direction: column; gap: 6px; }
.phonics-rule {
  padding: 8px 12px; background: #fff8e6; border-radius: 8px; font-size: 13px;
}
.pr-name { font-weight: 600; color: #e6a23c; }
.pr-explain { margin-left: 6px; color: var(--text-secondary); }
.pr-examples { display: block; margin-top: 4px; color: var(--text-tertiary); font-size: 12px; }

/* ② 词性 */
.pos-item { padding: 8px 0; border-bottom: 1px solid #f3f4f6; }
.pos-item:last-child { border-bottom: none; }
.pos-meaning { margin-left: 8px; font-size: 15px; color: var(--text-primary); }
.pos-example { margin-top: 4px; padding-left: 8px; }
.example-en { font-size: 13px; color: var(--text-secondary); font-style: italic; }

/* ③ 短语 */
.phrase-item { padding: 10px 0; border-bottom: 1px solid #f3f4f6; }
.phrase-item:last-child { border-bottom: none; }
.ph-phrase { font-size: 16px; font-weight: 600; color: var(--text-primary); }
.ph-meaning { font-size: 14px; color: var(--color-primary); margin-top: 2px; }
.ph-example { font-size: 13px; color: var(--text-secondary); margin-top: 4px; font-style: italic; }

/* ④ 造句 */
.sentence-item {
  padding: 10px 12px; margin-bottom: 8px;
  background: #f0faf0; border-radius: 10px;
}
.sent-en { font-size: 15px; color: var(--text-primary); font-weight: 500; }
.sent-zh { font-size: 13px; color: var(--text-secondary); margin-top: 4px; }

/* ⑤ 词族 */
.family-words { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 10px; }
.fw-item {
  padding: 6px 12px; background: #f5f0ff; border-radius: 10px; font-size: 14px;
}
.fw-item b { color: #7c3aed; }
.rhyme-sentence {
  padding: 10px 14px; background: linear-gradient(135deg, #fef3c7, #fde68a);
  border-radius: 10px; font-size: 14px; color: #92400e; font-style: italic;
}

/* ⑥ 易混辨析 */
.confusion-item { padding: 8px 0; }
.cf-vs {
  display: flex; align-items: center; justify-content: center; gap: 12px;
  margin-bottom: 8px;
}
.cf-word { font-size: 18px; font-weight: 700; color: var(--text-primary); }
.cf-sep {
  font-size: 12px; font-weight: 800; color: #ef4444;
  padding: 2px 8px; background: #fef2f2; border-radius: 6px;
}
.cf-compare { font-size: 14px; color: var(--text-secondary); text-align: center; margin-bottom: 6px; }
.cf-trick {
  font-size: 14px; color: #059669; background: #ecfdf5;
  padding: 8px 12px; border-radius: 8px; text-align: center;
}

/* ⑦ 词根词缀 */
.parts-visual { display: flex; justify-content: center; gap: 4px; margin-bottom: 12px; }
.part {
  display: flex; flex-direction: column; align-items: center;
  padding: 10px 16px; border-radius: 12px; font-size: 20px; font-weight: 700;
}
.part small { font-size: 10px; font-weight: 400; margin-bottom: 2px; }
.part.prefix { background: #dbeafe; color: #1d4ed8; }
.part.root { background: #fce7f3; color: #be185d; }
.part.suffix { background: #d1fae5; color: #065f46; }
.parts-explain { font-size: 14px; color: var(--text-secondary); text-align: center; }

/* ⑧ 助记 */
.memory-tip {
  padding: 12px 16px; background: linear-gradient(135deg, #fef9c3, #fef08a);
  border-radius: 12px; font-size: 15px; color: #854d0e; line-height: 1.6;
}

.no-data { text-align: center; padding: 40px 20px; color: var(--text-tertiary); }
.no-data-hint { font-size: 13px; margin-top: 8px; }

@media (max-width: 768px) {
  .syllable-display { font-size: 24px; }
}
</style>

<style scoped>
.word-modules.compact { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; align-items: start; }
.compact .module-card { min-width: 0; border: 1px solid var(--border-color, #e9e5df); border-radius: 12px; box-shadow: none; overflow-wrap: anywhere; }
.compact .mod-header { padding: 10px 12px; gap: 6px; }
.compact .mod-body { padding: 0 12px 10px; }
.compact .mod-title { font-size: 14px; }
.compact .pos-item, .compact .phrase-item { padding: 6px 0; }
.compact .sentence-item { padding: 8px 10px; margin-bottom: 6px; }
.compact .syllable-display { font-size: 22px; margin-bottom: 8px; }
.compact .decode-step { padding: 5px 8px; }
.compact .decode-steps { gap: 4px; }
.compact .ph-phrase { font-size: 16px; }
.compact .pos-meaning, .compact .sent-en { font-size: 15px; }
.detail-audio { min-width: 36px; min-height: 36px; padding: 0; border: 0; background: transparent; cursor: pointer; vertical-align: middle; }
@media(max-width:600px) { .word-modules.compact { grid-template-columns: minmax(0, 1fr); } }
</style>

<style scoped>
.word-modules.compact { gap: 0; align-items: stretch; border-top: 1px solid var(--border-color, #e9e5df); }
.compact .module-card { border: 0; border-bottom: 1px solid var(--border-color, #e9e5df); border-radius: 0; background: transparent; }
.compact .module-card:nth-child(odd) { border-right: 1px solid var(--border-color, #e9e5df); }
.compact .mod-header { padding: 8px 10px; }
.compact .mod-body { padding: 0 10px 8px; }
.compact .mod-icon { font-size: 15px; }
.compact .pos-item, .compact .phrase-item { padding: 3px 0; }
.compact .pos-example { margin-top: 0; padding-left: 0; }
.compact .ph-meaning, .compact .ph-example, .compact .sent-zh { margin-top: 1px; }
.compact .sentence-item { padding: 5px 8px; margin-bottom: 4px; border-radius: 6px; }
.compact .syllable-display { font-size: 20px; margin-bottom: 4px; }
.compact .decode-steps { gap: 3px; margin-bottom: 6px; }
.compact .decode-step { padding: 3px 6px; font-size: 13px; }
.compact .memory-tip { padding: 7px 9px; font-size: 14px; }
@media(max-width:600px) { .compact .module-card:nth-child(odd) { border-right: 0; } }
</style>

<style scoped>
/* 详情按阅读顺序排列，扩展知识收起，避免并排模块争抢视线。 */
.word-modules.compact { display: flex; flex-direction: column; gap: 0; border-top: 0; }
.compact .module-card { border: 0; border-bottom: 1px solid var(--border-color, #e9e5df); background: transparent; border-radius: 0; }
.compact .module-card:nth-child(odd) { border-right: 0; }
 .compact .module-card { order: 3; }
.compact .module-pos { order: 0; }
.compact .module-phrases { order: 1; }
.compact .module-sentences { order: 2; }
.compact .mod-icon, .compact .mod-badge { display: none; }
.compact .mod-header { padding: 12px 0 8px; }
.compact .mod-title { font-size: 14px; font-weight: 600; color: var(--text-secondary); }
.compact .mod-body { padding: 0 0 12px; }
.compact .pos-item, .compact .phrase-item { padding: 6px 0; border: 0; }
.compact .pos-example { margin-top: 2px; padding-left: 0; }
.compact .example-en, .compact .ph-example { font-style: normal; font-size: 14px; color: var(--text-secondary); }
.compact .ph-phrase, .compact .sent-en { font-size: 17px; font-weight: 500; line-height: 1.6; }
.compact .ph-meaning, .compact .sent-zh { font-size: 15px; color: var(--text-secondary); line-height: 1.6; }
.compact .sentence-item { background: transparent; padding: 5px 0; margin: 0; }
.compact .memory-tip, .compact .rhyme-sentence, .compact .phonics-rule { background: transparent; color: var(--text-secondary); padding: 4px 0; }
</style>

<style scoped>
.word-modules.compact { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.15fr); gap: 0 22px; align-items: start; }
.compact .module-card { grid-column: 1 / -1; order: 3; }
.compact .module-pos { grid-column: 1; grid-row: 1; order: 0; }
.compact .module-phrases { grid-column: 1; grid-row: 2; order: 1; }
.compact .module-sentences { grid-column: 2; grid-row: 1 / span 2; order: 2; border-left: 1px solid var(--border-color, #e9e5df); padding-left: 20px; align-self: stretch; }
.compact .mod-header { padding: 9px 0 5px; }
.compact .mod-body { padding-bottom: 8px; }
.compact .sentence-item { padding: 4px 0; }
@media(max-width:600px) {
 .word-modules.compact { display: flex; }
 .compact .module-sentences { padding-left: 0; border-left: 0; }
}
</style>
