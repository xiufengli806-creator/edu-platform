<template>
  <header class="learning-hero" :style="rootStyle">
    <span class="learning-hero__rail" aria-hidden="true"></span>
    <span v-if="watermarkGlyph" class="learning-hero__watermark" aria-hidden="true">{{ watermarkGlyph }}</span>
    <div class="learning-hero__pattern" aria-hidden="true" :style="patternStyle"></div>

    <div v-if="$slots.icon" class="learning-hero__icon" aria-hidden="true">
      <slot name="icon" />
    </div>
    <div class="learning-hero__text">
      <h1 class="learning-hero__title">{{ title }}</h1>
      <p v-if="subtitle" class="learning-hero__subtitle">{{ subtitle }}</p>
      <p v-if="description" class="learning-hero__desc">{{ description }}</p>
    </div>
    <div v-if="$slots.extra" class="learning-hero__extra">
      <slot name="extra" />
    </div>
  </header>
</template>

<script setup lang="ts">
import { computed, useSlots } from 'vue'
import { getPattern } from './subjectPatterns'

/**
 * LearningHero —— 乐园首页顶部的横向场景封面。
 * 主题来自 var(--subject-*)；含顶部装饰带、放大低透明水印、纹样氛围与渐变封面。
 * 用于替代通用 LearnHubHeader 的「hero」变体，让学生端首页有学科记忆点。
 */
const props = withDefaults(
  defineProps<{
    title: string
    /** 英文/副标题（如学科场景名或罗马字） */
    subtitle?: string
    description?: string
    /** 水印字符（emoji 或单字）；也可用 #watermark 插槽 */
    watermark?: string
    /** 场景纹样名 */
    pattern?: string
    /** 纹样浓淡 */
    patternOpacity?: number
  }>(),
  {
    subtitle: undefined,
    description: undefined,
    watermark: undefined,
    pattern: undefined,
    patternOpacity: 0.1,
  },
)

const slots = useSlots()
defineSlots<{
  icon?: () => unknown
  watermark?: () => unknown
  extra?: () => unknown
}>()

const hasWatermarkSlot = computed(() => !!slots.watermark)
const watermarkGlyph = computed(() => (hasWatermarkSlot.value ? '' : props.watermark))

const rootStyle = computed(() => ({ '--lh-op': String(props.patternOpacity) }))

const patternStyle = computed(() => {
  const def = getPattern(props.pattern)
  if (!def) return { display: 'none' }
  if (def.tile) {
    return {
      maskImage: def.url,
      webkitMaskImage: def.url,
      maskRepeat: 'repeat',
      webkitMaskRepeat: 'repeat',
      maskSize: `${def.size}px auto`,
      webkitMaskSize: `${def.size}px auto`,
    }
  }
  return {
    maskImage: def.url,
    webkitMaskImage: def.url,
    maskRepeat: 'no-repeat',
    webkitMaskRepeat: 'no-repeat',
    maskPosition: 'right 12px bottom -8px',
    webkitMaskPosition: 'right 12px bottom -8px',
    maskSize: `${def.size}px`,
    webkitMaskSize: `${def.size}px`,
  }
})
</script>

<style scoped>
.learning-hero {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  display: flex;
  align-items: center;
  gap: 14px;
  min-height: 112px;
  padding: 22px 24px 22px 28px;
  border-radius: var(--radius-2xl);
  border: 1px solid var(--subject-line);
  background:
    linear-gradient(90deg, color-mix(in srgb, var(--subject-base) 7%, var(--bg-primary)), transparent 42%),
    radial-gradient(80% 130% at 100% 0%, var(--subject-mist) 0%, transparent 68%),
    color-mix(in srgb, var(--bg-primary) 96%, transparent);
  box-shadow: 0 18px 38px -30px color-mix(in srgb, var(--subject-base) 65%, #000);
}

/* 顶部主题装饰带 */
.learning-hero::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 3px;
  z-index: 2;
  background: linear-gradient(
    90deg,
    var(--subject-base),
    color-mix(in srgb, var(--subject-base) 55%, #ffffff) 55%,
    color-mix(in srgb, var(--subject-base) 70%, var(--color-success))
  );
}

.learning-hero__rail {
  position: absolute;
  top: 22px;
  bottom: 22px;
  left: 12px;
  width: 3px;
  z-index: 2;
  border-radius: var(--radius-full);
  background: var(--subject-base);
  box-shadow: 0 0 0 4px color-mix(in srgb, var(--subject-base) 9%, transparent);
}

.learning-hero__pattern {
  position: absolute;
  inset: 0;
  z-index: 0;
  background-color: var(--subject-illustration);
  opacity: var(--lh-op);
  pointer-events: none;
}

.learning-hero__watermark {
  position: absolute;
  top: 40%;
  right: 16px;
  transform: translateY(-50%) rotate(-8deg);
  font-size: 88px;
  line-height: 1;
  opacity: 0.075;
  z-index: 0;
  pointer-events: none;
  user-select: none;
}

.learning-hero__icon {
  position: relative;
  z-index: 1;
  width: 52px;
  height: 52px;
  border-radius: 16px 16px 16px 5px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  background: linear-gradient(145deg, color-mix(in srgb, var(--subject-base) 86%, #fff), var(--subject-base));
  box-shadow: 0 12px 24px -16px color-mix(in srgb, var(--subject-base) 88%, #000);
  color: var(--subject-on-surface);
}

.learning-hero__icon :deep(svg) {
  width: 26px;
  height: 26px;
}

.learning-hero__text {
  position: relative;
  z-index: 1;
  min-width: 0;
  flex: 1;
}

.learning-hero__title {
  margin: 0;
  font-size: clamp(1.3rem, 3vw, 1.65rem);
  line-height: 1.25;
  letter-spacing: 0.02em;
  color: var(--text-primary);
}

.learning-hero__subtitle {
  margin: 2px 0 0;
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: color-mix(in srgb, var(--subject-base) 70%, var(--text-tertiary));
}

@media (max-width: 480px) {
  .learning-hero {
    min-height: 92px;
    gap: 10px;
    padding: 15px 14px 15px 21px;
    border-radius: var(--mobile-card-radius, 18px);
  }

  .learning-hero__rail {
    top: 16px;
    bottom: 16px;
    left: 9px;
  }

  .learning-hero__icon {
    width: var(--mobile-icon-size, 40px);
    height: var(--mobile-icon-size, 40px);
    border-radius: 12px 12px 12px 4px;
  }

  .learning-hero__icon :deep(svg) {
    width: 21px;
    height: 21px;
  }

  .learning-hero__title {
    font-size: 20px;
  }

  .learning-hero__subtitle {
    margin-top: 1px;
    font-size: 11px;
  }

  .learning-hero__desc {
    overflow: hidden;
    margin-top: 3px;
    font-size: 11px;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}

.learning-hero__desc {
  margin: 4px 0 0;
  font-family: var(--font-family-sans);
  font-size: 13px;
  color: var(--text-secondary);
}

.learning-hero__extra {
  position: relative;
  z-index: 1;
  flex-shrink: 0;
}
</style>
