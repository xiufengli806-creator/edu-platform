<template>
  <button
    type="button"
    class="learn-focus-card"
    :style="rootStyle"
    :aria-label="`${eyebrow}：${title}，${action}`"
    @click="emit('click')"
  >
    <span class="learn-focus-card__rail" aria-hidden="true"></span>
    <span class="learn-focus-card__icon" aria-hidden="true">
      <el-icon><component :is="icon" /></el-icon>
    </span>
    <span class="learn-focus-card__body">
      <span class="learn-focus-card__eyebrow">{{ eyebrow }}</span>
      <span class="learn-focus-card__title">{{ title }}</span>
      <span class="learn-focus-card__description">{{ description }}</span>
      <span v-if="tag" class="learn-focus-card__tag">{{ tag }}</span>
    </span>
    <span class="learn-focus-card__action">
      <span>{{ action }}</span>
      <el-icon><ArrowRight /></el-icon>
    </span>
  </button>
</template>

<script setup lang="ts">
import { computed, type Component } from 'vue'
import { ArrowRight } from '@element-plus/icons-vue'

/**
 * LearnFocusCard —— 学习首页的单一优先行动。
 * 首页首先告诉学生“现在做什么”，再展示统计和全部入口。
 */
const props = withDefaults(
  defineProps<{
    eyebrow?: string
    title: string
    description: string
    action: string
    icon: Component
    tag?: string
    accent?: string
  }>(),
  {
    eyebrow: '今日优先',
    tag: undefined,
    accent: undefined,
  },
)

const emit = defineEmits<{ click: [] }>()

const rootStyle = computed(() => ({
  '--focus-color': props.accent || 'var(--subject-base, var(--color-primary))',
}))
</script>

<style scoped>
.learn-focus-card {
  position: relative;
  width: 100%;
  min-height: 104px;
  display: flex;
  align-items: center;
  gap: 12px;
  overflow: hidden;
  padding: 15px 16px 15px 18px;
  border: 1px solid color-mix(in srgb, var(--focus-color) 28%, var(--border-light));
  border-radius: var(--radius-xl);
  background:
    radial-gradient(90% 150% at 100% 0%, color-mix(in srgb, var(--focus-color) 16%, transparent), transparent 72%),
    linear-gradient(115deg, color-mix(in srgb, var(--focus-color) 8%, var(--bg-primary)), var(--bg-primary) 66%);
  box-shadow: 0 10px 24px -22px color-mix(in srgb, var(--focus-color) 92%, transparent);
  color: inherit;
  cursor: pointer;
  font: inherit;
  text-align: left;
  -webkit-tap-highlight-color: transparent;
  transition: transform var(--transition-fast), box-shadow var(--transition-fast), border-color var(--transition-fast);
}

.learn-focus-card::after {
  content: '';
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  opacity: 0.42;
  background-image: radial-gradient(circle at 1px 1px, color-mix(in srgb, var(--focus-color) 26%, transparent) 1px, transparent 0);
  background-size: 16px 16px;
  mask-image: linear-gradient(90deg, transparent 10%, #000 52%, transparent 100%);
}

.learn-focus-card:hover {
  transform: translateY(-2px);
  border-color: color-mix(in srgb, var(--focus-color) 48%, var(--border-light));
  box-shadow: 0 14px 28px -22px color-mix(in srgb, var(--focus-color) 92%, transparent);
}

.learn-focus-card:active {
  transform: scale(0.99);
}

.learn-focus-card:focus-visible {
  outline: 3px solid color-mix(in srgb, var(--focus-color) 32%, transparent);
  outline-offset: 3px;
}

.learn-focus-card__rail,
.learn-focus-card__icon,
.learn-focus-card__body,
.learn-focus-card__action {
  position: relative;
  z-index: 1;
}

.learn-focus-card__rail {
  position: absolute;
  left: 0;
  top: 18px;
  bottom: 18px;
  width: 4px;
  border-radius: 0 var(--radius-full) var(--radius-full) 0;
  background: var(--focus-color);
}

.learn-focus-card__icon {
  width: 44px;
  height: 44px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid color-mix(in srgb, var(--focus-color) 28%, transparent);
  border-radius: 14px;
  background: color-mix(in srgb, var(--focus-color) 15%, var(--bg-primary));
  color: var(--focus-color);
  font-size: 21px;
}

.learn-focus-card__body {
  min-width: 0;
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
}

.learn-focus-card__eyebrow {
  color: color-mix(in srgb, var(--focus-color) 74%, var(--text-tertiary));
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
}

.learn-focus-card__title {
  margin-top: 2px;
  color: var(--text-primary);
  font-family: var(--font-family-display);
  font-size: 16px;
  font-weight: 700;
  line-height: 1.35;
}

.learn-focus-card__description {
  display: -webkit-box;
  margin-top: 2px;
  overflow: hidden;
  color: var(--text-secondary);
  font-size: 12px;
  line-height: 1.45;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.learn-focus-card__tag {
  margin-top: 6px;
  padding: 2px 7px;
  border-radius: var(--radius-full);
  background: color-mix(in srgb, var(--focus-color) 11%, var(--bg-primary));
  color: var(--focus-color);
  font-size: 10px;
  font-weight: 700;
  line-height: 1.35;
}

.learn-focus-card__action {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  color: var(--focus-color);
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
}

@media (max-width: 390px) {
  .learn-focus-card {
    min-height: 92px;
    padding: 13px 12px 13px 16px;
    border-radius: var(--mobile-card-radius, 18px);
    background: color-mix(in srgb, var(--focus-color) 5%, var(--bg-primary));
  }

  .learn-focus-card::after { opacity: 0.2; }
  .learn-focus-card__icon {
    width: var(--mobile-icon-size, 40px);
    height: var(--mobile-icon-size, 40px);
    border: 0;
    border-radius: 12px;
  }
  .learn-focus-card__title { font-size: 15px; }
  .learn-focus-card__description {
    display: block;
    overflow: hidden;
    max-width: 100%;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .learn-focus-card__tag { margin-top: 4px; }
  .learn-focus-card__action > span { display: none; }
  .learn-focus-card__action { font-size: 18px; }
}
</style>
