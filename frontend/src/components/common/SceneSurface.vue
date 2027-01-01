<template>
  <div class="scene-surface" :class="{ 'is-flat': flat }" :style="rootStyle">
    <!-- 氛围层：纹样（mask 上色）+ 底部色雾，低对比、不承载正文 -->
    <div
      v-if="patternDef"
      class="scene-surface__pattern"
      aria-hidden="true"
      :style="patternStyle"
    ></div>
    <div v-if="mist" class="scene-surface__mist" aria-hidden="true"></div>
    <!-- 内容保护 + 信息与操作层 -->
    <div class="scene-surface__content" :style="{ padding: pad }">
      <slot />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { getPattern } from './subjectPatterns'

/**
 * SceneSurface —— 「场景化卡片」基础容器（三层卡片语汇）
 *  氛围层（纹样 SVG + 色雾）→ 内容保护层（纸感半透明面）→ 信息与操作层（插槽）
 * 主题色全部来自 var(--subject-*)，页面根节点用 data-subject 注入。
 */
const props = withDefaults(
  defineProps<{
    /** 纹样名（grid/tianzige/paper/route/protractor/stroke/bubble/waypoint） */
    pattern?: string
    /** 纹样浓淡（0–1），默认 0.08 */
    patternOpacity?: number
    /** 是否显示底部低对比色雾 */
    mist?: boolean
    /** 圆角，默认走主题令牌 */
    radius?: string
    /** 内边距 */
    pad?: string
    /** 扁平模式：去掉保护层底色/描边，仅留纹样（用于套在已有卡片内） */
    flat?: boolean
  }>(),
  {
    pattern: undefined,
    patternOpacity: 0.08,
    mist: true,
    radius: 'var(--radius-xl)',
    pad: 'var(--spacing-5)',
    flat: false,
  },
)

const patternDef = computed(() => getPattern(props.pattern))

const rootStyle = computed(() => ({
  '--ss-radius': props.radius,
  '--ss-op': String(props.patternOpacity),
}))

const patternStyle = computed(() => {
  const def = patternDef.value
  if (!def) return {}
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
  // 单张装饰图：贴右上，不平铺
  return {
    maskImage: def.url,
    webkitMaskImage: def.url,
    maskRepeat: 'no-repeat',
    webkitMaskRepeat: 'no-repeat',
    maskPosition: 'right -6px top -6px',
    webkitMaskPosition: 'right -6px top -6px',
    maskSize: `${def.size}px`,
    webkitMaskSize: `${def.size}px`,
  }
})
</script>

<style scoped>
.scene-surface {
  position: relative;
  isolation: isolate;
  border-radius: var(--ss-radius);
  /* 内容保护层：轻纸感半透明面 */
  background: color-mix(in srgb, var(--subject-base) 5%, var(--bg-primary));
  border: 1px solid var(--subject-line);
  overflow: hidden;
}

.scene-surface.is-flat {
  background: transparent;
  border-color: transparent;
}

.scene-surface__pattern {
  position: absolute;
  inset: 0;
  z-index: 0;
  /* 上色由主题驱动，浓淡由 opacity 控制 */
  background-color: var(--subject-illustration);
  opacity: var(--ss-op);
  pointer-events: none;
}

.scene-surface__mist {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 62%;
  z-index: 0;
  background: radial-gradient(120% 100% at 50% 118%, var(--subject-mist) 0%, transparent 72%);
  pointer-events: none;
}

.scene-surface__content {
  position: relative;
  z-index: 1;
}
</style>
