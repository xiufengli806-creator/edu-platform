<template>
  <div class="tb" :class="{ 'tb-talk': dialogue }">
    <div
      v-for="(l, i) in lines"
      :key="i"
      class="tb-row"
      :class="[dialogue ? (l.role % 2 === 1 ? 'tb-side-b' : 'tb-side-a') : 'tb-plain', { 'tb-last': i === lines.length - 1 }]"
    >
      <span v-if="l.speaker" class="tb-avatar">{{ l.speaker.charAt(0).toUpperCase() }}</span>
      <div class="tb-bubble">
        <span v-if="l.speaker" class="tb-who">{{ l.speaker }}</span>
        <span class="tb-text">{{ l.text }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { parseTranscript } from './sectionParser'

/**
 * 听力原文的对话式呈现。
 * 原文以前是一整段铺出来的，对话题里看不出谁在说话，降级成阅读时尤其费劲，
 * 所以这里按说话人拆成气泡（独白则按句分行，保持同一套外观）。
 */
const props = defineProps<{
  audioText?: string
}>()

const parsed = computed(() => parseTranscript(props.audioText || ''))
const dialogue = computed(() => parsed.value.dialogue)
const lines = computed(() => parsed.value.lines)
</script>

<style scoped>
.tb {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.tb-talk {
  /* 两个说话人各占一色，颜色在气泡与头像上复用 */
  --spk-a: #2f6fed;
  --spk-b: #0f9d76;
}

.tb-row {
  display: flex;
  align-items: flex-start;
  gap: 7px;
}

.tb-last {
  margin-bottom: 0;
}

.tb-avatar {
  flex-shrink: 0;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 11.5px;
  font-weight: 800;
  color: #fff;
  background: var(--spk-a);
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.15);
}

.tb-bubble {
  max-width: 88%;
  padding: 6px 11px;
  border-radius: 3px 12px 12px 12px;
  background: var(--bg-primary);
  border: 1px solid color-mix(in srgb, var(--spk-a, var(--color-primary)) 18%, var(--border-light));
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}

.tb-who {
  display: block;
  margin-bottom: 1px;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.3px;
  color: color-mix(in srgb, var(--spk-a, var(--color-primary)) 68%, var(--text-tertiary));
}

.tb-text {
  display: block;
  font-size: 14px;
  line-height: 1.55;
  color: var(--text-primary);
}

/* 第二个说话人换到右侧、换一种色，读起来就是两个人在对话 */
.tb-side-b {
  flex-direction: row-reverse;
}

.tb-side-b .tb-avatar {
  background: var(--spk-b);
}

.tb-side-b .tb-bubble {
  border-radius: 12px 3px 12px 12px;
  background: color-mix(in srgb, var(--spk-b) 7%, var(--bg-primary));
  border-color: color-mix(in srgb, var(--spk-b) 24%, transparent);
}

.tb-side-b .tb-who {
  text-align: right;
  color: color-mix(in srgb, var(--spk-b) 70%, var(--text-tertiary));
}

.tb-side-a .tb-bubble {
  background: color-mix(in srgb, var(--spk-a) 5%, var(--bg-primary));
}

/* 独白：不分侧，整块靠左，用主色描边即可 */
.tb-plain .tb-bubble {
  max-width: 100%;
  border-color: color-mix(in srgb, var(--color-primary) 14%, var(--border-light));
  background: color-mix(in srgb, var(--color-primary) 3%, var(--bg-primary));
}
</style>
